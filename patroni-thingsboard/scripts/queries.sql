-- Jalankan di Leader (psql -h <IP leader> -p 5434 -U postgres thingsboard).

-- 1. Jumlah data per device (isi <START_MS>/<END_MS> dari START/END simulator, milidetik).
--    seharusnya = jumlah device x detik (10 device x 300 detik = 3000; per device 300)
SELECT COALESCE(dv.name,'TOTAL') AS device,
       count(*) AS tersimpan,
       CASE WHEN dv.name IS NULL THEN 3000 ELSE 300 END AS seharusnya,
       count(*) - CASE WHEN dv.name IS NULL THEN 3000 ELSE 300 END AS selisih
FROM ts_kv t JOIN device dv ON dv.id = t.entity_id
WHERE t.ts BETWEEN <START_MS> AND <END_MS>
GROUP BY ROLLUP(dv.name)
ORDER BY dv.name NULLS LAST;

-- 2. Celah waktu per device (> 1,5 detik)
SELECT dv.name, to_timestamp(prev_ts/1000.0) AS dari, to_timestamp(ts/1000.0) AS sampai,
       (ts - prev_ts) AS gap_ms
FROM (
  SELECT entity_id, ts, lag(ts) OVER (PARTITION BY entity_id ORDER BY ts) AS prev_ts
  FROM ts_kv WHERE ts BETWEEN <START_MS> AND <END_MS>
) x JOIN device dv ON dv.id = x.entity_id
WHERE ts - prev_ts > 1500
ORDER BY dv.name, ts;

-- 3. Status replikasi (di Leader)
SELECT client_addr, state, sync_state FROM pg_stat_replication;

-- 4. Apakah node ini read-only (true = replica)
SELECT pg_is_in_recovery();