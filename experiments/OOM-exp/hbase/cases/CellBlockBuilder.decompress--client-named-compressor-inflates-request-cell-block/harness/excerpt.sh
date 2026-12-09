#!/bin/bash
# OOM-exp hbase:B3: collect small per-run excerpts into $B/excerpts/<run>/ (copied to the case folder's logs/).
B=/mydata/jingsong-oom-hbase/B3
cd $B
for R in runs/*/; do
  id=$(basename $R); E=$B/excerpts/$id; mkdir -p $E
  cp $R/RESULT $R/run.log $E/ 2>/dev/null
  python3 -I harness/summ.py $R > $E/readings.txt 2>&1
  for f in endpoint.txt hprof-summary.txt vm-flags.txt vm-cmdline.txt attacker.txt attacker-ctl.txt conf-resolved.txt site-props.txt cp-hbase-client.txt; do
    [ -e $R/out/$f ] && cp $R/out/$f $E/
  done
  [ -e $R/samples/threadview.txt ] && grep -v 'inflating=0 $' $R/samples/threadview.txt > $E/threadview-nonzero.txt
  VL=$(ls $R/logs/*regionserver*.log 2>/dev/null | head -1)
  [ -n "$VL" ] && grep -A12 -E 'is unable to read call parameter|OOM-exp B3' $VL | head -60 > $E/rs-log-warn-excerpt.txt
  ML=$(ls $R/logs/*master*.log 2>/dev/null | head -1)
  [ -n "$ML" ] && grep -A12 -E 'is unable to read call parameter|ephemeral node deleted|ServerCrashProcedure pid' $ML | head -40 > $E/master-log-excerpt.txt
  for v in $R/logs/vm-victim-pid*.log; do [ -e $v ] && grep -E '^java.lang.OutOfMemoryError|Dumping heap|Heap dump file|^#' $v | sed 's/&quot;/"/g' > $E/vm-output-oom.txt; done
  for o in $R/logs/*.out; do [ -s $o ] && { echo "== $(basename $o)"; cat $o; } ; done > $E/daemon-out-files.txt
  # GC log lines in the attack window (victim pid's file), capped
  vp=$(grep ' VICTIM ' $R/run.log | sed 's/.*pid=\([0-9]*\).*/\1/')
  g=$R/logs/gc-victim-pid$vp.log; [ -e $g ] || g=$R/logs/gc-victim.log
  [ -e $g ] && grep -v 'Total time for which\|concurrent-' $g | tail -40 > $E/gc-tail.txt
  grep -E 'READY|START|STOP' $R/out/probe.txt > $E/probe-marks.txt 2>/dev/null
done
du -sh $B/excerpts
