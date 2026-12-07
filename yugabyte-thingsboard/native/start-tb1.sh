#!/usr/bin/env bash
# thingsboard-1, dari folder hasil extract tarball
./bin/yugabyted start \
  --advertise_address=192.168.35.10 \
  --base_dir=/home/thingsboard-1/yb-data \
  --cloud_location=onprem.dc1.rack1 \
  --fault_tolerance=zone \
  --callhome=false \
  --master_flags="tablet_replicas_per_gib_limit=100000"