#!/bin/bash
# B3c workload (A5): append 1 MiB per step into the container work dir, at most 20 MiB/s, up to 2200 MiB.
for i in $(seq 1 2200); do
  dd if=/dev/zero of=fill bs=1M count=1 oflag=append conv=notrunc status=none || { echo "dd failed at step $i $(date +%s.%N)" >&2; exit 3; }
  [ $((i % 100)) -eq 0 ] && echo "wrote $i MiB $(date +%s.%N)"
  sleep 0.05
done
echo "loop finished $(date +%s.%N)"
sleep 120
