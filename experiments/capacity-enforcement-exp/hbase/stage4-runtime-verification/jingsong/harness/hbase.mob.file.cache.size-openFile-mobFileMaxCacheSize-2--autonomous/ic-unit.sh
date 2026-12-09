#!/usr/bin/env bash
# Pre-freeze unit instcheck: small F/K, C = 5 (binding, with the recorded-only concurrency pass), 0, 1000.
R=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2-run1
export O59_F=30 O59_K=200
O59_IC_C=5 O59_IC_CONC=1 $R/harness/unit-run.sh ic2-c5 instcheck
O59_IC_C=0 O59_IC_CONC=0 $R/harness/unit-run.sh ic2-c0 instcheck
O59_IC_C=1000 O59_IC_CONC=0 $R/harness/unit-run.sh ic2-c1000 instcheck
