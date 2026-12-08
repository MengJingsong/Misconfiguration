#!/usr/bin/env bash
# Copies the small cluster-tier readings (no daemon logs, no full histograms) from the node to run1/<dest>.
# Usage: fetch.sh <node-subdir: cluster | cluster-attempt1> <local dest dir>
R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes-run1
SRC=$1; DST=$2; mkdir -p "$DST"
rsync -a --include='*/' --include='reading-*.txt' --include='heap.txt' --include='histogram-excerpt.txt' --include='marks.txt' \
  --include='allocating.txt' --include='rs-status-cache-class.txt' --include='rs-cmdline.txt' --include='store-files*.txt' \
  --include='rs-total-counts.txt' --include='rs-cache-class-lines.txt' --include='samples.txt' --include='jstat.txt' --include='du.txt' \
  --include='hbase-site.xml' --include='hbase-env.sh' --include='cluster-run-*.log' --include='cluster-run-all.console' --include='pe-*.out' \
  --exclude='*' "pc99:$R/$SRC/" "$DST/"
# PE outputs reduced to their result lines
for f in $(find "$DST" -name 'pe-*.out'); do grep -hE 'Finished class|Exception' "$f" | grep -v DEBUG > "$f.tmp"; mv "$f.tmp" "$f"; done
du -sh "$DST"
