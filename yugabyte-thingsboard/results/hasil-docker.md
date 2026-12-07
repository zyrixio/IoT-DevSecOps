# Hasil uji node mati: YugabyteDB Docker

**Belum diuji.**

Prosedur:
1. `./scripts/check-cluster.sh docker ts_kv_<tahun>_<bulan>`: catat node pemegang leader tablet.
2. Catat jam START, jalankan simulator (`sim.py --host ... --tokens ... --duration 300`).
3. Setelah ±1 menit: `docker kill yugabyte` di node leader (mati paksa).
4. Pantau log ThingsBoard dan leader baru lewat `check-cluster.sh` dari node lain.
5. `docker compose up -d`, cek tserver kembali ALIVE.
6. Setelah simulator selesai, jalankan query 1 dan 2 di `scripts/queries.sql`.

| | |
|---|---|
| Versi image | [isi] |
| Window data | [isi] |
| Seharusnya | [isi] |
| Node dimatikan / T0 | [isi] |
| Leader baru / T1 | [isi] |
| Data hilang | [isi] |
| Error di ThingsBoard | [isi] |