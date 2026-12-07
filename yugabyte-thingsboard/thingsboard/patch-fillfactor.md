# Patch fillfactor untuk ThingsBoard di Yugabyte

Skrip `schema-entities-idx-psql-addon.sql` bawaan ThingsBoard memakai `WITH (FILLFACTOR=95)` pada 3 index
(`idx_converter_debug_event_main`, `idx_integration_debug_event_main`, `idx_raw_data_event_main`).
Yugabyte memakai LSM storage yang tidak mendukung fillfactor, sehingga instalasi gagal.
Fillfactor di PostgreSQL biasa menyisakan ruang kosong di tiap halaman index agar update tidak
memecah halaman; di Yugabyte konsep itu tidak berlaku, jadi opsi ini cukup dihapus.

Ambil file asli dari image lalu patch (jangan commit file aslinya):
```bash
cd ~/thingsboard
sudo docker compose run --rm --no-deps --entrypoint cat mytb \
  /usr/share/thingsboard/data/sql/schema-entities-idx-psql-addon.sql \
  > schema-entities-idx-psql-addon.sql

sed -i -E 's/ WITH \(FILLFACTOR=[0-9]+\)//Ig' schema-entities-idx-psql-addon.sql

grep -ci fillfactor schema-entities-idx-psql-addon.sql      # harus 0
grep -c 'CREATE INDEX' schema-entities-idx-psql-addon.sql   # 9 pada versi kita
```

Install ThingsBoard dengan file yang sudah dipatch (`mytb` = nama service di compose):
```bash
sudo docker compose run --rm \
  -v ~/thingsboard/schema-entities-idx-psql-addon.sql:/usr/share/thingsboard/data/sql/schema-entities-idx-psql-addon.sql:ro \
  -e INSTALL_TB=true -e LOAD_DEMO=true mytb 2>&1 | tee ~/install.log
```

Verifikasi: `\d+ ts_kv` di ysqlsh, dan cek jumlah tabel (±98 tabel user pada lab kita).