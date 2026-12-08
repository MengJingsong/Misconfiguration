#!/usr/bin/env bash
# Copies the small cluster readings (no daemon logs, no full histograms) from the node to run1/cluster (order 38; adapted from
# order 37; written after the freeze, no instrument). Usage: fetch.sh <local dest dir>
R=/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2-run1
DST=$1; mkdir -p "$DST"
rsync -a --include='*/' --include='reading-*.txt' --include='heap.txt' --include='histogram-excerpt.txt' --include='marks.txt' \
  --include='rs-bucketcache-lines.txt' --include='rs-cmdline.txt' --include='rs-conf-knob.txt' --include='rs-hold-lines.txt' \
  --include='store-files*.txt' --include='trailers.txt' --include='describe.out' --include='rs-total-counts.txt' \
  --include='rs-error-lines.txt' --include='samples.txt' --include='hbase-site.xml' --include='hbase-env.sh' \
  --include='pe-*.out' --exclude='*' "pc75:$R/cluster/out/" "$DST/out/"
rsync -a --include='cluster-run-*.log' --include='analyze-cluster.txt' --exclude='*' "pc75:$R/cluster/" "$DST/"
for f in $(find "$DST/out" -name 'pe-*.out'); do grep -hE 'Finished|Exception|Start class' "$f" | grep -v DEBUG | cut -c1-260 > "$f.tmp"; mv "$f.tmp" "$f"; done
for f in "$DST"/cluster-run-*.log; do grep -vE 'zookeeper\.(ZooKeeper|ClientCnxn)|^SLF4J|^20[0-9-]+T[0-9:,]+ (INFO|WARN|DEBUG)' "$f" | cut -c1-400 > "$f.tmp"; mv "$f.tmp" "$f"; done
du -sh "$DST"
