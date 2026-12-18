#!/usr/bin/env bash
# Copy-only helper (added after the freeze; computes nothing): per-run excerpts for the filing (run/<run>/ <= a few MB).
# usage (on pc75): bash excerpt.sh <run-id>   -> /mydata/jingsong-oom/a11-U3/excerpts/<run-id>/
set -u
R=/mydata/jingsong-oom/a11-U3; L=$R/runs/$1/logs; O=$R/excerpts/$1
mkdir -p $O
for f in summary-raw.txt analysis.txt verdict.json vm-flags.txt vm-cmdline.txt yaml-diff.txt run.meta oomseen.txt snapshot-ready.json \
         proc-cap.json histo-end.txt error-warn.txt harness-sha256.txt readers.out hprof-histo.txt hprof-histo.time; do
  [ -e $L/$f ] && cp $L/$f $O/; done
gzip -c $L/gc-pauses.log > $O/gc-pauses.log.gz
grep -n -E 'OutOfMemoryError|Dumping heap|Heap dump file created|kill -9|Executing' $L/node.out | cut -c1-400 > $O/oom-lines.txt
grep -E 'StatusLogger.java.*(ReadStage|Native-Transport-Requests |Pool Name)' $L/system.log | cut -c1-200 > $O/statuslogger.txt
grep -E 'JVM Arguments' $L/system.log | head -1 | cut -c1-3000 > $O/jvm-arguments.txt
tail -c 200000 $L/tpstats.txt > $O/tpstats-tail.txt
cat $L/clients/r.* | gzip -c > $O/clients.txt.gz
tail -n 5 $L/memory.txt > $O/memory-tail.txt; gzip -c $L/memory.txt > $O/memory.txt.gz
du -sh $O
