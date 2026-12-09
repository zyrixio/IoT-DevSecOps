# Paragon MQTT Simulator

Simulator device **Paragon** yang mempublikasikan data ke broker MQTT (Mosquitto), untuk membangun dan menguji dashboard ThingsBoard tanpa menunggu device asli terpasang.

Satu skrip Python (`paragon_simulator.py`) mensimulasikan 4 device:

| Device | Jenis | Topic | Key telemetry |
|---|---|---|---|
| `PARAGON-WM-1` | Water meter (tangki) | `paragon/water_meter/PARAGON-WM-1` | `water_distance` (mm), `water_level` (mm) |
| `PARAGON-FM-1` | Flow meter | `paragon/flow_meter/PARAGON-FM-1` | `outflow_rate_lpm` (L/menit) |
| `PARAGON-FM-2` | Flow meter | `paragon/flow_meter/PARAGON-FM-2` | `outflow_rate_lpm` |
| `PARAGON-FM-3` | Flow meter | `paragon/flow_meter/PARAGON-FM-3` | `outflow_rate_lpm` |

Interval kirim: **1 menit** per device.

## Isi

- [Kebutuhan](#kebutuhan)
- [Konfigurasi broker](#konfigurasi-broker)
- [Cara pakai cepat](#cara-pakai-cepat)
- [Tiga mode: live, backfill, catch-up](#tiga-mode-live-backfill-catch-up)
- [Daftar opsi](#daftar-opsi)
- [Format payload](#format-payload)
- [Model data yang disimulasikan](#model-data-yang-disimulasikan)
- [Kejadian khusus (event)](#kejadian-khusus-event)
- [Integrasi ThingsBoard](#integrasi-thingsboard)
- [Menjalankan sebagai service (systemd)](#menjalankan-sebagai-service-systemd)
- [Validasi data di ThingsBoard](#validasi-data-di-thingsboard)
- [Troubleshooting](#troubleshooting)
- [Keamanan](#keamanan)

## Kebutuhan

- Python 3.8 atau lebih baru
- Paket `paho-mqtt` (versi 1.x maupun 2.x didukung)
- Broker MQTT yang bisa dijangkau (mis. Mosquitto)

```bash
pip install paho-mqtt
# atau di Debian/Ubuntu tanpa venv:
sudo apt install python3-paho-mqtt
```

Mode `--dry-run` tidak membutuhkan broker maupun `paho-mqtt`.

## Konfigurasi broker

Host dan kredensial bisa diisi dengan tiga cara. Prioritas: **argumen CLI > environment variable > nilai di skrip**.

1. **Di skrip**, blok `BROKER_*` di bagian atas file:
   ```python
   BROKER_HOST = "ISI_HOST_BROKER"
   BROKER_PORT = 1883            # 8883 kalau pakai TLS (tambahkan --tls)
   BROKER_USERNAME = "ISI_USERNAME"
   BROKER_PASSWORD = "ISI_PASSWORD"
   ```
2. **Environment variable:** `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME`, `MQTT_PASSWORD`.
3. **Argumen CLI:** `--host`, `--port`, `--username`, `--password`.

Kalau host masih `ISI_HOST_BROKER`, skrip berhenti dengan pesan yang jelas (kecuali `--dry-run`).

> Jangan commit skrip ke git setelah password diisi di dalamnya. Lebih aman lewat environment variable. Lihat [Keamanan](#keamanan).

## Cara pakai cepat

```bash
# 1) Lihat dulu data yang akan dihasilkan, tanpa broker
python paragon_simulator.py --dry-run

# 2) Kirim live tiap menit (data baru saja)
python paragon_simulator.py

# 3) Isi histori 14 hari ke belakang, lalu lanjut live
python paragon_simulator.py --backfill-days 14 --rate 20

# 4) Isi celah setelah simulator sempat mati, lalu lanjut live
python paragon_simulator.py --catch-up --rate 10
```

Mode live baru mengirim pesan pertama di pergantian menit berikutnya, jadi tunggu sampai 60 detik. Setelah itu skrip mencetak satu baris per menit:

```
[16:45 WIB] level=2497mm FM-1=36.5 FM-2=22.3 FM-3=14.0
```

Berhenti dengan **Ctrl+C**.

Uji dari sisi broker:

```bash
mosquitto_sub -h HOST -u USER -P PASS -t 'paragon/#' -v
```

## Tiga mode: live, backfill, catch-up

### Live (default)

Mengirim data baru tiap menit tanpa henti. Kondisi terakhir (level tangki dan status pompa) disimpan di file **`.paragon_sim_state.json`** di folder tempat skrip dijalankan, sehingga saat dijalankan ulang, level tangki melanjutkan dari posisi terakhir.

Mode live **tidak menyusul** menit yang terlewat saat simulator mati. Untuk itu pakai `--catch-up`.

### Backfill (`--backfill-days N`)

Mengirim histori N hari ke belakang sejak waktu skrip dijalankan, tiap menit, lalu lanjut live. Timestamp (`ts`) dikirim mundur, jadi di ThingsBoard datanya tercatat di waktu aslinya.

- Level tangki dihitung dari 2500 mm di awal jendela. Menjalankan backfill lagi menghasilkan lintasan `water_level` yang berbeda dari sebelumnya (debit flow meter tetap sama).
- Jalankan histori **sekali saja**, dan hentikan simulator live lain sebelum menjalankannya.
- 14 hari = ± 20.160 titik per device, sekitar 80.600 pesan total.

Perkiraan waktu (80.600 pesan):

| `--rate` | Waktu |
|---|---|
| 200 (default) | ± 7 menit |
| 50 | ± 27 menit |
| 20 | ± 67 menit |
| 10 | ± 2 jam 15 menit |

Kalau data di ThingsBoard bolong, turunkan `--rate` (lihat [Troubleshooting](#troubleshooting)).

### Catch-up (`--catch-up`)

Mengisi hanya celah sejak titik terakhir yang tercatat di `.paragon_sim_state.json` sampai sekarang, dengan level tangki yang nyambung, lalu lanjut live.

- Mulai tepat satu menit setelah `ts` di file state.
- Maksimal 14 hari ke belakang.
- Kalau tidak ada celah, tidak ada yang dikirim. Kalau file state tidak ada, skrip langsung live.
- Harus dijalankan dari **folder yang sama** dengan file state.
- Aman dipasang permanen di service: setiap restart, celahnya terisi otomatis.

Tambahkan `--no-live` kalau hanya mau mengisi lalu berhenti.

## Daftar opsi

| Opsi | Default | Keterangan |
|---|---|---|
| `--host` | env `MQTT_HOST` atau `BROKER_HOST` | Alamat broker |
| `--port` | env `MQTT_PORT` atau `BROKER_PORT` | Port broker (1883 / 8883) |
| `--username` | env `MQTT_USERNAME` | Username broker |
| `--password` | env `MQTT_PASSWORD` | Password broker (lebih aman lewat env) |
| `--tls` | mati | Pakai TLS |
| `--qos {0,1}` | `1` | QoS publish. QoS 1 disarankan agar tidak ada pesan hilang |
| `--client-id` | `paragon-simulator` | Client ID MQTT |
| `--format {flat,tb}` | `flat` | Format payload, lihat di bawah |
| `--backfill-days N` | `0` | Isi histori N hari ke belakang, lalu lanjut live |
| `--backfill-step N` | `1` | Kirim tiap N menit saat backfill (1 = semua menit) |
| `--rate R` | `200` | Pesan per detik saat backfill atau catch-up |
| `--no-live` | mati | Berhenti setelah backfill atau catch-up |
| `--catch-up` | mati | Isi celah sejak data terakhir (dari file state), lalu lanjut live |
| `--inject JENIS:DEVICE:MENIT` | - | Picu kejadian mulai menit berikutnya (bisa dipakai berkali-kali) |
| `--dry-run` | mati | Hitung dan cetak ringkasan tanpa broker |
| `--csv FILE` | - | (dengan `--dry-run`) simpan semua titik ke CSV |

Contoh `--inject` (jenis: `spike`, `offline`, `pumpfail`):

```bash
python paragon_simulator.py --inject spike:FM-2:15 --inject pumpfail:WM-1:120
```

## Format payload

`ts` selalu dalam **milidetik** (Unix epoch), selalu kelipatan 60 detik.

**`--format flat`** (default):

```json
{"ts": 1796536380000, "water_distance": 503, "water_level": 2497}
{"ts": 1796536380000, "outflow_rate_lpm": 24.3}
```

**`--format tb`**:

```json
{"ts": 1796536380000, "values": {"water_distance": 503, "water_level": 2497}}
```

## Model data yang disimulasikan

Data dibuat saling konsisten, bukan acak murni.

**Tangki (water meter)**

- Tinggi tangki 3000 mm, luas 12 m². Sensor ultrasonik mengukur jarak ke permukaan air, sehingga `water_level = 3000 - water_distance`.
- Air keluar tangki = jumlah debit FM-1 + FM-2 + FM-3. Level turun mengikuti pemakaian.
- Pompa isi (500 L/menit) menyala saat level < 1200 mm dan mati saat level ≥ 2750 mm, sehingga level berbentuk gigi gergaji di jam kerja dan hampir datar di malam hari.
- Level awal 2500 mm.

**Flow meter**

| Device | Debit puncak | Debit malam | Geser jam |
|---|---|---|---|
| FM-1 (lini produksi) | 60 L/menit | 4 | 0 jam |
| FM-2 (utilitas) | 40 L/menit | 3 | +0,5 jam |
| FM-3 (sanitasi/kantor) | 25 L/menit | 2 | -0,5 jam |

**Pola harian (WIB)**

- Hari kerja: ramai 07.00 sampai 16.00 dengan penurunan saat istirahat siang, sepi di malam hari.
- Akhir pekan: jauh lebih rendah.
- Ditambah noise halus supaya tidak berbentuk garis kaku. Noise bersifat **deterministik**: menit yang sama menghasilkan nilai yang sama.

## Kejadian khusus (event)

Untuk menguji alarm threshold. Event bawaan dipasang otomatis pada **hari kerja** dalam 9 hari kerja terakhir sebelum hari skrip dijalankan:

| Event | Device | Durasi | Efek |
|---|---|---|---|
| `spike` | FM-2, FM-1, FM-3 (tiga kali, di hari berbeda) | 25 / 20 / 15 menit | Debit naik hingga ± 125 sampai 150 L/menit |
| `offline` | FM-3 | 4,5 jam | Tidak ada data sama sekali (celah) |
| `pumpfail` | WM-1 | 2 jam | Pompa mati, level turun melewati batas bawah (± 250 sampai 400 mm) |

Catatan:

- Tanggal event **bergeser mengikuti hari skrip dijalankan**, dan hanya berlaku untuk data masa lalu (backfill atau catch-up). Mode live tidak memunculkan event bawaan.
- Untuk menguji alarm secara langsung saat live, pakai `--inject`.

Batas alarm usulan (ubah `THRESHOLD_*` di bagian atas skrip kalau berbeda dari kesepakatan):

| Alarm | Batas |
|---|---|
| Debit tinggi | `outflow_rate_lpm` > 100 L/menit |
| Level rendah | `water_level` < 800 mm |

## Integrasi ThingsBoard

Pola yang dipakai: simulator → Mosquitto → **MQTT integration** ThingsBoard (subscribe) → uplink data converter → device.

> Mosquitto hanya meneruskan pesan, **tidak menyimpan histori**. Integrasi ThingsBoard harus sudah aktif sebelum backfill atau catch-up dijalankan, kalau tidak pesannya hilang.

**Integration** (Integrations center → Integrations → Add, tipe MQTT):

- Host, port, dan credentials broker (Basic).
- Topic filter `paragon/#`, QoS 1.
- Uplink converter: yang di bawah. Downlink converter dikosongkan (tidak dipakai).
- Aktifkan opsi buat device otomatis. Device yang sudah ada dipakai kalau namanya **persis sama** (case-sensitive).

**Uplink data converter** (tipe Custom, bahasa JavaScript, content type JSON):

```javascript
function decoder(payload, metadata) {
    var data;
    if (Array.isArray(payload)) {
        var text = '';
        for (var i = 0; i < payload.length; i++) {
            text += String.fromCharCode(payload[i] & 0xFF);
        }
        data = JSON.parse(text);
    } else if (typeof payload === 'string') {
        data = JSON.parse(payload);
    } else {
        data = payload;
    }

    // paragon/<jenis>/<nama device>
    var parts = String(metadata['topic']).split('/');
    var deviceName = parts[parts.length - 1];   // PARAGON-WM-1, PARAGON-FM-1, ...
    var deviceType = parts[parts.length - 2];   // water_meter / flow_meter

    var ts = data.ts ? Number(data.ts) : Date.now();

    var source = (data.values && typeof data.values === 'object') ? data.values : data;
    var values = {};
    for (var key in source) {
        if (key === 'ts' || key === 'values') continue;
        var v = source[key];
        if (v !== null && typeof v === 'object') continue;
        values[key] = v;
    }

    return {
        deviceName: deviceName,
        deviceType: deviceType,
        telemetry: { ts: ts, values: values }
    };
}
```

Uji di panel test converter:

- Payload: `{"ts": 1796536380000, "water_distance": 503, "water_level": 2497}`
- Metadata: `{"topic": "paragon/water_meter/PARAGON-WM-1"}`
- Hasil harus `deviceName: "PARAGON-WM-1"`, `deviceType: "water_meter"`, dan `ts` sama dengan payload. Kalau `ts` berbeda, data historis akan tercatat di tanggal yang salah.

## Menjalankan sebagai service (systemd)

Untuk server Linux. Contoh `/etc/systemd/system/paragon-sim.service`:

```ini
[Unit]
Description=Paragon MQTT simulator (live)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=NAMA_USER
WorkingDirectory=/path/ke/folder/skrip
Environment=PYTHONUNBUFFERED=1
ExecStart=/usr/bin/python3 paragon_simulator.py --catch-up
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now paragon-sim
journalctl -u paragon-sim -f
```

Catatan:

- `WorkingDirectory` penting karena file `.paragon_sim_state.json` disimpan di sana.
- `PYTHONUNBUFFERED=1` agar baris per menit langsung muncul di log.
- Jangan pasang `--backfill-days` di service: setiap restart akan mengirim ulang histori dan `water_level` melompat. `--catch-up` aman.
- Kalau kredensial disimpan di file env, pakai `EnvironmentFile=` dan `chmod 600`.
- Jangan jalankan skrip dengan `sudo`, supaya file state tidak dimiliki root.
- Pastikan hanya **satu** simulator yang mengirim (laptop atau server, bukan keduanya).

## Validasi data di ThingsBoard

Buat dashboard sementara dengan widget **Timeseries table**, ambil keempat device, dan atur time window:

- Last 14 days, zona waktu Asia/Jakarta
- Aggregation **Count**, grouping interval **1 hour**

Hasil yang benar: tiap jam penuh bernilai **60**. Angka di bawah 60, atau jam yang tidak muncul sama sekali, berarti ada pesan yang hilang. Pengecualian yang disengaja: celah FM-3 saat event `offline`.

Untuk melihat data per menit, ubah **Aggregation** ke **None** dan naikkan **Limit** ke minimal 20.200. Tabel per jam yang tampil secara default adalah hasil agregasi Average, bukan data yang tersimpan per jam.

## Troubleshooting

| Gejala | Penyebab dan solusi |
|---|---|
| `paho-mqtt belum terpasang` | `pip install paho-mqtt` atau `sudo apt install python3-paho-mqtt` |
| `Host broker belum diisi` | Isi `BROKER_HOST`, atau pakai `--host` / `MQTT_HOST` |
| `Tidak bisa konek` / `tidak merespons` | Host atau port salah, firewall, atau kredensial salah |
| `mosquitto_sub` tidak menampilkan apa-apa | Tunggu sampai 60 detik (live baru kirim di pergantian menit). Cek ACL: user perlu hak publish dan subscribe ke `paragon/#`. Debug dengan `mosquitto_sub -d` |
| Semua data histori menumpuk di satu jam di ThingsBoard | Converter tidak membaca `ts`. Perbaiki converter, lalu kirim ulang histori |
| Data bolong di ThingsBoard (jam kosong atau Count < 60) | Pesan hilang saat dikirim, kemungkinan antrean Mosquitto atau integration penuh (default `max_queued_messages` 1000). Turunkan `--rate` (mis. 10), atau minta admin menaikkan `max_queued_messages`. Ulangi perintah yang sama, titik yang sudah ada hanya tertimpa nilai yang sama |
| `unrecognized arguments: --catch-up` | File yang dijalankan bukan versi yang punya `--catch-up` |
| `Catch-up: file state tidak ada` | Perintah dijalankan dari folder yang salah, atau simulator terakhir berjalan di folder lain. Pindah ke folder yang berisi `.paragon_sim_state.json` |
| Device ganda di ThingsBoard | Nama device tidak persis sama (huruf besar/kecil, tanda hubung). Hapus yang baru dan samakan namanya |
| `water_level` melompat-lompat | Ada dua simulator yang mengirim bersamaan. Hentikan salah satu |
| Error `Please contact system administrator` di integration | Error umum ThingsBoard. Lihat event Lifecycle integration, dan minta admin memeriksa log integration executor di server |

Mengecek proses simulator yang sedang jalan:

```powershell
# Windows PowerShell
Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
  Where-Object { $_.CommandLine -like "*paragon*" } |
  Select-Object ProcessId, ParentProcessId, CommandLine | Format-List
```

```bash
# Linux
pgrep -af paragon
```

## Keamanan

- Jangan menempel password, API key, `secret`, atau `routingKey` integration di chat atau dokumen bersama. Ganti kredensial yang sempat terpapar.
- Kalau password diisi langsung di skrip: `chmod 600 paragon_simulator.py` di Linux, dan jangan commit ke git.
- Pakai user broker khusus simulator dengan hak minimal (publish ke `paragon/#`), terpisah dari user integration ThingsBoard (subscribe ke `paragon/#`).
- Aktifkan TLS (`--tls`, port 8883) kalau broker diakses lewat jaringan yang tidak tepercaya.
- Data ini **hanya data simulasi**. Tandai dan bersihkan setelah demo atau serah terima, sesuai aturan tim.