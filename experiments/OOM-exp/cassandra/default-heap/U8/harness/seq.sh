#!/usr/bin/env bash
# U8 A11 sequence (frozen order, DESIGN.md §4): seq.sh "<label> <mode>" ...   e.g. seq.sh "D-T-1 json" "D-C-1 plain"
# Each run: run-arm.sh <label> A default <mode> 47 1000000 16000000 with CAP=1800. Skips labels already in out/;
# stops on $ROOT/seq.stop or if the node lock does not name U8; no new run after the cut-off (EPOCH in $ROOT/cutoff).
ROOT=/mydata/jingsong-oom/a11-U8; CUT=$(cat $ROOT/cutoff)
for spec in "$@"; do
  set -- $spec; L=$1 M=$2
  [ -f $ROOT/seq.stop ] && { echo "seq.stop"; break; }
  grep -q "^jingsong-a11 U8 " /mydata/s4/NODE-LOCK/owner || { echo "lock does not name U8; stop"; break; }
  [ "$(date +%s)" -ge "$CUT" ] && { echo "$(TZ=America/New_York date '+%T') cut-off reached; $L not started"; break; }
  [ -f $ROOT/out/$L/outcome ] && { echo "skip $L (done)"; continue; }
  echo "$(TZ=America/New_York date '+%F %T') start $L $M"
  CAP=1800 bash $ROOT/harness/run-arm.sh "$L" A default "$M" 47 1000000 16000000 > $ROOT/runs-$L.log 2>&1
  echo "$(TZ=America/New_York date '+%F %T') $L: $(cat $ROOT/out/$L/outcome 2>/dev/null)"
done
python3 -I $ROOT/harness/verdict.py category $ROOT/out/D-T-1/verdict.json $ROOT/out/D-T-2/verdict.json $ROOT/out/D-T-3/verdict.json $ROOT/out/D-C-1/verdict.json | tee $ROOT/category.json
echo "$(TZ=America/New_York date '+%F %T') seq done"
