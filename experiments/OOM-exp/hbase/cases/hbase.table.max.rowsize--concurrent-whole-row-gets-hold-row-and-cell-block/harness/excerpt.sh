#!/bin/bash
# C7: small per-run excerpts for the repo (run on the node; prints a tar stream of logs/<run>/... to stdout):
# run.log, endpoint.txt (≤ 40 KB), the summary line, VM-flag lines, top-30 histogram lines, dump analysis (no .stacks),
# client jstack excerpt, and the load record. Usage: excerpt.sh > x.tar
B=/mydata/jingsong-oom-hbase/C7; O=$(mktemp -d)
for d in $B/runs/*/; do
  r=$(basename $d); [ -f $d/run.log ] || continue; mkdir -p $O/$r
  cp $d/run.log $O/$r/
  [ -f $d/endpoint.txt ] && head -c 40000 $d/endpoint.txt > $O/$r/endpoint.txt
  [ -f $d/endpoint.txt ] && python3 $B/harness/summarize.py $d > $O/$r/summary.json 2>/dev/null
  for f in rs-vmflags.txt master-vmflags.txt zk-vmflags.txt rs-cmdline.txt free-before.txt free-after.txt dmesg-oom.txt wait.log; do [ -f $d/$f ] && cp $d/$f $O/$r/; done
  for f in histo-idle.txt histo-post.txt histo-10s.txt; do [ -f $d/$f ] && head -35 $d/$f > $O/$r/$f; done
  [ -f $d/dump-analysis.txt ] && cp $d/dump-analysis.txt $O/$r/
  [ -f $d/dump-analysis.txt.histo ] && head -40 $d/dump-analysis.txt.histo > $O/$r/dump-analysis-histo-top40.txt
  [ -f $d/client-jstack.txt ] && grep -B2 -A30 'RPCClient-NioEventLoopGroup' $d/client-jstack.txt | head -80 > $O/$r/client-jstack-excerpt.txt
  [ -f $d/load.log ] && grep -E '^[0-9]{13} |puts done|REGION |read back|LOAD DONE' $d/load.log > $O/$r/load-excerpt.log
  for f in du-data.txt du-removed.txt du-golden.txt c7-storefiles.txt; do [ -f $d/$f ] && cp $d/$f $O/$r/; done
done
cp $B/batch.log $O/batch.log; [ -f $B/deleted-dumps.txt ] && cp $B/deleted-dumps.txt $O/
( cd $O && cat */summary.json > summary-all.jsonl 2>/dev/null; tar cf - . )
rm -rf $O
