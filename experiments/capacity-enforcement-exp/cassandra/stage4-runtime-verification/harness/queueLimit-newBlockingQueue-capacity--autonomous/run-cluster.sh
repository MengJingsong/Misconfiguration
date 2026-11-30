#!/bin/bash
# Order 137 stage 4, cluster tier driver: setup, then arms in order (B3e step 11: C1 and C2 repeated).
set -u
H=/mydata/jingsong-cass-s4/o137/harness
mkdir -p /mydata/jingsong-cass-s4/o137/run1/cluster
exec > >(tee -a /mydata/jingsong-cass-s4/o137/run1/cluster/run-cluster.log) 2>&1
echo "[$(date -u +%FT%TZ)] cluster driver start"
bash $H/setup-cluster.sh || { echo "setup failed"; exit 1; }
for spec in "Cbase stock yes 0" "C1 stock yes 90000" "C2 uncapped yes 60000" "C0 stock no 90000" "C1-r2 stock yes 90000" "C2-r2 uncapped yes 60000"; do
  echo "[$(date -u +%FT%TZ)] arm $spec"
  bash $H/run-arm.sh $spec || echo "arm $spec returned non-zero"
done
echo "[$(date -u +%FT%TZ)] cluster driver done"
