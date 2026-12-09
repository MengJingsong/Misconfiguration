#!/bin/bash
# Pull small per-run excerpts from pc82 into the case folder's logs/<run>/ (run on the session node).
# Usage: excerpt.sh <run> [<run> ...]
C=$(cd "$(dirname "$0")/.." && pwd)
B=/mydata/jingsong-oom-hbase/C10/runs
for r in "$@"; do
  mkdir -p $C/logs/$r
  ssh pc82 "cd $B/$r && cat run.log" > $C/logs/$r/run.log
  ssh pc82 "cd $B/$r/out && cat summary.txt" > $C/logs/$r/summary.txt
  ssh pc82 "cd $B/$r/out && cat endpoint.txt" | cut -c1-400 > $C/logs/$r/endpoint.txt
  ssh pc82 "cd $B/$r/out && cat prediction.txt rs-limits.txt rs-cgroup.txt rs-vmflags.txt rs-cmdline.txt conf-diff.txt swap.txt 2>/dev/null" | cut -c1-2000 > $C/logs/$r/environment.txt
  ssh pc82 "cd $B/$r/out && grep -vP '^CONN\t' attacker.tsv; echo '# CONN lines (first 30 and every non-held bulk/ladder-64M/16M/4M line)'; grep -P '^CONN\t' attacker.tsv | head -30; grep -P '^CONN\t' attacker.tsv | awk -F'\t' '\$3 ~ /bulk|67108864|16777216|4194304/ && \$8 != \"held\"'" > $C/logs/$r/attacker-excerpt.tsv
  ssh pc82 "cd $B/$r/out && for f in nmt-diff-bulkend.txt nmt-diff-h90.txt nmt-diff-rend.txt; do echo \"== \$f\"; grep -E '^(Total|-  *(Java Heap|Internal|Thread|Class))' \$f 2>/dev/null; done" > $C/logs/$r/nmt-diffs.txt
  ssh pc82 "cd $B/$r/out && [ -e histo-h170.txt ] && head -60 histo-h170.txt && grep -E 'netty.buffer.PoolChunk\$|NettyServerRpcConnection\$|NettyRpcFrameDecoder\$|PooledUnsafeDirectByteBuf\$|EpollSocketChannel\$|PoolSubpage\$|DirectArena\$' histo-h170.txt && tail -1 histo-h170.txt" > $C/logs/$r/histo-h170-excerpt.txt 2>/dev/null
  [ -s $C/logs/$r/histo-h170-excerpt.txt ] || rm -f $C/logs/$r/histo-h170-excerpt.txt
  ssh pc82 "cd $B/$r/out && awk -F, 'NR<=1 || \$4==0' control.csv | head -200" > $C/logs/$r/control-failures.csv
  ssh pc82 "cd $B/$r && L=\$(ls logs/hbase-*-regionserver-*.log); grep -m3 -A28 'caught unexpected downstream' \$L | cut -c1-300; echo '== C10-PATCH (first 5, count)'; grep -m5 C10-PATCH \$L | cut -c1-250; grep -c C10-PATCH \$L" > $C/logs/$r/rs-log-excerpt.txt
done
