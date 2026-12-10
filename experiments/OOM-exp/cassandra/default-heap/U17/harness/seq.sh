#!/usr/bin/env bash
# U17 A17 sequence (frozen order, DESIGN.md §4): seq.sh "<label> <payload>" ...   e.g. seq.sh "D-T-1 VEC" "D-C-1 HEX"
# Each run: run-arm.sh <label> A default <payload> 32 1000000 6500000 with CAP=2400. Skips labels already in out/;
# stops on $ROOT/seq.stop or if the node lock does not name U17; no new run after the cut-off (EPOCH in $ROOT/cutoff).
ROOT=/mydata/jingsong-oom/a17-U17; CUT=$(cat $ROOT/cutoff)
for spec in "$@"; do
  set -- $spec; L=$1 P=$2
  [ -f $ROOT/seq.stop ] && { echo "seq.stop"; break; }
  grep -q "jingsong-a17 U17" /mydata/s4/NODE-LOCK/owner || { echo "lock does not name U17; stop"; break; }
  [ "$(date +%s)" -ge "$CUT" ] && { echo "$(TZ=America/New_York date '+%T') cut-off reached; $L not started"; break; }
  [ -f $ROOT/out/$L/outcome ] && { echo "skip $L (done)"; continue; }
  echo "$(TZ=America/New_York date '+%F %T') start $L $P"
  CAP=2400 bash $ROOT/harness/run-arm.sh "$L" A default "$P" 32 1000000 6500000 > $ROOT/runs-$L.log 2>&1
  echo "$(TZ=America/New_York date '+%F %T') $L: $(cat $ROOT/out/$L/outcome 2>/dev/null)"
done
python3 -I $ROOT/harness/verdict.py category $ROOT/out/D-T-1/verdict.json $ROOT/out/D-T-2/verdict.json $ROOT/out/D-T-3/verdict.json $ROOT/out/D-C-1/verdict.json | tee $ROOT/category.json
echo "$(TZ=America/New_York date '+%F %T') seq done"
