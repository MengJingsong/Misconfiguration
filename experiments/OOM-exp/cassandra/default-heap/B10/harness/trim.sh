#!/bin/bash
# B10-r2 end-of-work trim (brief: delete data dirs, commitlogs, sstables, the distribution copy, dumps; keep logs, conf,
# harness, readings; < 100 MB). usage: trim.sh victim|client   (run on pc89 / pc85; prints du before/after)
set -u
B=/mydata/jingsong-oom/a11-B10-r2; cd $B || exit 1
echo "before: $(du -sh $B | cut -f1)"
if [ "$1" = victim ]; then
  rm -rf cassandra node data.pristine-200000 classes dumps kat-scratch excerpt-* kat-hprof/*.hprof kat-hprof/*.class
  for L in logs/*/; do
    rm -f $L/debug.log*
    # GC log: one deduplicated file of the G1 pause/region/version lines (the analysis input), then the raw copies go
    if ls $L/gc.log* >/dev/null 2>&1; then
      cat $L/gc-archive/* $L/gc.log* 2>/dev/null | grep -E "Pause (Young|Full|Remark|Cleanup)|Using |Heap Region|Version" \
        | sort -u | gzip > $L/gc.pauses.dedup.gz
      gzip -c $L/gc.log > $L/gc.log.current.gz 2>/dev/null
      ls -la $L/gc-archive > $L/gc-archive.ls.txt 2>/dev/null
      rm -rf $L/gc-archive $L/gc.log $L/gc.log.[0-9]*
    fi
    tar czf $L/histos.tgz -C $L $(cd $L && ls histo-*.txt 2>/dev/null) 2>/dev/null && rm -f $L/histo-*.txt
    for f in system.log stdout.txt jmx-poll.csv cg-poll.csv host.csv node-session.log; do [ -f $L/$f ] && gzip -f $L/$f; done
    for f in $L/client/flood-*.out $L/client/client-rss.csv $L/client/host-client.csv; do [ -f $f ] && gzip -f $f; done
  done
else
  rm -rf cassandra classes
  for f in logs/*/client/flood-*.out logs/*/client/*.csv; do [ -f $f ] && gzip -f $f; done
fi
echo "after: $(du -sh $B | cut -f1)"
