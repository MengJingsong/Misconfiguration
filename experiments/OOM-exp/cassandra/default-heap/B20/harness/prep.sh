#!/usr/bin/env bash
# A11 B20 data preparation (DESIGN §5), pc89. Loader heap 56G / direct 4096M, LOADER=1 yaml lines, durable_writes off
# during the loads; not a reading. Adapted from stage 2's prep.sh (same steps: disableautocompaction, compaction
# throughput 0, explicit flushes, drain; sstablemetadata + kcalc offline K gate).
#   prep.sh wide  <set prefix> <n rows> <fragments>   -> pristine-<prefix>C (wide partition only, W fragments hard-linked)
#   prep.sh small <set prefix> <S>                    -> pristine-<prefix>T (+ S small partitions, one flush)
#   prep.sh k     <set prefix> <n rows>               -> offline K for both sets; GATE line (K_T >= n)
# env: WPK (wide key), R (row value bytes)
set -uo pipefail
ROOT=/mydata/jingsong-oom/a11-B20; H=$ROOT/harness; BUILD=$ROOT/tree
export CASSANDRA_HOME=$BUILD
NT="$BUILD/bin/nodetool -h 127.0.0.1"
X=$2
P=$ROOT/runs/prep-$X; mkdir -p "$P"
log(){ echo "[$(TZ=America/New_York date '+%F %T %Z')] $*" | tee -a "$P/prep.log"; }
W(){ ls "$ROOT"/work/data/ks/t-*/*-Data.db 2>/dev/null; }
export LOADER=1 DUMPDIR=$ROOT/runs/prep-$X-dumps

case $1 in
wide)
  N=$3 F=$4
  log "wide: WPK=$WPK R=$R n=$N fragments=$F"
  rm -rf "$ROOT/work"; mkdir -p "$ROOT/work"/{data,commitlog,hints,saved_caches,cdc_raw}
  bash "$H/victim-ctl.sh" start PREP-W-$X 56G 4096M >> "$P/prep.log" 2>&1 || exit 1
  bash "$H/victim-ctl.sh" ready PREP-W-$X >> "$P/prep.log" 2>&1 || exit 1
  python3 "$H/writer.py" schema >> "$P/load.log" 2>&1
  $NT disableautocompaction ks t; $NT setcompactionthroughput 0
  python3 "$H/writer.py" durable false >> "$P/load.log" 2>&1
  log "schema done; autocompaction off; throughput 0; $(tail -1 "$P/load.log")"
  for f in $(seq 0 $((F-1))); do
    a=$((f*N/F)); b=$(((f+1)*N/F)); q=$(((b-a+3)/4))
    for j in 0 1 2 3; do
      lo=$((a+j*q)); hi=$((a+(j+1)*q)); [ $hi -gt $b ] && hi=$b
      python3 "$H/writer.py" wide $lo $hi 4 > "$P/wide-$f-$j.log" 2>&1 &
    done
    wait
    for j in 0 1 2 3; do log "fragment $f part $j: $(tail -1 "$P/wide-$f-$j.log" | cut -c1-300)"; done
    timeout 7200 $NT flush ks t; log "flushed fragment $f: $(W | xargs -r ls -l | awk '{print $5, $9}' | tr '\n' ' ')"
  done
  python3 "$H/writer.py" durable true >> "$P/load.log" 2>&1; log "$(tail -1 "$P/load.log")"
  bash "$H/victim-ctl.sh" stop PREP-W-$X >> "$P/prep.log" 2>&1
  for d in $(W); do "$BUILD/tools/bin/sstablemetadata" "$d" > "$P/meta-W-$(basename "$d" .db).txt" 2>&1; done
  log "W totalRows: $(grep -h totalRows "$P"/meta-W-*.txt | tr '\n' ' ')"
  rm -rf "$ROOT/pristine-${X}C"; bash "$H/clone.sh" "$ROOT/work" "$ROOT/pristine-${X}C" >> "$P/prep.log" 2>&1
  log "pristine-${X}C: $(du -sh "$ROOT/pristine-${X}C" | cut -f1); W $(W | tr '\n' ' ')"
  ;;
small)
  S=$3
  if [ ! -d "$ROOT/work/data" ]; then bash "$H/clone.sh" "$ROOT/pristine-${X}C" "$ROOT/work" >> "$P/prep.log" 2>&1; log "work/ re-cloned from pristine-${X}C"; fi
  bash "$H/victim-ctl.sh" start PREP-S-$X 56G 4096M >> "$P/prep.log" 2>&1 || exit 1
  bash "$H/victim-ctl.sh" ready PREP-S-$X >> "$P/prep.log" 2>&1 || exit 1
  $NT disableautocompaction ks t; $NT setcompactionthroughput 0
  python3 "$H/writer.py" durable false >> "$P/load.log" 2>&1
  log "small load start S=$S; $(tail -1 "$P/load.log")"
  q=$(((S+7)/8))
  for i in $(seq 0 7); do
    lo=$((1+i*q)); hi=$((1+(i+1)*q)); [ $hi -gt $((S+1)) ] && hi=$((S+1))
    PROGRESS=1 python3 "$H/writer.py" small $lo $hi 64 > "$P/small-$i.log" 2>&1 &
  done
  wait
  for i in $(seq 0 7); do log "small part $i: $(tail -1 "$P/small-$i.log" | cut -c1-300)"; done
  timeout 3600 $NT flush ks t
  log "flushed: $(W | xargs -r ls -l | awk '{print $5, $9}' | tr '\n' ' ')"
  timeout 300 $NT tablestats ks.t > "$P/tablestats-T.txt" 2>&1
  python3 "$H/writer.py" durable true >> "$P/load.log" 2>&1; log "$(tail -1 "$P/load.log")"
  bash "$H/victim-ctl.sh" stop PREP-S-$X >> "$P/prep.log" 2>&1
  rm -rf "$ROOT/pristine-${X}T"; mv "$ROOT/work" "$ROOT/pristine-${X}T"
  log "pristine-${X}T: $(du -sh "$ROOT/pristine-${X}T" | cut -f1)"
  python3 "$H/rank.py" rank "$WPK" "$S" > "$P/rank.txt" 2>&1; log "rank: $(cat "$P/rank.txt")"
  ;;
k)
  N=$3
  for set in C T; do
    for d in "$ROOT"/pristine-${X}$set/data/ks/t-*/*-Data.db; do
      "$BUILD/tools/bin/sstablemetadata" "$d" > "$P/meta-$set-$(basename "$d" .db).txt" 2>&1
    done
    python3 "$H/kcalc.py" "$P"/meta-$set-*.txt > "$P/kcalc-$set.txt" 2>&1
    log "K_$set: $(grep RESULT "$P/kcalc-$set.txt")"
  done
  log "$(python3 "$H/kgate.py" "$P/kcalc-T.txt" "$N"); K_C: $(grep -oP 'RESULT.* K=\K\d+' "$P/kcalc-C.txt")"
  ;;
esac
