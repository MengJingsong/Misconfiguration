#!/bin/bash
# B10-r2 excerpt.sh <run-id>: small excerpts of a pc89 run folder for ~/a11-runs/B10-r2/run/<run-id>/ (post-run copy, not
# analysis). A1's excerpt.sh with the B10-r2 files added (host samplers, GC archive pause lines, deduplicated).
set -u
B=/mydata/jingsong-oom/a11-B10-r2; L=$B/logs/$1; O=$B/excerpt-$1; rm -rf $O; mkdir -p $O/client
cd $L || exit 1
cp -p run.json summary.txt verdict.txt meta.json analyze.out histos.jsonl readback.json vmflags.txt yaml-check.txt memmax.txt \
   meters-idle.txt meters-end.txt leftovers-pc89.txt harness-md5.txt dump-seen.txt gone.txt watch.out gcarch.out hprof.json \
   hprof-histo.txt calib-c.txt jvmpy-direct.txt DONE $O/ 2>/dev/null
gzip -c cg-poll.csv > $O/cg-poll.csv.gz; gzip -c jmx-poll.csv > $O/jmx-poll.csv.gz; gzip -c host.csv > $O/host.csv.gz
cp -p client/clients.json client/flood-0.cmd $O/client/ 2>/dev/null
gzip -c client/client-rss.csv > $O/client/client-rss.csv.gz; gzip -c client/host-client.csv > $O/client/host-client.csv.gz
for f in client/flood-*.out; do grep -E "^(TOTAL|end|start|ovl_other_text|err_text)" $f > $O/client/$(basename $f).summary; done
grep -E "GCInspector|WARN|ERROR|OutOfMemory|StatusLogger" system.log | gzip > $O/system.log.warn-gc.gz
head -c 60000 system.log > $O/system.log.head; tail -c 80000 system.log > $O/system.log.tail
tail -c 80000 stdout.txt > $O/stdout.txt.tail; grep -n "OutOfMemory\|Heap dump\|Dumping heap" stdout.txt > $O/stdout.oom-lines.txt
ls -la . gc-archive > $O/ls-la.txt 2>&1; du -sh . > $O/du.txt
cat gc-archive/* gc.log* 2>/dev/null | grep -E "Pause (Young|Full|Remark|Cleanup)|Using |Heap Region|Version" | sort -u | gzip > $O/gc.pauses.gz
du -sh $O
