# PostgreSQL + Patroni untuk ThingsBoard

PostgreSQL 3 node dengan Patroni (HA, failover otomatis) dan etcd 3 node sebagai penyimpan
state cluster, dipakai sebagai database ThingsBoard. Status: diuji di 3 VM (uji node mati).

## Arsitektur
- 3 VM: thingsboard-1 / tb1 (192.168.35.10), thingsboard-2 / tb2 (.11), mender (.13);
  tiap VM ±4 core, ±3,8 GiB RAM
- Tiap VM menjalankan etcd + Patroni/PostgreSQL 18 (Docker, `network_mode: host`)
- 1 node Leader (baca/tulis) dan 2 Replica (streaming); etcd menentukan siapa Leader
- PostgreSQL di port 5434, REST API Patroni di 8008, etcd di 2379/2380
- Postgres baseline di thingsboard-1:5432 tidak disentuh
- ThingsBoard (Docker, di thingsboard-1) memakai JDBC multi-host dengan `targetServerType=primary`,
  sehingga driver sendiri memilih node Leader. Tidak perlu HAProxy; HAProxy tunggal justru
  menjadi titik gagal baru.

## Langkah
1. Persiapan dan jalankan cluster: `patroni/` (lihat bagian "Jalankan" di bawah).
2. Cek: `scripts/check-cluster.sh` (3 etcd healthy, 1 Leader + 2 Replica streaming).
3. Buat database di Leader: `CREATE DATABASE thingsboard;`
4. Install ThingsBoard dan arahkan datasource: `thingsboard/docker-compose.snippet.yaml`.
   Tidak ada patch skema yang dibutuhkan (PostgreSQL asli).
5. Atur retry queue: `thingsboard/queue-retry.md`.
6. Uji node mati: `results/hasil-patroni.md`.

## Jalankan
Persiapan di ketiga VM:
```bash
free -h
sudo ss -ltn | grep -E ':(2379|2380|8008|5434)\s'    # harus kosong
sudo ufw status                                      # jika aktif, buka 2379, 2380, 8008, 5434 antar VM
```

Di tiap VM: salin folder `patroni/`, `cp .env.example .env`, isi sesuai tabel, `chmod 600 .env`.

| VM | NODE_NAME | NODE_IP |
|---|---|---|
| thingsboard-1 | tb1 | 192.168.35.10 |
| thingsboard-2 | tb2 | 192.168.35.11 |
| mender | mender | 192.168.35.13 |

Password harus sama di ketiga VM. Lalu nyalakan di ketiga VM hampir bersamaan
(etcd 3 anggota butuh minimal 2 yang hidup untuk kuorum):
```bash
sudo docker compose up -d --build
```

## Temuan
- Dengan retry queue 60, tidak ada data hilang saat node Leader mati.
- Saat failover, Leader lama sempat read-only dan failover berjalan lama
  (durasi bergantung pada `ttl`, `loop_wait`, `retry_timeout`; cara mengukurnya di `results/`).
  - Replikasi asynchronous bisa kehilangan transaksi yang belum sampai ke replica;
  `synchronous_mode` bisa mengurangi ini, dengan biaya latensi tulis (lihat `results/`).
- Kafka sebagai message queue (rekomendasi, belum diuji): lihat kesimpulan di `results/`.

## Keamanan
`.env` tidak di-commit. `pg_hba` di `patroni.yml` longgar untuk lab (`0.0.0.0/0`); batasi
untuk produksi. Ganti semua password contoh.

## Kesimpulan
Ini yang direkomendasikan untuk kebutuhan ThingsBoard ini: PostgreSQL standar (tanpa patch),
failover otomatis, dan konfigurasi sederhana. Syaratnya retry queue ThingsBoard diatur dan
failover yang lama diterima. Pembanding: `yugabyte-thingsboard`.