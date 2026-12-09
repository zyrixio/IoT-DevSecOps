#!/usr/bin/env python3

import argparse
import csv
import hashlib
import json
import os
import sys
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

WIB = timezone(timedelta(hours=7))  # WIB tidak mengenal DST


BROKER_HOST = "telkomsel.solu.co.id"        
BROKER_PORT = 1883                     
BROKER_USERNAME = "telkomsel_user_mqtt"       
BROKER_PASSWORD = "6yMy3ygM8M2t9IKH"      
BROKER_CLIENT_ID = "paragon-simulator"

WATER_METER = "PARAGON-WM-1"
FLOW_METERS = {
    #                 debit puncak, debit malam (L/menit), geser jam
    "PARAGON-FM-1": dict(peak=60.0, night=4.0, shift_h=0.0),   # lini produksi
    "PARAGON-FM-2": dict(peak=40.0, night=3.0, shift_h=0.5),   # utilitas
    "PARAGON-FM-3": dict(peak=25.0, night=2.0, shift_h=-0.5),  # sanitasi/kantor
}
TOPICS = {
    "PARAGON-WM-1": "paragon/water_meter/PARAGON-WM-1",
    "PARAGON-FM-1": "paragon/flow_meter/PARAGON-FM-1",
    "PARAGON-FM-2": "paragon/flow_meter/PARAGON-FM-2",
    "PARAGON-FM-3": "paragon/flow_meter/PARAGON-FM-3",
}

TANK_HEIGHT_MM = 3000.0
TANK_AREA_M2 = 12.0           # 1 L di atas 1 m2 = 1 mm
INITIAL_LEVEL_MM = 2500.0
PUMP_LPM = 500.0
PUMP_ON_BELOW_MM = 1200.0
PUMP_OFF_ABOVE_MM = 2750.0
SPIKE_EXTRA_LPM = 95.0

# Usulan batas alarm (sesuaikan dengan kesepakatan di task)
THRESHOLD_FLOW_HIGH_LPM = 100.0
THRESHOLD_LEVEL_LOW_MM = 800.0

STATE_FILE = ".paragon_sim_state.json"

WEEKDAY = [(0, 0.06), (5, 0.06), (6.5, 0.45), (8, 0.90), (11.5, 1.0), (12, 0.60),
           (13, 0.60), (13.5, 0.95), (16, 0.85), (17.5, 0.35), (20, 0.18),
           (22, 0.10), (24, 0.06)]
WEEKEND = [(0, 0.05), (6, 0.05), (8, 0.30), (12, 0.40), (16, 0.30), (20, 0.12), (24, 0.05)]


# ------------------------------------------------------- noise deterministik
def _u(key):
    """Angka acak 0..1 yang hanya bergantung pada key (hasil sama tiap dijalankan)."""
    return int(hashlib.md5(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def snoise(name, minute, knot, salt):
    """Noise halus -1..1: interpolasi antar titik acak tiap `knot` menit."""
    k0, r = divmod(minute, knot)
    f = r / knot
    f = f * f * (3 - 2 * f)
    a = _u(f"{name}|{salt}|{k0}") * 2 - 1
    b = _u(f"{name}|{salt}|{k0 + 1}") * 2 - 1
    return a + (b - a) * f


def interp(table, h):
    for (h0, v0), (h1, v1) in zip(table, table[1:]):
        if h0 <= h <= h1:
            return v1 if h1 == h0 else v0 + (v1 - v0) * (h - h0) / (h1 - h0)
    return table[-1][1]


def demand_profile(dt, shift_h):
    h = (dt.hour + dt.minute / 60 - shift_h) % 24
    return interp(WEEKEND if dt.weekday() >= 5 else WEEKDAY, h)


# -------------------------------------------------------------------- event
@dataclass
class Event:
    kind: str      # spike | offline | pumpfail
    device: str
    start: float   # epoch detik
    end: float

    def active(self, ts):
        return self.start <= ts < self.end


def weekday_offsets(today_ts, count):
    """Selisih hari (negatif) untuk `count` hari kerja terakhir, terbaru dulu."""
    offs, d = [], -1
    while len(offs) < count:
        if datetime.fromtimestamp(today_ts + d * 86400 + 43200, WIB).weekday() < 5:
            offs.append(d)
        d -= 1
    return offs


def default_events(today_ts):
    o = weekday_offsets(today_ts, 9)

    def at(off, hh, mm):
        return today_ts + off * 86400 + hh * 3600 + mm * 60

    return [
        Event("spike", "PARAGON-FM-2", at(o[8], 10, 20), at(o[8], 10, 45)),
        Event("spike", "PARAGON-FM-1", at(o[5], 14, 5), at(o[5], 14, 25)),
        Event("spike", "PARAGON-FM-3", at(o[0], 9, 40), at(o[0], 9, 55)),
        Event("offline", "PARAGON-FM-3", at(o[4], 13, 0), at(o[4], 17, 30)),
        Event("pumpfail", WATER_METER, at(o[2], 8, 0), at(o[2], 10, 0)),
    ]


def parse_inject(spec, start_ts):
    try:
        kind, dev, minutes = spec.split(":")
        minutes = int(minutes)
    except ValueError:
        sys.exit(f"--inject '{spec}' salah. Format: jenis:device:menit, contoh spike:FM-2:15")
    if kind not in ("spike", "offline", "pumpfail"):
        sys.exit("jenis --inject harus spike, offline, atau pumpfail")
    if not dev.startswith("PARAGON-"):
        dev = "PARAGON-" + dev
    if dev not in TOPICS:
        sys.exit(f"device {dev} tidak dikenal")
    return Event(kind, dev, start_ts, start_ts + minutes * 60)


# ------------------------------------------------------------------ simulasi
class Plant:
    def __init__(self, events, level=INITIAL_LEVEL_MM, pump_on=False):
        self.events = events
        self.level = level
        self.pump_on = pump_on

    def _active(self, kind, device, ts):
        return [e for e in self.events if e.kind == kind and e.device == device and e.active(ts)]

    def step(self, ts):
        """Maju 1 menit. Mengembalikan {device: {key: nilai}} untuk device yang online."""
        dt = datetime.fromtimestamp(ts, WIB)
        minute = int(ts // 60)

        flows = {}
        for name, cfg in FLOW_METERS.items():
            prof = demand_profile(dt, cfg["shift_h"])
            wiggle = (1 + 0.10 * snoise(name, minute, 9, "a")
                      + 0.05 * snoise(name, minute, 3, "b")
                      + 0.03 * (_u(f"{name}|w|{minute}") * 2 - 1))
            f = max(cfg["night"] * (1 + 0.25 * snoise(name, minute, 30, "n")),
                    cfg["peak"] * prof * wiggle)
            for ev in self._active("spike", name, ts):
                env = max(0.0, min(1.0, (ts - ev.start + 60) / 180, (ev.end - ts) / 180))
                f += SPIKE_EXTRA_LPM * env * (1 + 0.08 * snoise(name, minute, 2, "s"))
            flows[name] = max(0.0, f)

        # tangki: pompa histeresis, pompa bisa dipaksa mati oleh event
        if self._active("pumpfail", WATER_METER, ts):
            self.pump_on = False
        elif self.level < PUMP_ON_BELOW_MM:
            self.pump_on = True
        elif self.level >= PUMP_OFF_ABOVE_MM:
            self.pump_on = False
        inflow = PUMP_LPM * (1 + 0.02 * snoise("pump", minute, 5, "p")) if self.pump_on else 0.0
        self.level += (inflow - sum(flows.values())) / TANK_AREA_M2   # L/m2 = mm
        self.level = max(0.0, min(TANK_HEIGHT_MM, self.level))

        out = {}
        if not self._active("offline", WATER_METER, ts):
            noise = (_u(f"wm|n|{minute}") * 2 - 1) * 3
            dist = int(round(min(TANK_HEIGHT_MM, max(0.0, TANK_HEIGHT_MM - self.level + noise))))
            out[WATER_METER] = {"water_distance": dist, "water_level": int(TANK_HEIGHT_MM) - dist}
        for name, f in flows.items():
            if not self._active("offline", name, ts):
                out[name] = {"outflow_rate_lpm": round(f, 1)}
        return out


def make_payload(ts, values, fmt):
    if fmt == "tb":
        return {"ts": ts * 1000, "values": values}
    return {"ts": ts * 1000, **values}


# ---------------------------------------------------------------------- MQTT
class Publisher:
    def __init__(self, a):
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            sys.exit("paho-mqtt belum terpasang. Jalankan: pip install paho-mqtt")
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=a.client_id)
        except AttributeError:  # paho-mqtt 1.x
            self.client = mqtt.Client(client_id=a.client_id)
        if a.username:
            self.client.username_pw_set(a.username, a.password)
        if a.tls:
            self.client.tls_set()
        self.qos = a.qos
        self.last = None
        self.connected = threading.Event()
        self.client.max_inflight_messages_set(500)
        self.client.max_queued_messages_set(0)
        self.client.reconnect_delay_set(1, 30)
        self.client.on_connect = self._on_connect
        try:
            self.client.connect(a.host, a.port, keepalive=60)
        except OSError as e:
            sys.exit(f"Tidak bisa konek ke {a.host}:{a.port} -> {e}")
        self.client.loop_start()
        if not self.connected.wait(15):
            sys.exit(f"Broker {a.host}:{a.port} tidak merespons (cek host, port, username/password).")

    def _on_connect(self, client, userdata, flags, rc, *rest):
        failed = getattr(rc, "is_failure", rc != 0)
        if failed:
            print(f"Koneksi ditolak broker: {rc}", file=sys.stderr)
        else:
            self.connected.set()

    def publish(self, topic, payload):
        self.last = self.client.publish(topic, payload, qos=self.qos)

    def flush(self):
        if self.last is not None:
            self.last.wait_for_publish(timeout=60)

    def close(self):
        self.flush()
        self.client.loop_stop()
        self.client.disconnect()


# ----------------------------------------------------------------- pelaporan
def fmt_local(ts):
    return datetime.fromtimestamp(ts, WIB).strftime("%a %d-%m %H:%M")


def describe_events(events):
    print("Event terjadwal (WIB):")
    for ev in sorted(events, key=lambda e: e.start):
        print(f"  {fmt_local(ev.start)} -> {fmt_local(ev.end)}  {ev.kind:<8} {ev.device}")


def verify_events(records, events):
    by_dev = defaultdict(list)
    for ts, dev, vals in records:
        by_dev[dev].append((ts, vals))
    print("\nPemeriksaan event pada data yang dihasilkan:")
    for ev in sorted(events, key=lambda e: e.start):
        lo, hi = ev.start, ev.end + (1800 if ev.kind == "pumpfail" else 0)
        pts = [(t, v) for t, v in by_dev[ev.device] if lo <= t < hi]
        expected = int((ev.end - ev.start) / 60)
        if ev.kind == "spike":
            d = (f"puncak {max(v['outflow_rate_lpm'] for _, v in pts):.1f} L/menit "
                 f"(batas {THRESHOLD_FLOW_HIGH_LPM:.0f})") if pts else "di luar rentang data"
        elif ev.kind == "offline":
            d = f"{expected - len(pts)} dari {expected} titik tidak ada" if expected - len(pts) else "di luar rentang data"
        else:
            d = (f"level terendah {min(v['water_level'] for _, v in pts)} mm "
                 f"(batas {THRESHOLD_LEVEL_LOW_MM:.0f})") if pts else "di luar rentang data"
        print(f"  {fmt_local(ev.start)}  {ev.kind:<8} {ev.device}: {d}")


def summarize(records):
    days = defaultdict(lambda: defaultdict(list))
    for ts, dev, vals in records:
        days[datetime.fromtimestamp(ts, WIB).strftime("%Y-%m-%d %a")][dev].append(vals)
    fms = list(FLOW_METERS)
    print("\nRingkasan harian (debit: maks/rata-rata L/menit; level: min-maks mm)")
    print(f"{'hari':<15}" + "".join(f"{f[-4:]:>14}" for f in fms) + f"{'level WM-1':>16}{'titik FM-3':>12}")
    for d in sorted(days):
        row = f"{d:<15}"
        for f in fms:
            v = [x["outflow_rate_lpm"] for x in days[d][f]]
            row += f"{max(v):>7.1f}/{sum(v) / len(v):<6.1f}" if v else f"{'-':>14}"
        lv = [x["water_level"] for x in days[d][WATER_METER]]
        row += f"{min(lv):>8}-{max(lv):<7}" if lv else f"{'-':>16}"
        row += f"{len(days[d]['PARAGON-FM-3']):>12}"
        print(row)


def save_state(plant, ts):
    try:
        with open(STATE_FILE, "w") as f:
            json.dump({"level": plant.level, "pump_on": plant.pump_on, "ts": ts}, f)
    except OSError:
        pass


# ---------------------------------------------------------------------- main
def main():
    p = argparse.ArgumentParser(description="Simulator device Paragon -> MQTT",
                                formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog=__doc__)
    p.add_argument("--host", default=os.environ.get("MQTT_HOST", BROKER_HOST))
    p.add_argument("--port", type=int, default=int(os.environ.get("MQTT_PORT", BROKER_PORT)))
    p.add_argument("--username", default=os.environ.get("MQTT_USERNAME", BROKER_USERNAME))
    p.add_argument("--password", default=os.environ.get("MQTT_PASSWORD", BROKER_PASSWORD),
                   help="lebih aman lewat env MQTT_PASSWORD")
    p.add_argument("--tls", action="store_true", help="pakai TLS (biasanya port 8883)")
    p.add_argument("--qos", type=int, choices=[0, 1], default=1)
    p.add_argument("--client-id", default=BROKER_CLIENT_ID)
    p.add_argument("--format", choices=["flat", "tb"], default="flat",
                   help='flat: {"ts":..,"water_level":..}  tb: {"ts":..,"values":{..}}')
    p.add_argument("--backfill-days", type=int, default=0,
                   help="isi histori N hari ke belakang, lalu lanjut live (default 0)")
    p.add_argument("--backfill-step", type=int, default=1,
                   help="kirim tiap N menit saat backfill (1 = semua menit)")
    p.add_argument("--rate", type=float, default=200, help="pesan/detik saat backfill")
    p.add_argument("--no-live", action="store_true", help="berhenti setelah backfill")
    p.add_argument("--catch-up", action="store_true",
                   help="isi celah sejak data terakhir (dari file state) sampai sekarang, lalu lanjut live")
    p.add_argument("--inject", action="append", default=[], metavar="JENIS:DEVICE:MENIT")
    p.add_argument("--dry-run", action="store_true", help="tanpa broker, hanya cetak ringkasan")
    p.add_argument("--csv", help="(dry-run) simpan semua titik ke file CSV")
    a = p.parse_args()

    now_min = int(time.time() // 60) * 60
    today = datetime.fromtimestamp(now_min, WIB).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    events = default_events(today) + [parse_inject(s, now_min + 60) for s in a.inject]
    days = a.backfill_days or (14 if a.dry_run else 0)

    level, pump_on = INITIAL_LEVEL_MM, False
    last_ts = None
    if days == 0 and not a.dry_run and os.path.exists(STATE_FILE):
        try:
            st = json.load(open(STATE_FILE))
            level, pump_on = st["level"], st["pump_on"]
            last_ts = int(st["ts"])
            print(f"Melanjutkan dari kondisi terakhir (level {level:.0f} mm).")
        except (OSError, ValueError, KeyError):
            pass
    fill_from = None
    if a.catch_up and days == 0 and not a.dry_run:
        if last_ts is None:
            print("Catch-up: file state tidak ada, tidak ada yang diisi (langsung live).")
        elif last_ts + 60 <= now_min:
            fill_from = max(last_ts + 60, now_min - 14 * 86400)
            print(f"Catch-up: data terakhir {fmt_local(last_ts)}, "
                  f"mengisi {(now_min - fill_from) // 60 + 1} menit sampai sekarang.")
        else:
            print("Catch-up: tidak ada celah.")
    plant = Plant(events, level, pump_on)

    print(f"Batas alarm usulan: debit > {THRESHOLD_FLOW_HIGH_LPM:.0f} L/menit, "
          f"water_level < {THRESHOLD_LEVEL_LOW_MM:.0f} mm")
    describe_events(events)

    if not a.dry_run and a.host == "ISI_HOST_BROKER":
        sys.exit("Host broker belum diisi. Edit BROKER_HOST di atas skrip, atau pakai --host / env MQTT_HOST.")
    records = []
    pub = None if a.dry_run else Publisher(a)

    def send(ts, readings):
        n = 0
        for dev, vals in readings.items():
            if a.dry_run:
                records.append((ts, dev, vals))
            else:
                pub.publish(TOPICS[dev], json.dumps(make_payload(ts, vals, a.format)))
            n += 1
        return n

    try:
        if days > 0 or fill_from is not None:
            start = fill_from if fill_from is not None else now_min - days * 86400
            label = "Catch-up" if fill_from is not None else f"Backfill {days} hari"
            print(f"\n{label}: {fmt_local(start)} -> {fmt_local(now_min)} "
                  f"(tiap {a.backfill_step} menit)")
            sent, t0, ts = 0, time.time(), start
            while ts <= now_min:
                readings = plant.step(ts)
                if (ts // 60) % a.backfill_step == 0:
                    sent += send(ts, readings)
                    if pub and sent / a.rate > time.time() - t0:
                        time.sleep(sent / a.rate - (time.time() - t0))
                if not a.dry_run and ((ts - start) // 60) % 1440 == 1439:
                    print(f"  {(ts - start) // 86400 + 1} hari terkirim ({sent} pesan)")
                ts += 60
            if pub:
                pub.flush()
                save_state(plant, now_min)
                print(f"Backfill selesai: {sent} pesan.")

        if a.dry_run:
            for ts, dev, vals in records[:3]:
                print(f"\ncontoh {TOPICS[dev]}: {json.dumps(make_payload(ts, vals, a.format))}")
            summarize(records)
            verify_events(records, events)
            if a.csv:
                with open(a.csv, "w", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["time_wib", "ts_ms", "device", "key", "value"])
                    for ts, dev, vals in records:
                        for k, v in vals.items():
                            w.writerow([datetime.fromtimestamp(ts, WIB).isoformat(), ts * 1000, dev, k, v])
                print(f"\nCSV disimpan: {a.csv}")
            return

        if a.no_live:
            return

        print("\nMode live: kirim tiap menit. Ctrl+C untuk berhenti.")
        next_ts = now_min + 60
        while True:
            wait = next_ts - time.time()
            if wait > 0:
                time.sleep(wait + 0.05)
            while next_ts <= int(time.time() // 60) * 60:
                readings = plant.step(next_ts)
                send(next_ts, readings)
                save_state(plant, next_ts)
                wm = readings.get(WATER_METER)
                fl = " ".join(f"{d[-4:]}={readings[d]['outflow_rate_lpm']:.1f}" if d in readings
                              else f"{d[-4:]}=OFFLINE" for d in FLOW_METERS)
                lv = f"level={wm['water_level']}mm" if wm else "WM-1=OFFLINE"
                print(f"[{datetime.fromtimestamp(next_ts, WIB):%H:%M} WIB] {lv} {fl}")
                next_ts += 60
    except KeyboardInterrupt:
        print("\nBerhenti.")
    finally:
        if pub:
            pub.close()


if __name__ == "__main__":
    main()