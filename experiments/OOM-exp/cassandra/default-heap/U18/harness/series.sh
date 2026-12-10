#!/usr/bin/env bash
# A17 U18 (2026-12-10): the frozen series, in order D-C-1, D-T-1, D-T-2, D-T-3 (DESIGN section 5), each from a clean start,
# each followed by post.sh; then verdict.py per run and category. Stop early by creating $W/QUEUE-STOP.
W=/mydata/jingsong-oom/a17-U18; H=$W/harness; cd $W/runs
echo $$ > $W/series.pid
exec >> $W/runs/series.log 2>&1
for spec in "D-C-1 C768 17 1" "D-T-1 HEAP 17 0" "D-T-2 HEAP 17 0" "D-T-3 HEAP 17 0"; do
  set -- $spec
  [ -e $W/QUEUE-STOP ] && { echo "$(date +%s) QUEUE-STOP before $1"; break; }
  echo "$(date +%s) $(TZ=America/New_York date +%T) start $1 kind=$2 conns=$3 jfr=$4"
  bash $H/run-d.sh $1 $2 $3 $4; bash $H/post.sh $W/runs/$1
  echo "$(date +%s) $(TZ=America/New_York date +%T) end $1: $(python3 -I $H/verdict.py run $W/runs/$1)"
done
python3 -I $H/verdict.py category $W/runs > $W/runs/category.json
echo "$(date +%s) $(TZ=America/New_York date +%T) SERIES-DONE $(cat $W/runs/category.json)"
rm -f $W/series.pid
