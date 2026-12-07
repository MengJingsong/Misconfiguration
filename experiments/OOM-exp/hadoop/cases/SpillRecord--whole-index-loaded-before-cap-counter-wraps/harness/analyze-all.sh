#!/bin/bash
# analyse every dump in dumps/ (one at a time, nice), record size + sha256 prefix, then delete it
B=/mydata/jingsong-oom/B10; cd $B
for d in dumps/*.hprof; do
  [ -e "$d" ] || continue
  r=$(basename $d .hprof)
  bash harness/dump-analyze.sh $d analysis/$r.txt 7434 && grep -q "IndexCache \[" analysis/$r.txt && \
    { echo "$r.hprof $(stat -c %s $d) $(sha256sum $d | cut -c1-16) analysed $(date +%F\ %T)" >> analysis/deleted-dumps.txt; rm -f $d; }
done
echo "ANALYSIS DONE $(date +%T)"
