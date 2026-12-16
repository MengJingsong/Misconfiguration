#!/bin/bash
# A18 copy of the H-B13 container script (case file §2.5; mkfiles.py path changed, optional name lengths added): b13-container.sh <N> <D_s> <mode: fail|idle> [lens]
# Writes only to stdout. First launch: make N files in the container's own log dir, mark .b13-made, sleep i*D_s
# (i = (container sequence - 2) mod 7). Every launch: fail -> exit 1; idle -> sleep 3600; exit 0.
N=$1; DS=$2; MODE=$3; LENS=${4:-}
d=${LOG_DIRS%%,*}
seq=$((10#${CONTAINER_ID##*_})); i=$(( (seq - 2) % 7 )); [ $i -lt 0 ] && i=0
echo "B13 START $(date +%s%3N) $CONTAINER_ID i=$i N=$N DS=$DS MODE=$MODE dir=$d"
if [ ! -e "$d/.b13-made" ]; then
  python3 -I /mydata/jingsong-oom/a18-proto/harness/mkfiles.py "$d" "$N" $LENS 2>&1 || { echo "B13 MAKE-FAILED rc=$?"; exit 3; }
  touch "$d/.b13-made"
  echo "B13 STAGGER $(date +%s%3N) sleep $((i * DS))"
  sleep $((i * DS))
fi
echo "B13 EXIT $(date +%s%3N) mode=$MODE"
if [ "$MODE" = idle ]; then sleep 3600; exit 0; fi
exit 1
