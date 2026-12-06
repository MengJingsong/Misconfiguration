#!/bin/bash
# writes 8 MiB every 0.5 s into each container log dir, until 1200 MiB per dir
# (A6: DEF arm variant of B3c fill.sh, 8 MiB per dir per step)
IFS=',' read -ra D <<< "$LOG_DIRS"
for i in $(seq 1 150); do
  for d in "${D[@]}"; do head -c 8388608 /dev/zero >> "$d/fill.log"; done
  sleep 0.5
done
echo done
