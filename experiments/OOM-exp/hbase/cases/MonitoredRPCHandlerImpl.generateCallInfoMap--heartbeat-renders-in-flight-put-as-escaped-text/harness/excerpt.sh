#!/bin/bash
# hbase:B11: small excerpts of one run folder for the repo (`logs/<RUN>/`), written to $B/excerpts/<RUN>/ on the node.
# Usage: excerpt.sh <RUN> [...]
B=/mydata/jingsong-oom-hbase/B11
for RUN in "$@"; do
  R=$B/runs/$RUN; E=$B/excerpts/$RUN; rm -rf $E; mkdir -p $E
  cp $R/run.log $R/endpoint.txt $R/summary.json $E/ 2>/dev/null
  for f in $R/client-*.log; do b=$(basename $f); if [ $(wc -l < $f) -gt 120 ]; then { head -60 $f; echo "... ($(wc -l < $f) lines)"; tail -60 $f; } | grep -v -E 'INFO|WARN  \[|^\s+at ' > $E/$b; else grep -v -E ' INFO |^\s+at ' $f > $E/$b; fi; done
  grep -h -E 'OutOfMemoryError|Executing|Dumping heap|Heap dump' $R/logs/rs-vm-pid*.log 2>/dev/null | grep -v LogFile > $E/rs-vm-oom-lines.txt
  for g in $R/logs/gc-rs-pid*.log; do [ -e $g ] && { grep -c 'Full GC' $g; grep -c 'concurrent mode failure' $g; tail -40 $g; } > $E/gc-rs-tail.txt; done
  awk 'NR==1 || NR%10==0' $R/jstat.log > $E/jstat-1s.log 2>/dev/null
  awk 'NR==1 || NR%5==0' $R/jstat-master.log > $E/jstat-master-5s.log 2>/dev/null
  cp $R/k-poll.tsv $E/ 2>/dev/null
  awk '$2=="ERR" || NR%10==1' $R/probe.log > $E/probe-sampled.log 2>/dev/null
  cp $R/rs-vmflags.txt $R/wal-provider.txt $R/conf-diff.txt $R/server-jar.sha $R/rs-swapmax.txt $E/ 2>/dev/null
  [ -f $R/hprof-analysis.txt ] && { grep -E '^(hprof|ARRAY)' $R/hprof-analysis.txt | sort -t= -k2 -rn | head -30; sed -n '/=== threads/,$p' $R/hprof-analysis.txt; } > $E/hprof-analysis-excerpt.txt
  cp $R/hprof-deleted.txt $E/ 2>/dev/null
  [ -f $R/census.txt ] && { grep -E 'D4-render|D3-WAL|D2-toPut' $R/census.txt | awk '$4 >= 10000000'; grep -A8 'totals by copy' $R/census.txt; } | cut -c1-420 > $E/census-excerpt.txt
  [ -f $R/histo-end.txt ] && head -25 $R/histo-end.txt > $E/histo-end-top.txt
  grep -h -E 'Blocking updates|is too busy|RegionTooBusy|CallQueueTooBig' $R/logs/hbase-*-regionserver-*.log 2>/dev/null | head -10 | cut -c1-300 > $E/rs-pressure-lines.txt
done
