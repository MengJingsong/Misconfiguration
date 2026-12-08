#!/usr/bin/env bash
# D1: per arm, count actual java.lang.OutOfMemoryError lines in the RS log and .out (runs on the node after the arms).
R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2-run1
for o in "$R"/cluster/out/*/; do
  ls "$o"/hbase-*-regionserver-*.log >/dev/null 2>&1 || continue
  grep -c 'java.lang.OutOfMemoryError' "$o"/hbase-*-regionserver-*.log "$o"/hbase-*-regionserver-*.out > "$o/rs-oom-count.txt"
  echo "$(basename "$o"): $(tr '\n' ' ' < "$o/rs-oom-count.txt")"
done
