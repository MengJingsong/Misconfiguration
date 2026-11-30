#!/bin/bash
# o167 unit tier (case B2e, with amendments A1-A4 of 2026-11-29). Runs on the node.
set -uo pipefail
RUN=/mydata/jingsong-cass-s4/o167
BASE=/mydata/s4/cassandra-base
H=$RUN/harness
mkdir -p $RUN/logs $RUN/probe
LOG=$RUN/logs/unit.log
exec >>"$LOG" 2>&1
step() { echo "+ [$(date +%s%3N)] $*"; eval "$@"; local rc=$?; echo "  -> rc=$rc [$(date +%s%3N)]"; if [ $rc -ne 0 ]; then echo "STOP: step failed: $*"; echo FAILED > $RUN/logs/unit.status; exit $rc; fi; }
echo "=== unit tier start $(date) host=$(hostname) arch=$(uname -m)"
echo RUNNING > $RUN/logs/unit.status
D=src/java/org/apache/cassandra/index/sasi/disk
T=test/unit/org/apache/cassandra/index/sasi/disk
# step 1
step "df -h /mydata"
step "java -version 2>&1; ant -version"
# step 2 (A2)
step "test ! -e $RUN/stock && test ! -e $RUN/b8192"
step "cp -a $BASE $RUN/stock"
step "cp -a $BASE $RUN/b8192"
# step 3 (+A3)
step "sed -i 's/public static final int BLOCK_SIZE = 4096;/public static final int BLOCK_SIZE = 8192;/' $RUN/b8192/$D/OnDiskIndexBuilder.java"
step "grep -n 'BLOCK_SIZE =' $RUN/*/$D/OnDiskIndexBuilder.java"
step "grep -q 'BLOCK_SIZE = 8192;' $RUN/b8192/$D/OnDiskIndexBuilder.java && grep -q 'BLOCK_SIZE = 4096;' $RUN/stock/$D/OnDiskIndexBuilder.java"
step "cd $RUN/b8192 && grep -rl 'OnDiskIndexBuilder.BLOCK_SIZE' src/java"
step "cd $RUN/b8192 && touch $D/OnDiskBlock.java $D/OnDiskIndex.java"
# step 4
step "cp $H/BlockSizeProbeTest.java $RUN/stock/$T/ && cp $H/BlockSizeProbeTest.java $RUN/b8192/$T/"
# step 5
step "cd $RUN/stock && ant jar build-test </dev/null > $RUN/logs/build-stock.log 2>&1; tail -3 $RUN/logs/build-stock.log; grep -q 'BUILD SUCCESSFUL' $RUN/logs/build-stock.log"
step "cd $RUN/stock/build/classes/main && javap -c -p 'org/apache/cassandra/index/sasi/disk/OnDiskIndexBuilder\$MutableBlock.class' org/apache/cassandra/index/sasi/disk/OnDiskBlock.class | grep -cE 'sipush +4096'"
step "cd $RUN/stock && PROBE_DIR=$RUN/probe ant testsome -Dtest.name=org.apache.cassandra.index.sasi.disk.BlockSizeProbeTest -Dtest.timeout=3600000 -Dno-build-test=true </dev/null > $RUN/logs/test-stock.log 2>&1; echo ant_rc=\$?; tail -25 $RUN/logs/test-stock.log"
# step 6
step "cd $RUN/b8192 && ant jar build-test </dev/null > $RUN/logs/build-b8192.log 2>&1; tail -3 $RUN/logs/build-b8192.log; grep -q 'BUILD SUCCESSFUL' $RUN/logs/build-b8192.log"
step "cd $RUN/b8192/build/classes/main && javap -c -p 'org/apache/cassandra/index/sasi/disk/OnDiskIndexBuilder\$MutableBlock.class' org/apache/cassandra/index/sasi/disk/OnDiskBlock.class > $RUN/logs/javap-b8192.txt; grep -cE 'sipush +8192' $RUN/logs/javap-b8192.txt; ! grep -qE 'sipush +4096' $RUN/logs/javap-b8192.txt"
step "cd $RUN/b8192 && PROBE_DIR=$RUN/probe ant testsome -Dtest.name=org.apache.cassandra.index.sasi.disk.BlockSizeProbeTest -Dtest.methods=r2,r3,c1 -Dtest.timeout=3600000 -Dno-build-test=true </dev/null > $RUN/logs/test-b8192.log 2>&1; echo ant_rc=\$?; tail -25 $RUN/logs/test-b8192.log"
# step 7
step "cat $RUN/probe/probe-B4096.csv $RUN/probe/probe-B8192.csv"
# step 8
echo "+ ls $RUN/probe/*.db (expect none)"; ls $RUN/probe/*.db 2>&1
echo "+ java processes from this run (expect none):"; ps -eo pid,cmd | grep "[j]ava" | grep "$RUN" || echo none
echo "=== unit tier end $(date)"
echo DONE > $RUN/logs/unit.status
