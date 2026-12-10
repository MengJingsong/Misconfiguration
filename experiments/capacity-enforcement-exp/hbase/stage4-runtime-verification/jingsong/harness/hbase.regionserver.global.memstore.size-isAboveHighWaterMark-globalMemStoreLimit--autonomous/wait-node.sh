#!/usr/bin/env bash
# wait-node.sh <pattern> <file on pc99> <max seconds>
end=$(( $(date +%s) + $3 ))
while [ $(date +%s) -lt $end ]; do
  ssh pc99 "grep -q '$1' '$2'" && exit 0
  sleep 15
done
exit 1
