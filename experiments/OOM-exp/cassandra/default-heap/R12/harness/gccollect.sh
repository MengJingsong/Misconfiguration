#!/usr/bin/env bash
# A11 R12: gccollect.sh <pid> <logs dir> <archive dir> <dump dir> <dumpwatch file>
# Every 1 s while the JVM lives (and 20 s after): (1) copy each rotated gc.log.N once (key = inode + size + mtime), named
# <seq>-gc.log.N, so the shipped 10 x 10 MB rotation loses nothing; (2) record the first time a *.hprof file appears in
# the dump dir and when its size stops growing (OOM time +- 1 s). Reads only; never touches the JVM.
PID=$1; L=$2; A=$3; DD=$4; DW=$5
mkdir -p $A; seen=$A/.seen; touch $seen; seq=0; first=""; last=""; lsz=-1
tick(){
  for f in $L/gc.log.[0-9]*; do
    [ -e "$f" ] || continue
    key="$(stat -c '%i %s %Y' "$f") $(basename $f)"
    if ! grep -qxF "$key" $seen; then
      # copy only once the file is no longer the active one (rotated files are not written again)
      seq=$((seq+1)); cp "$f" "$A/$(printf %04d $seq)-$(basename $f)"; echo "$key" >> $seen
    fi
  done
  for h in $DD/*.hprof; do
    [ -e "$h" ] || continue
    now=$(date +%s.%3N); sz=$(stat -c %s "$h")
    if [ -z "$first" ]; then first=$now; echo "first_seen $now $(basename $h) size $sz" >> $DW; fi
    if [ "$sz" != "$lsz" ]; then lsz=$sz; last=$now; echo "size $now $sz" >> $DW; fi
  done
}
while kill -0 $PID 2>/dev/null; do tick; sleep 1; done
for i in $(seq 1 20); do tick; sleep 1; done
echo "end $(date +%s.%3N) last_growth $last size $lsz" >> $DW
