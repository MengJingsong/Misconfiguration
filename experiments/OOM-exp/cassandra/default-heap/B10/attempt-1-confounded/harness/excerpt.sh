#!/bin/bash
# excerpt.sh <run-id>: small excerpts of a pc89 run folder for ~/a11-runs/B10/run/<run-id>/ (post-run copy, not analysis)
set -u
L=/mydata/jingsong-oom/a11-B10/logs/$1; O=/mydata/jingsong-oom/a11-B10/excerpt-$1; rm -rf $O; mkdir -p $O/client
cd $L || exit 1
cp -p run.json summary.txt verdict.txt meta.json analyze.out histos.jsonl readback.json vmflags.txt yaml-check.txt memmax.txt \
   meters-idle.txt meters-end.txt leftovers-pc89.txt harness-md5.txt dump-seen.txt gone.txt watch.out hprof.json DONE $O/ 2>/dev/null
gzip -c cg-poll.csv > $O/cg-poll.csv.gz; gzip -c jmx-poll.csv > $O/jmx-poll.csv.gz
cp -p client/clients.json client/flood-0.cmd $O/client/ 2>/dev/null; gzip -c client/client-rss.csv > $O/client/client-rss.csv.gz
for f in client/flood-*.out; do grep -E "^(TOTAL|end|start|ovl_other_text|err_text)" $f > $O/client/$(basename $f).summary; done
grep -E "GCInspector|WARN|ERROR|OutOfMemory|StatusLogger" system.log | gzip > $O/system.log.warn-gc.gz
head -c 200000 system.log > $O/system.log.head; tail -c 300000 system.log > $O/system.log.tail
tail -c 300000 stdout.txt > $O/stdout.txt.tail; grep -n "OutOfMemory\|Heap dump\|Dumping heap" stdout.txt > $O/stdout.oom-lines.txt
ls -la > $O/ls-la.txt; du -sh . > $O/du.txt
for g in gc.log*; do grep -E "Pause (Young|Full|Remark|Cleanup)|Using |Heap Region|Version" $g | grep -v "^\s*$" ; done | gzip > $O/gc.pauses.gz
du -sh $O
