#!/usr/bin/env bash
# Jalankan di VM mana saja, dari folder patroni/ (tempat docker-compose.yml berada).
set -u
echo "== etcd =="
sudo docker compose exec etcd etcdctl endpoint health --cluster
echo "== patroni (cari 1 Leader + 2 Replica streaming, Lag 0) =="
sudo docker compose exec patroni /opt/patroni/bin/patronictl -c /etc/patroni.yml list
echo "== riwayat failover =="
sudo docker compose exec patroni /opt/patroni/bin/patronictl -c /etc/patroni.yml history
echo "== siapa primary (200 = primary) =="
for ip in 192.168.35.10 192.168.35.11 192.168.35.13; do
  printf "%s: " "$ip"
  curl -s -o /dev/null -w "%{http_code}\n" "http://$ip:8008/primary"
done