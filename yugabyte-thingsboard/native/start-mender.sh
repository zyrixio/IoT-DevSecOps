#!/usr/bin/env bash
# mender, setelah node 1 sehat
./bin/yugabyted start \
  --advertise_address=192.168.35.13 \
  --join=192.168.35.10 \
  --base_dir=/home/mender/yb-data \
  --cloud_location=onprem.dc1.rack3 \
  --fault_tolerance=zone \
  --callhome=false \
  --master_flags="tablet_replicas_per_gib_limit=100000"