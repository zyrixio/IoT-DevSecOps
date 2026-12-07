# YugabyteDB native (yugabyted) 3 node

Status: diuji pada 3 VM.

## Prasyarat
- 3 VM Linux, tiap VM ±4 core dan ±3,8 GiB RAM
- Antar VM bisa saling jangkau di port 7100, 9100, 5433, 15433, 7000, 9000
- Tarball YugabyteDB di-extract di tiap VM [isi: versi, dari `./bin/yugabyted version`]
- Ikuti petunjuk resmi tarball (termasuk `post_install.sh`) sesuai versi yang dipakai

## Rancangan
| Node | IP | Rack | base_dir |
|---|---|---|---|
| thingsboard-1 | 192.168.35.10 | rack1 | /home/thingsboard-1/yb-data |
| thingsboard-2 | 192.168.35.11 | rack2 | /home/thingsboard-2/yb-data |
| mender | 192.168.35.13 | rack3 | /home/mender/yb-data |

`--fault_tolerance=zone` dengan 3 rack = RF3 (cluster tahan 1 node mati).

## Langkah
1. Pastikan tidak ada proses Yugabyte lain:
   `ps aux | grep -E "yugabyted|yb-master|yb-tserver" | grep -v grep`
2. Start node 1 (`start-tb1.sh`), tunggu `yugabyted status` sehat.
3. Start node 2 dan 3 (`start-tb2.sh`, `start-mender.sh`); keduanya `--join` ke node 1.
4. Cek: `scripts/check-cluster.sh native`.
5. Lanjut ke langkah umum di README utama.

## Flag penting
`tablet_replicas_per_gib_limit=100000` pada master. yugabyted menyetel
`enforce_tablet_replica_limits=true`, dan mengubahnya jadi false tidak berhasil karena ditimpa.
Flag disimpan di `<base_dir>/conf/yugabyted.conf` (di lab: `yb_enable_read_committed_isolation=true,tablet_replicas_per_gib_limit=100000`).
Menjalankan `start` pada node yang sudah hidup hanya menyimpan konfigurasi; agar berlaku,
stop lalu start ulang node (satu per satu). Di lab, mender butuh full stop + start.
Cek dengan `ps aux | grep yb-master` dan lihat apakah flag muncul di argumen proses.

## Status, stop, UI
```bash
./bin/yugabyted status --base_dir=<base_dir>
./bin/yugabyted stop --base_dir=<base_dir>      # graceful; klien menerima error 57P01
```
yugabyted bukan service systemd, jadi `systemctl` tidak menampilkannya.

- 15433: UI yugabyted (ringkasan)
- 7000: UI master (tablet, master leader)
- 9000: UI tserver (detail node)