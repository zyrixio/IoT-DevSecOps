# Retry queue ThingsBoard (kunci agar data tidak hilang saat failover)

Secara default queue Main memakai strategi "Skip all failures": pesan yang gagal ditulis ke
database saat failover dibuang. Dengan retry, pesan diulang sampai database kembali tersedia.

Cara mengubah (login sebagai System Administrator): Settings → Queues → Main →
strategi pemrosesan "Retry failed and timed-out", Number of retries = 60

Catatan: retry hanya menolong selama ThingsBoard dan message queue tetap hidup. Untuk produksi,
ThingsBoard merekomendasikan Kafka sebagai message queue (replication factor 3, minimal 3 broker),
karena queue in-memory hilang bila node ThingsBoard-nya mati. 