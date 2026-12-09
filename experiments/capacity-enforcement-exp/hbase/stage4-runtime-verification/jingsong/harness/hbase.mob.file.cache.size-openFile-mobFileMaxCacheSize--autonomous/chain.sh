#!/bin/bash
# Runs the steps of one phase in order on pc75 (never overlapping). Usage: chain.sh instcheck-cluster | run1
RUN=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-run1
HN="$RUN/harness"
case "$1" in
instcheck-cluster)
  "$HN/cluster-run.sh" arm instcheck S0 0 read 60
  "$HN/cluster-run.sh" arm instcheck S10 10 read 60
  "$HN/cluster-run.sh" arm instcheck S5000 5000 read 60
  "$HN/cluster-run.sh" arm instcheck par-S10 10 readpar 60
  python3 "$HN/analyze_cluster.py" "$RUN/cluster/instcheck" "$RUN/cluster/cluster-run.log" --n 60 --serial 0,10,5000 --par 10 > "$RUN/cluster/instcheck/analysis.txt" 2>&1
  echo "CHAIN instcheck-cluster done $(date +%s)" ;;
run1)
  "$HN/cluster-run.sh" stopall   # no daemon runs during the unit tier
  "$HN/unit-run.sh" run1
  python3 "$HN/analyze_unit.py" "$RUN/unit-run1" > "$RUN/unit-run1/analysis.txt" 2>&1
  for S in 0 20 200 1000 5000; do "$HN/cluster-run.sh" arm run1 S$S $S read 2000; done
  "$HN/cluster-run.sh" arm run1 par-S20 20 readpar 2000
  python3 "$HN/analyze_cluster.py" "$RUN/cluster/run1" "$RUN/cluster/cluster-run.log" > "$RUN/cluster/run1/analysis.txt" 2>&1
  "$HN/cluster-run.sh" stopall
  echo "CHAIN run1 done $(date +%s)" ;;
esac
# --- added 2026-12-08 after attempt a (A14): restart of the cluster tier only, frozen v2 analysis, v1 beside it
case "$1" in
run1-cluster-b)
  for S in 0 20 200 1000 5000; do "$HN/cluster-run.sh" arm run1 S$S $S read 2000; done
  "$HN/cluster-run.sh" arm run1 par-S20 20 readpar 2000
  python3 "$HN/analyze_cluster_v2.py" "$RUN/cluster/run1" "$RUN/cluster/cluster-run.log" > "$RUN/cluster/run1/analysis-v2.txt" 2>&1
  python3 "$HN/analyze_cluster.py" "$RUN/cluster/run1" "$RUN/cluster/cluster-run.log" > "$RUN/cluster/run1/analysis-v1.txt" 2>&1
  "$HN/cluster-run.sh" stopall
  echo "CHAIN run1-cluster-b done $(date +%s)" ;;
esac
