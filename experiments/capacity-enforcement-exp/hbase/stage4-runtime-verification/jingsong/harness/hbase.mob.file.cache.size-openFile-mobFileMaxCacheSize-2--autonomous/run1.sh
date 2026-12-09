#!/usr/bin/env bash
# Run 1 chain (after the freeze): unit tier (B2e as amended), its recorded-only repeat, then the cluster tier
# (B3e as amended), then both frozen analyses. Steps run one after the other, never overlapping.
R=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2-run1
H=$R/harness
echo "RUN1 START $(date '+%F %T %Z') epoch $(date +%s)"
$H/unit-run.sh run1 cap0 cap20 cap50 cap1000
python3 $H/analyze_unit.py $R/unit/run1 > $R/unit/run1/analyze_unit.out; tail -1 $R/unit/run1/analyze_unit.out
$H/unit-run.sh run1-rep cap0 cap20 cap50 cap1000
python3 $H/analyze_unit.py $R/unit/run1-rep > $R/unit/run1-rep/analyze_unit.out; tail -1 $R/unit/run1-rep/analyze_unit.out
$H/cluster-run.sh setup run1
$H/cluster-run.sh load run1 1000 400 4000
for a in "C0 0" "C1000 1000" "C50 50" "C200 200" "C50r 50" "C1000r 1000"; do
  set -- $a
  $H/cluster-run.sh arm run1 "$1" "$2" 400
done
python3 $H/analyze_cluster.py $R/c-run1/readings 400 4000 > $R/c-run1/readings/analyze_cluster.out; tail -1 $R/c-run1/readings/analyze_cluster.out
python3 /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py leftovers --ports 2181,16000,16010,16020,16030 > $R/leftovers-run1.json 2>&1; echo "leftovers exit $?"
echo "RUN1 DONE $(date '+%F %T %Z') epoch $(date +%s)"
