#!/bin/bash
# U33 (U12's excerpt.sh): copy small excerpts of one run into /mydata/jingsong-oom/U33/excerpts/<run>/ (copied to the case folder as logs/<run>/).
# Usage: excerpt.sh <run> ...
BASE=/mydata/jingsong-oom/U33
for RUN in "$@"; do
  R=$BASE/runs/$RUN; E=$BASE/excerpts/$RUN
  mkdir -p $E
  for f in run.log endpoint.txt getconf.txt cmdline.txt env.txt vmflags.txt conf-diff.txt rm1.exit rm2.exit \
           occupier-submit.log dump-analysis.txt deleted-dumps.txt jmap.out read-rest-apps.json reports-end.txt; do
    [ -e $R/$f ] && cp $R/$f $E/; done
  for f in $R/read-status-*.txt; do [ -e "$f" ] && cp "$f" $E/; done
  [ -e $R/driver.log ] && grep -v -E '^20[0-9][0-9]-' $R/driver.log | cut -c1-600 > $E/driver.log
  for h in $R/histo-*.txt; do [ -e "$h" ] || continue
    { head -n 15 $h; grep -E 'StringLocalResourceMapProto$|StringStringMapProto$|RMAppImpl$|^Total' $h; } > $E/$(basename $h); done
  for g in $R/gc-rm*.log; do [ -e "$g" ] || continue
    { echo "# full GCs: $(grep -c 'Full GC' $g); last 12 GC lines"; grep -E 'GC \(|Full GC' $g | tail -n 12 | cut -c1-400; } > $E/$(basename $g .log)-tail.txt; done
  [ -e $R/probe.log ] && { head -n 6 $R/probe.log; echo ...; grep -n ERR $R/probe.log | head -n 10; echo ...; tail -n 6 $R/probe.log; } > $E/probe-head-err-tail.txt
  [ -e $R/sampler.log ] && awk 'NR==1 || (NF>10 && NR%10==2)' $R/sampler.log > $E/sampler-every20s.txt
  [ -e $R/jstat.log ] && awk 'NR==1 || NR%10==2' $R/jstat.log > $E/jstat-every10s.txt
  for o in $R/nm-logs/*/*/stdout; do [ -e "$o" ] || continue
    { head -n 3 $o; echo ...; awk '$2=="hb" && $4>1000' $o | head -n 20; echo ...; tail -n 3 $o; } > $E/occupier-hb-excerpt.txt; done
  L=$(ls $R/logs/*resourcemanager-rm1.log 2>/dev/null | head -1)
  [ -n "$L" ] && { grep -n -E 'OutOfMemoryError|FATAL|Error in dispatcher|SHUTDOWN_MSG|Halting|Out of Memory in server|above the limit|InvalidResourceRequest|Recovering app|Bug in read selector|Exiting with status|but we are shutting down' $L | cut -c1-300 | head -n 60; echo "--- eviction lines (kept in memory met): $(grep -c 'kept in memory met' $L)"; grep 'kept in memory met' $L | head -n 3 | cut -c1-300; grep 'kept in memory met' $L | tail -n 2 | cut -c1-300; } > $E/rm1-markers.txt
  [ -n "$L" ] && grep -n -m1 -B3 -A40 'OutOfMemoryError' $L > $E/rm1-first-oom.txt
  L2=$(ls $R/logs/*resourcemanager-rm2.log 2>/dev/null | head -1)
  [ -n "$L2" ] && grep -n -E 'OutOfMemoryError|FATAL|SHUTDOWN_MSG|Halting|Recovering app|recovered|Transitioned to active' $L2 | cut -c1-300 | head -n 40 > $E/rm2-markers.txt
  python3 -I $BASE/harness/summarize.py $BASE/runs $RUN > $E/summary.json
done
