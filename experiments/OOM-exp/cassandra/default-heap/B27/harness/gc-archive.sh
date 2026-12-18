#!/usr/bin/env bash
# A11 B27, added after the freeze (2026-12-17 21:50 EST, recorded in RESULTS.md and filing.json owner_calls):
# the shipped GC logging (-Xlog ... filecount=10,filesize=10M, jvm-server.options) wraps after ~140 s at this load, so the
# gc.log* files left in a 600-s run folder cover only its last minutes (DT-1). This copier changes nothing on the JVM:
# every 3 s it copies each gc.log* of the running lifetime to <run>/gc-archive/<first-line timestamp>.log (the first line
# of a file survives its rotation renames, so one key per file; a later copy of the same file replaces the earlier one).
# The frozen b27class.py reads <run>/gc.log* only (no recursion), so the archive is never double counted.
# usage (on pc75): setsid -f bash harness/gc-archive.sh RUN-ID ... > logs/gc-archive.out 2>&1   (ends at "queue done")
B=/mydata/jingsong-oom/a11-B27
while ! grep -q "queue done" $B/logs/queue.log 2>/dev/null; do
  for id in "$@"; do
    d=$B/logs/$id; [ -d "$d" ] || continue
    mkdir -p "$d/gc-archive"
    for f in "$d"/gc.log*; do
      [ -s "$f" ] || continue
      k=$(head -c 40 "$f" | grep -o '^\[[0-9T:.+-]*\]' | tr -d '[]:')
      [ -n "$k" ] || continue
      [ "$(stat -c %s "$f")" = "$(stat -c %s "$d/gc-archive/$k.log" 2>/dev/null)" ] && continue   # unchanged since last copy
      cp -p "$f" "$d/gc-archive/$k.log.tmp" && mv -f "$d/gc-archive/$k.log.tmp" "$d/gc-archive/$k.log"
    done
  done
  sleep 3
done
echo "gc-archive done $(date +%FT%T%z)"
