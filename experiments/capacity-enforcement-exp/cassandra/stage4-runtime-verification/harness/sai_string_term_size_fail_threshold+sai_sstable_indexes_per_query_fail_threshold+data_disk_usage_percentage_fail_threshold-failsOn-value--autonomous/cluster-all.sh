#!/bin/bash
# o207 cluster tier driver: the runs in order; stops at the first step that fails (README "Run 1").
H=/mydata/jingsong-cass-s4/o207-r2/harness
for s in "p1 8KiB" "p1 64KiB" "p1 1MiB" "p2build" "p2 -1" "p2 100" "p2 50" "p3 50" "p3 70" "p3 -1"; do
  echo "=== cluster-all: $s start $(date)"
  bash $H/cluster.sh $s || { echo "=== cluster-all: $s FAILED rc=$? $(date)"; exit 1; }
done
echo "=== cluster-all done $(date)"
