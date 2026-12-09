#!/usr/bin/env bash
# Pre-freeze end-to-end instcheck with the final harness (A8): unit C=5 (+recorded-only concurrency), 0, 1000 at
# F=30/K=200; cluster C=0, 5, 1000 at F=30/K=400 on data dir c-ic. Then both frozen analyses on the real output.
R=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2-run1
H=$R/harness
export O59_F=30 O59_K=200
rm -rf "${R:?}/unit/pf-"*
O59_IC_C=5 O59_IC_CONC=1 $H/unit-run.sh pf-c5 instcheck
O59_IC_C=0 O59_IC_CONC=0 $H/unit-run.sh pf-c0 instcheck
O59_IC_C=1000 O59_IC_CONC=0 $H/unit-run.sh pf-c1000 instcheck
mkdir -p $R/unit/pf-all
for c in 0 5 1000; do cp $R/unit/pf-c$c/lines-instcheck.txt $R/unit/pf-all/lines-ic$c.txt; cp -r $R/unit/pf-c$c/ic$c $R/unit/pf-all/; done
python3 $H/analyze_unit.py $R/unit/pf-all
rm -rf "${R:?}/c-ic"
$H/cluster-run.sh setup ic
$H/cluster-run.sh load ic 1000 30 400
$H/cluster-run.sh arm ic IC0 0 30
$H/cluster-run.sh arm ic IC5 5 30
$H/cluster-run.sh arm ic IC1000 1000 30
python3 $H/analyze_cluster.py $R/c-ic/readings 30 400
echo "PREFREEZE DONE $(date '+%F %T %Z')"
