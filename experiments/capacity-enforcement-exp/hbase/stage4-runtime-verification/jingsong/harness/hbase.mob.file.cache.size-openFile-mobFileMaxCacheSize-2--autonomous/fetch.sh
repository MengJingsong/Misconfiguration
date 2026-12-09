#!/usr/bin/env bash
# Copies the small run-1 evidence from pc89 into ~/writeup-hbase/s4/o59/run1/ (full logs stay on the node).
set -euo pipefail
R=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2-run1
O=/users/jason92/writeup-hbase/s4/o59/run1
mkdir -p "$O"
scp -q pc89:$R/run1.out "$O/run1.out"
ssh pc89 "cd $R && tar czf - \
  unit/run1/lines-*.txt unit/run1/analyze_unit.out unit/run1/summary-*.txt unit/run1/TEST-*.xml unit/run1/cap*/ \
  unit/run1-rep/lines-*.txt unit/run1-rep/analyze_unit.out unit/run1-rep/cap*/*.heap.json \
  c-run1/readings/samples.txt c-run1/readings/analyze_cluster.out c-run1/readings/*/client.txt \
  c-run1/readings/*/*.json c-run1/readings/*/p2.fds.txt c-run1/conf/hbase-site.xml c-run1/conf/hbase-env.sh \
  leftovers-run1.json" | tar xzf - -C "$O"
# RegionServer log lines about the MOB cache (the full logs stay on the node)
ssh pc89 "grep -h -E 'MobFileCache|mob file cache|MobFileCache disabled' $R/c-run1/logs/hbase-*-regionserver-*.log | cut -c1-300" > "$O/c-run1/rs-mobfilecache.log" || true
du -sh "$O"
