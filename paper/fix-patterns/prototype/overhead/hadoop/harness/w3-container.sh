#!/bin/bash
# A18 overhead workload cfail (the H-B13 path at legitimate size): one DistributedShell container.
# w3-container.sh <F>: makes F empty files in the container's own log dir, named as the H-B13 case
# ("stderr.STDERR.<7-digit j>." padded with x to 255 characters; both stderr glob alternatives match), then
# exits 1 if the container sequence number is even (50 % of the app's containers), 0 if odd. Writes only to stdout.
F=${1:-100}
d=${LOG_DIRS%%,*}
seq=$((10#${CONTAINER_ID##*_}))
for ((j = 0; j < F; j++)); do
  printf -v name 'stderr.STDERR.%07d.' $j
  printf -v pad '%*s' $((255 - ${#name})) ''
  : > "$d/$name${pad// /x}"
done
if [ $((seq % 2)) -eq 0 ]; then echo "W3 $CONTAINER_ID files=$F exit=1"; exit 1; fi
echo "W3 $CONTAINER_ID files=$F exit=0"; exit 0
