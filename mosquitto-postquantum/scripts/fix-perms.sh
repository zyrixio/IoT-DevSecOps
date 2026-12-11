#!/usr/bin/env bash
# Mosquitto di dalam container berjalan sebagai user "mosquitto", bukan root.
# server.key dan acl harus milik user itu, kalau tidak broker gagal dengan
# "Permission denied". Jalankan setelah scripts/pki.sh server.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

MQ_UID="$(sudo docker run --rm --entrypoint id mqtt-pqc -u mosquitto)"
MQ_GID="$(sudo docker run --rm --entrypoint id mqtt-pqc -g mosquitto)"

sudo chown "$MQ_UID:$MQ_GID" certs/server.key config/acl
sudo chmod 600 certs/server.key config/acl
echo "Selesai. Ubah config/acl dengan: sudo tee config/acl (bukan sed -i), lalu reload broker."