#!/usr/bin/env bash
# B12 A11 series: series.sh <list file> <deadline epoch>; list line: <run-id> <SERIAL|ONE> <K> <N_max> <M> <plateau> <hold_s> <max_load_s> <heap> <need GiB>
# One measured JVM at a time; no run starts after the deadline; after each run: verdict.py run (+ histo of near/end), and,
# if a dump exists, analyze.sh in the background (niced, one CPU; deletes the dump).
W=/mydata/jingsong-oom/a11-B12; LIST=$1; DL=$2; LOG=$W/series.log
while read -r rid cl k nmax m plat hold maxl heap need; do
  [ -z "$rid" ] && continue; case $rid in \#*) continue;; esac
  [ $(date +%s) -gt $DL ] && { echo "$(date +%FT%T) skip $rid (deadline)" >> $LOG; continue; }
  [ -f $W/stop-series ] && { echo "$(date +%FT%T) stop-series before $rid" >> $LOG; break; }
  for i in $(seq 1 60); do ps -eo cmd | grep -q '[C]assandraDaemon' || break; sleep 2; done
  echo "$(date +%FT%T) start $rid" >> $LOG
  NEED_G=$need bash $W/harness/run.sh $rid $cl $k $nmax $m $plat $hold $maxl $heap
  python3 -I $W/harness/verdict.py run $W/runs/$rid $cl $heap > $W/runs/$rid/verdict.json 2>&1
  for h in near end; do [ -s $W/runs/$rid/histo-$h.txt ] && python3 -I $W/harness/verdict.py histo $W/runs/$rid/histo-$h.txt $k > $W/runs/$rid/histo-$h.json 2>&1; done
  echo "$(date +%FT%T) end $rid: $(cat $W/runs/$rid/DONE) label=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['label'])" $W/runs/$rid/verdict.json 2>&1)" >> $LOG
  ls /dev/shm/a11-B12/$rid/*.hprof >/dev/null 2>&1 && ( setsid nohup bash $W/harness/analyze.sh $rid $k < /dev/null > /dev/null 2>&1 & )
done < $LIST
echo "$(date +%FT%T) series $LIST finished" >> $LOG
