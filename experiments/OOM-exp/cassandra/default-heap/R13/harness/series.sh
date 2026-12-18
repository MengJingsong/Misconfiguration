#!/usr/bin/env bash
# R13 A11 series (from stage 2's series.sh): run.sh for each "<rid> <heap> <arm> <N> <hold> <last-delay> <dump|nodump> <histo|->"
# line of the list file, in order. After a run that left an .hprof (2 GiB shakedown only): OOME thread always, class
# histogram if "histo", then the dump is deleted. No run starts at or after the deadline epoch (arg 2).
W=/mydata/jingsong-oom/a11-R13; H=$W/harness; LIST=$1; DL=$2; LOG=$W/runs/series-$(basename $LIST).log
mkdir -p $W/runs
while read -r rid heap arm n hold ld dm histo; do
  [ -z "$rid" ] && continue
  case "$rid" in \#*) continue;; esac
  if [ "$(date +%s)" -ge "$DL" ]; then echo "$(date +%FT%T) SKIP $rid (deadline)" >> $LOG; continue; fi
  echo "$(date +%FT%T) START $rid" >> $LOG
  bash $H/run.sh $rid $heap $arm $n $hold $ld $dm
  R=$W/runs/$rid
  for f in $R/*.hprof; do
    [ -e "$f" ] || continue
    ls -l $f > $R/dump.txt; sha256sum $f >> $R/dump.txt
    timeout 900 python3 -I $H/hprof_oome_thread.py $f 40 > $R/oome-thread.txt 2>&1
    vl=1; [ "$arm" = Cp ] && vl=246599
    if [ "$histo" = histo ]; then timeout 1800 python3 -I $H/hprof-histo.py $f --top 30 --value-len $vl > $R/histo.txt 2>&1; fi
    rm -f $f; echo "deleted after analysis $(date +%FT%T)" >> $R/dump.txt
  done
  python3 -I $H/verdict.py run $R $arm $heap $n > $R/verdict.json 2> $R/verdict.err
  for h in near end; do [ -f $R/histo-$h.txt ] && python3 -I $H/histsum.py $R/histo-$h.txt > $R/histsum-$h.json; done
  echo "$(date +%FT%T) END $rid $(cat $R/DONE 2>/dev/null)" >> $LOG
done < $LIST
echo "$(date +%FT%T) SERIES DONE" >> $LOG
