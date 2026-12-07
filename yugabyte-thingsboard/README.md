# YugabyteDB untuk ThingsBoard

Percobaan memakai YugabyteDB (RF3, 3 node) sebagai database ThingsBoard dan menguji
satu node mati.

| Versi | Folder | Status |
|---|---|---|
| Native (yugabyted dari tarball) | `native/` | Diuji di 3 VM (uji node mati #1 dan #2) |
| Docker | `docker/` | Belum diuji |

## Arsitektur
- 3 VM: thingsboard-1 (192.168.35.10), thingsboard-2 (.11), mender (.13); tiap VM ±4 core, ±3,8 GiB RAM
- Tiap node menjalankan `yb-master` (metadata, grup Raft, 1 leader) dan `yb-tserver` (menyimpan tablet)
- Data dipecah jadi tablet, tiap tablet punya 3 replika (1 per node) dan 1 leader tablet
- Leader master dan leader tablet itu berbeda; leader tablet ada per tablet dan tersebar di node
- ThingsBoard (Docker, di thingsboard-1) terhubung lewat JDBC multi-host ke port YSQL 5433 semua node

## Yang harus diubah agar ThingsBoard jalan di Yugabyte
1. `tablet_replicas_per_gib_limit=100000` pada master. Batas tablet default terlalu kecil
   (instalasi gagal "756 > 754").
2. Hapus `WITH (FILLFACTOR=95)` pada 3 index skema ThingsBoard (LSM storage tidak mendukungnya).
   Lihat `thingsboard/patch-fillfactor.md`.
3. Naikkan `yb_wait_for_backends_catalog_version_timeout` pada database (mitigasi untuk error
   "timed out waiting for postgres backends to catch up"; penyebab pasti tidak terbukti).

## Langkah umum
1. Jalankan cluster: `native/README.md` atau `docker/README.md`.
2. Cek cluster: `scripts/check-cluster.sh` (3 master, 3 tserver ALIVE).
3. Buat database (sekali, dari satu node):
   ```sql
   CREATE DATABASE thingsboard;
   ALTER DATABASE thingsboard SET yb_wait_for_backends_catalog_version_timeout = '10min';
   ```
4. Patch skema dan install ThingsBoard: `thingsboard/patch-fillfactor.md`.
5. Arahkan datasource ThingsBoard: `thingsboard/docker-compose.snippet.yaml`.
6. Uji node mati dan cek data: `results/` dan `scripts/queries.sql`.

## Temuan
- `ts_kv` bulanan hanya 1 tablet pada lab ini, jadi tulis telemetri lewat satu leader. Replika di 3 node
  melindungi dari node mati, tapi belum membagi beban tulis.
- Ada atau tidaknya data hilang saat node mati ditentukan konfigurasi retry queue ThingsBoard,
  bukan hanya database.
- Yugabyte belum didukung resmi oleh ThingsBoard; skema perlu dipatch.
- Dokumentasi Yugabyte menyebut Docker untuk 1 node/1 host; Docker multi-host dianggap development.
- Ringkasan hasil dan kesimpulan: `results/`.

## Keamanan
- `.env` tidak di-commit; pakai `.env.example`.
- Ganti password bawaan `yugabyte` bila dipakai di luar lab.
- IP, token device, dan nama host pada contoh adalah placeholder/data lab.

## Kesimpulan singkat
Untuk kebutuhan ini lebih disarankan PostgreSQL + Patroni; lihat folder `patroni-thingsboard`.