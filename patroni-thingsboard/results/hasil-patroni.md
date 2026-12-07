# Hasil uji node mati: PostgreSQL + Patroni

Dokumen ini berisi format pencatatan dan temuan umum. Angka (T0/T1/T2 dan lainnya) tidak
ditetapkan di sini karena bergantung pada lingkungan dan konfigurasi; catat sendiri tiap kali uji.

Lingkungan lab: 3 VM, Patroni + etcd (Docker), ThingsBoard di thingsboard-1 dengan JDBC
multi-host `targetServerType=primary`, retry queue 60. Simulator: 10 device (PM121–PM130),
1 data/detik per device (MQTT).

## Temuan (lab)
- Dengan retry queue 60, tidak ada data hilang saat node Leader mati.
- Saat failover, Leader lama sempat read-only, dan failover berjalan lama.
- Hilang atau tidaknya data ditentukan retry queue ThingsBoard, bukan hanya database.

## Template pencatatan
| Item | Cara mendapatkan | Catatan |
|---|---|---|
| Leader awal | `patronictl list` | sebelum uji |
| Mode replikasi | `patronictl show-config` (cari `synchronous_mode`) | asynchronous atau synchronous |
| Cara mematikan | `docker compose stop patroni`, `docker kill`, atau matikan VM | graceful atau paksa |
| T0 | jam node dimatikan | |
| T1 | jam Leader baru terpilih | `patronictl history` atau log Patroni |
| T2 | jam ThingsBoard menulis lagi | log ThingsBoard atau gap query |
| Error di ThingsBoard | log ThingsBoard | |
| Window / tersimpan / seharusnya | `scripts/queries.sql` query 1 | |

Failover time = T2 − T0; yang menentukan antara lain `ttl`, `loop_wait`, dan `retry_timeout` di `patroni.yml`.

## Kesimpulan dan rekomendasi
PostgreSQL + Patroni direkomendasikan untuk ThingsBoard ini:
- PostgreSQL standar, tanpa patch skema.
- Failover otomatis, tahan 1 node mati dari 3.
- Syarat: retry queue ThingsBoard diatur dan durasi failover diterima.
- Tambahan yang disarankan (belum diuji): Kafka sebagai message queue (RF 3, ≥ 3 broker).
- Batasan: tulis tetap lewat satu Leader (tidak scale-out).