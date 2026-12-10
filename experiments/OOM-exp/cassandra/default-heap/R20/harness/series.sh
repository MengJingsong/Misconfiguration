#!/usr/bin/env bash
# A17 R20 series (from stage 2's R20 series.sh, 2026-11-21; changes 2026-12-10: W, an epoch deadline instead of the
# 06:45 ET guard, histogram cap 45 min (a 31 GiB dump), no skip rules (the A17 list has none), category at the end).
# Runs run.sh for each "<rid> <build> <heap> <payload> <N> <k1> <trig-spec> <hold> <histo|-> [len|-] [tmax] [k2]
# [trig2-spec|-] [diag|-]" line of the list file, in order; after each run that left an .hprof: the OOME thread always
# (cap 20 min), the class histogram if 'histo' (cap 45 min), then the .hprof is deleted. 'diag' sets R20_DIAG=1 (full
# thread dumps every 10 s, as stage 2's budget runs). A file runs/HALT skips the rest; runs/SKIP-<rid> skips one run.
# Usage: series.sh <list> <deadline epoch s: no run starts at/after it>
W=/mydata/jingsong-oom/a17-R20; H=$W/harness; LIST=$1; DEADLINE=$2; LOG=$W/runs/series-$(basename $LIST).log
echo "$(date +%FT%T) SERIES START $LIST deadline $(date -d @$DEADLINE +%FT%T)" >> $LOG
while read -r rid build heap arm n k tspec hold histo len tmax k2 t2spec diag; do
  [ -z "$rid" ] && continue
  case $rid in \#*) continue;; esac
  [ -e $W/runs/SKIP-$rid ] && { echo "$(date +%FT%T) SKIP $rid (SKIP file)" >> $LOG; continue; }
  [ -e $W/runs/HALT ] && { echo "$(date +%FT%T) SKIP $rid (HALT file)" >> $LOG; continue; }
  [ "$(date +%s)" -ge "$DEADLINE" ] && { echo "$(date +%FT%T) SKIP $rid (deadline)" >> $LOG; continue; }
  echo "$(date +%FT%T) START $rid" >> $LOG
  DG=""; [ "$diag" = diag ] && DG=1
  R20_DIAG=$DG bash $H/run.sh $rid $build $heap $arm $n $k $tspec $hold ${len:--} ${tmax:-300} ${k2:-0} ${t2spec:--}
  R=$W/runs/$rid
  for f in $R/*.hprof; do
    [ -e "$f" ] || continue
    ls -l $f > $R/dump.txt; sha256sum $f | cut -c1-16 >> $R/dump.txt
    timeout 1200 nice -n 10 python3 -I $H/hprof_oome_thread.py $f 40 > $R/oome-thread.txt 2>&1; echo "oome-thread rc=$?" >> $R/dump.txt
    if [ "$histo" = histo ]; then timeout 2700 nice -n 10 python3 -I $H/hprof-histo.py $f --len-range 47 54 --top 30 > $R/histo.txt 2>&1; echo "histo rc=$?" >> $R/dump.txt; fi
    rm -f $f; echo "deleted after analysis $(date +%FT%T)" >> $R/dump.txt
  done
  python3 -I $H/verdict.py run $R > $R/verdict.json 2> $R/verdict.err
  echo "$(date +%FT%T) END $rid $(grep -m1 '^endpoint' $R/summary.txt) | $(python3 -I -c "import json,sys;d=json.load(open(sys.argv[1]));print(d.get('endpoint'),d.get('t_oom_minus_trig1'),d.get('wave'))" $R/verdict.json 2>&1)" >> $LOG
done < $LIST
python3 -I $H/verdict.py category $W/runs > $W/runs/category.json 2>> $LOG
echo "$(date +%FT%T) SERIES DONE" >> $LOG
