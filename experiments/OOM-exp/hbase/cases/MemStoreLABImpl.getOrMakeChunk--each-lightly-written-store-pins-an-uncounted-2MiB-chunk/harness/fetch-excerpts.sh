#!/bin/bash
# Copy the small per-run excerpts of finished runs from pc72 into ../logs/<run>/ (session node).
D=$(cd "$(dirname "$0")/../logs" && pwd)
for r in $(ssh pc72 'cd /mydata/jingsong-oom-hbase/S8/runs && for x in */; do x=${x%/}; grep -q "^END" $x/run.log 2>/dev/null && echo $x; done'); do
  mkdir -p $D/$r
  rsync -a --include='run.log' --include='summary.txt' --include='endpoint.txt' --include='vmflags.txt' \
    --include='conf-extract.txt' --include='conf-diff.txt' --include='cgroup.txt' --include='env.txt' --include='rs-args.txt' \
    --include='dump-info.txt' --include='dump-scan.txt' --exclude='*' pc72:/mydata/jingsong-oom-hbase/S8/runs/$r/ $D/$r/
done
ls $D
