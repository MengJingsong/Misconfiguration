#!/usr/bin/env bash
# Pre-freeze cluster instcheck: data dir c-ic, F=30, K=400; arms C=0, 5, 1000 (exercises every band once).
R=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2-run1/harness
$R/cluster-run.sh setup ic
$R/cluster-run.sh load ic 1000 30 400
$R/cluster-run.sh arm ic IC0 0 30
$R/cluster-run.sh arm ic IC5 5 30
$R/cluster-run.sh arm ic IC1000 1000 30
