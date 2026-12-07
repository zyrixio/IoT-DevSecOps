# YugabyteDB di Docker (3 VM)

**Status: belum diuji.** Disusun dari dokumentasi Yugabyte dan diskusi forum, bukan dari
konfigurasi yang terbukti di lab ini.

## Catatan risiko
- Dokumentasi Yugabyte membahas Docker untuk 1 node/1 host; multi-host dianggap development.
- Docker bridge antar host gagal (node join tidak bisa menjangkau master). yugabyted hanya
  bind ke satu network, jadi di sini dipakai `network_mode: host` dengan `--advertise_address`
  = IP VM. Ini rancangan, bukan konfigurasi yang dijamin dokumentasi.
- User di dalam image harus bisa menulis ke folder data. Jika error "Permission denied":
  `docker run --rm --entrypoint id yugabytedb/yugabyte:<tag>` lalu
  `sudo chown -R <uid>:<gid> ~/yb-data`.
- Samakan `YB_VERSION` dengan versi native bila ingin membandingkan hasil.

## Persiapan (tiap VM)
```bash
ps aux | grep -E "yugabyted|yb-master|yb-tserver" | grep -v grep     # native harus mati
sudo ss -ltnp | grep -E ":(5433|7000|7100|9000|9100|15433)\b"        # port harus bebas
mkdir -p ~/yb-data                                                   # folder baru, bukan data native
cp .env.example .env    # lalu isi sesuai tabel di bawah
```

| Node | NODE_IP | RACK | YB_JOIN_FLAG |
|---|---|---|---|
| thingsboard-1 | 192.168.35.10 | rack1 | (kosong) |
| thingsboard-2 | 192.168.35.11 | rack2 | `--join=192.168.35.10` |
| mender | 192.168.35.13 | rack3 | `--join=192.168.35.10` |

## Jalankan
Urutan: tb1 dulu, tunggu sehat, baru tb2 dan mender.
```bash
docker compose up -d
docker compose logs -f yugabyte
docker exec -it yugabyte bin/yugabyted status --base_dir=/home/yugabyte/yb_data
./scripts/check-cluster.sh docker
```

## SQL
```bash
docker exec -it yugabyte bin/ysqlsh -h 192.168.35.10 -U yugabyte
```
Pakai IP node (bukan localhost), karena yugabyted hanya mendengarkan di `advertise_address`.

## Stop / mati paksa / nyalakan
```bash
docker compose stop          # graceful (SIGTERM)
docker kill yugabyte         # mati paksa (SIGKILL), lebih keras dari uji native
docker compose up -d
```
`restart: "no"` dipakai agar container tidak hidup lagi sendiri saat uji. Untuk produksi
ganti `unless-stopped`.