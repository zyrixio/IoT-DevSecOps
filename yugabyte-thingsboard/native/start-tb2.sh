#!/usr/bin/env bash
# thingsboard-2, setelah node 1 sehat
./bin/yugabyted start \
  --advertise_address=192.168.35.11 \
  --join=192.168.35.10 \
  --base_dir=/home/thingsboard-2/yb-data \
  --cloud_location=onprem.dc1.rack2 \
  --fault_tolerance=zone \
  --callhome=false \
  --master_flags="tablet_replicas_per_gib_limit=100000"