#!/bin/bash
# B9 small per-run excerpts for the case folder's logs/ (as U6). Usage: excerpt.sh <run>...
# Writes /mydata/jingsong-oom/B9/excerpts/<run>/ (no dumps, no full GC/NN logs).
BASE=/mydata/jingsong-oom/B9
for RUN in "$@"; do
  R=$BASE/runs/$RUN; X=$BASE/excerpts/$RUN; mkdir -p $X
  for f in run.log endpoint.txt gcstw.txt summary.txt getconf.txt env.txt vmflags.txt cmdline.txt conf-diff.txt hdfs-jar.sha maps.txt newconn.txt post-cat.txt r0c-scan.txt safemode.log; do
    [ -e $R/$f ] && head -c 20000 $R/$f > $X/$f; done
  [ -e $R/dump-analysis.txt ] && grep -v -E '^\s*$|Object Query Language|All Classes|OQL Help' $R/dump-analysis.txt | head -c 16000 > $X/dump-analysis.txt
  for h in $R/histo-*.txt; do case $h in *histo-c-[0-9]*) continue;; esac; [ -e $h ] && head -32 $h > $X/$(basename $h); done
  for a in $R/attack-*.jsonl; do [ -e $a ] && { head -40 $a; echo "..."; grep -v '"ev":"call"' $a | tail -40; grep '"exc"' $a | head -20; tail -20 $a; } | cut -c1-400 > $X/$(basename $a); done
  awk 'NR%10==1' $R/sampler.log > $X/sampler-every10s.txt
  awk '$3!="OK" || NR%10==1' $R/probe.log | head -400 | cut -c1-300 > $X/probe-every10th-and-failures.txt
  [ -e $R/jstat.log ] && awk 'NR==1 || NR%10==2' $R/jstat.log | head -300 > $X/jstat-every10s.txt
  grep -E 'Full GC' $R/gc.log | tail -8 | cut -c1-400 > $X/gc-fullgc-tail.txt
  NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log 2>/dev/null); NNOUT=${NNLOG%.log}.out
  [ -n "$NNLOG" ] && grep -n -E 'OutOfMemoryError|Bug in read selector|Exiting with status|Out of Memory in server select|DIAG-I1|Error serializing|Large response size|read lock held|Exception in thread' $NNLOG | cut -c1-300 | head -150 > $X/namenode-markers.txt
  [ -e "$NNOUT" ] && grep -E 'Exception in thread|OutOfMemoryError|Dumping heap|Heap dump file' $NNOUT | cut -c1-260 | head -60 > $X/namenode-out-errors.txt
  for t in threads-endpoint.txt threads-attackend.txt threads-end.txt; do
    [ -e $R/$t ] && { echo "IPC handlers: $(grep -c '^"IPC Server handler' $R/$t)";
      echo "handlers in createLocatedBlocks/createLocatedBlock: $(grep -A12 '^"IPC Server handler' $R/$t | grep -c 'BlockManager.createLocatedBlocks(')";
      echo "handlers in PBHelperClient.convert*: $(grep -A14 '^"IPC Server handler' $R/$t | grep -E 'at .*PBHelperClient.convertLocatedBlocks' | grep -c .)";
      echo "handlers in setupResponse: $(grep -A14 '^"IPC Server handler' $R/$t | grep -c 'Server.setupResponseForProtobuf')";
      grep -A6 '^"IPC Server handler' $R/$t | grep -E '^"IPC|^\s+at ' | grep -v -E 'Unsafe.park|LockSupport|AbstractQueued|LinkedBlockingQueue|CallQueueManager' | cut -c1-160 | head -60; } > $X/$t; done
done
