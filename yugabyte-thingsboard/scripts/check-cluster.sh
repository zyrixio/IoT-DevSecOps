#!/usr/bin/env bash
# Native (dari folder tarball): ./scripts/check-cluster.sh native ts_kv_2026_12
# Docker (di VM mana saja):     ./scripts/check-cluster.sh docker ts_kv_2026_12
MODE=${1:-native}
TABEL=${2:-ts_kv_2026_12}      # ganti sesuai bulan berjalan
MASTERS=192.168.35.10:7100,192.168.35.11:7100,192.168.35.13:7100

if [ "$MODE" = "docker" ]; then
  YBADMIN="docker exec yugabyte bin/yb-admin"
  YSQLSH="docker exec yugabyte bin/ysqlsh"
else
  YBADMIN="./bin/yb-admin"
  YSQLSH="./bin/ysqlsh"
fi
IP=$(hostname -I | awk '{print $1}')   # cek: harus IP 192.168.35.x

echo "== master (cari LEADER) =="
$YBADMIN --master_addresses $MASTERS list_all_masters
echo "== tserver =="
$YBADMIN --master_addresses $MASTERS list_all_tablet_servers
echo "== tablet $TABEL (cari LEADER) =="
$YBADMIN --master_addresses $MASTERS list_tablets ysql.thingsboard $TABEL
echo "== koneksi ke thingsboard di node ini =="
$YSQLSH -h "$IP" -U yugabyte \
  -c "SELECT count(*) AS koneksi FROM pg_stat_activity WHERE datname='thingsboard';"