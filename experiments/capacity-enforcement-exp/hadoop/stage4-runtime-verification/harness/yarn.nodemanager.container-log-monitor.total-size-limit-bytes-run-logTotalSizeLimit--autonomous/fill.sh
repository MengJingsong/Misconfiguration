#!/bin/bash
# writes 1 MiB every 0.5 s into each container log dir, until 150 MiB per dir
IFS=',' read -ra D <<< "$LOG_DIRS"
for i in $(seq 1 150); do
  for d in "${D[@]}"; do head -c 1048576 /dev/zero >> "$d/fill.log"; done
  sleep 0.5
done
echo done
