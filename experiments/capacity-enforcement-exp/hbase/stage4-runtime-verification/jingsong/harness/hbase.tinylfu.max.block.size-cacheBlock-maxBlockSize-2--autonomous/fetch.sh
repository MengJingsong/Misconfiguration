#!/usr/bin/env bash
# Copies the small readings (no daemon logs, no full histograms) from the node to run1/<dest>.
# Usage: fetch.sh unit|cluster <local dest dir>
R=/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2-run1
T=$1; DST=$2; mkdir -p "$DST"
case $T in
  unit)
    rsync -a --include='unit-run-*.log' --include='lines-*.txt' --include='org.apache.hadoop.hbase.io.hfile.*.txt' \
      --include='TEST-*.xml' --include='mvn-*.log' --exclude='*' "pc75:$R/unit/" "$DST/"
    for f in "$DST"/mvn-*.log; do grep -E 'Tests run:|BUILD|ERROR\]|Total time|Finished at' "$f" > "$f.excerpt"; rm -f "$f"; done ;;
  cluster)
    rsync -a --include='*/' --include='reading-*.txt' --include='heap.txt' --include='histogram-excerpt.txt' --include='marks.txt' \
      --include='allocating.txt' --include='rs-status-cache-class.txt' --include='rs-cmdline.txt' --include='rs-conf-knob.txt' \
      --include='store-files*.txt' --include='trailers.txt' --include='describe.out' --include='rs-total-counts.txt' \
      --include='rs-toolarge-lines.txt' --include='samples.txt' --include='hbase-site.xml' --include='hbase-env.sh' \
      --include='pe-*.out' --exclude='*' "pc75:$R/cluster/out/" "$DST/out/"
    rsync -a --include='cluster-run-*.log' --exclude='*' "pc75:$R/cluster/" "$DST/"
    for f in $(find "$DST" -name 'pe-*.out'); do grep -hE 'Finished class|Exception' "$f" | grep -v DEBUG > "$f.tmp"; mv "$f.tmp" "$f"; done
    for f in "$DST"/cluster-run-*.log; do grep -vE 'zookeeper\.(ZooKeeper|ClientCnxn)|^SLF4J' "$f" | cut -c1-400 > "$f.tmp"; mv "$f.tmp" "$f"; done ;;
esac
du -sh "$DST"
