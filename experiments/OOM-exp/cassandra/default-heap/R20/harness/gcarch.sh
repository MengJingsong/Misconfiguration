#!/usr/bin/env bash
# A17 R20 (new, 2026-12-10): keep every rotated GC log file of the running node. The shipped -Xlog rotation
# (filecount=10, filesize=10M) overwrites old files; T16-1 lost its pre-trigger Full GCs that way. Every 2 s, each
# rotated file gc.log.<n> whose first line has not been archived yet is copied to <run dir>/gc.log.arch-<md5 of line 1>.
# A rotated file is complete once renamed. Analysis scripts dedupe GC events by GC id, so copies do not double count.
# Usage: gcarch.sh <cassandra logs dir> <run dir> <stopfile>
L=$1; R=$2; STOP=$3
while [ ! -e $STOP ]; do
  for f in $L/gc.log.[0-9]*; do
    [ -s "$f" ] || continue
    k=$(head -1 "$f" | md5sum | cut -c1-12)
    [ -e $R/gc.log.arch-$k ] || cp "$f" $R/gc.log.arch-$k
  done
  sleep 2
done
