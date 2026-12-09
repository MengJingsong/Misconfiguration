#!/usr/bin/env bash
# Stage-4 o45: copy small readings from the node run folder to run1/ on pc63 (after the run; not an instrument;
# adapted from order 44). Usage: fetch.sh prefreeze | unit | cluster
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-run1
DST=~/writeup-hbase/s4/o45/run1
case ${1:?prefreeze|unit|cluster} in
  prefreeze)
    mkdir -p "$DST/prefreeze/instcheck"
    ssh pc99 "cat $RF/unit/instcheck/lines.txt" > "$DST/prefreeze/unit-instcheck-lines.txt"
    ssh pc99 "grep -vE '^\[(INFO|WARNING)\] (Download|Copying)' $RF/unit/unit-run-instcheck.log | cut -c1-600" > "$DST/prefreeze/unit-run-instcheck.log"
    ssh pc99 "grep -E 'BUILD|ERROR|Total time' $RF/unit/precheck-test-compile.log | tail -5; cat $RF/unit/unit-run-precheck.log" > "$DST/prefreeze/unit-run-precheck.log"
    ssh pc99 "cat $RF/cluster/flood-selftest.txt" > "$DST/prefreeze/flood-selftest.txt"
    for f in precheck setup instcheck; do
      ssh pc99 "grep -vE 'zookeeper.ZooKeeper: Client environment|^\s+at ' $RF/cluster/cluster-run-$f.log | cut -c1-400" > "$DST/prefreeze/cluster-run-$f.log"
    done
    ssh pc99 "cd $RF/cluster/out/instcheck && tar cf - --exclude='*.log' --exclude='*.out' --exclude='rs.log.copy' --exclude='histogram-full.txt.gz' --exclude='rs-conf.xml' --exclude='SecurityAuth.audit' . ; tar cf - flood-*.out" | tar xif - -C "$DST/prefreeze/instcheck"
    ;;
  unit)
    mkdir -p "$DST/unit"
    for r in rep1 rep2 rep3 regression; do
      mkdir -p "$DST/unit/$r"
      ssh pc99 "cd $RF/unit/$r && cat lines.txt 2>/dev/null" > "$DST/unit/$r/lines.txt"
      ssh pc99 "cd $RF/unit/$r && cat org.*.txt 2>/dev/null; grep -E 'Tests run:|BUILD|Total time' mvn-*.log | tail -6" > "$DST/unit/$r/surefire-summary.txt"
    done
    ssh pc99 "grep -vE '^\[(INFO|WARNING)\] (Download|Copying)' $RF/unit/unit-run-run.log | cut -c1-600" > "$DST/unit/unit-run-run.log"
    ;;
  cluster)
    mkdir -p "$DST/cluster"
    for f in arms arm-A arm-D arm-B arm-C1 arm-C2 arm-X arm-Z; do
      ssh pc99 "grep -vE 'zookeeper.ZooKeeper: Client environment|^\s+at |INFO  \[' $RF/cluster/cluster-run-$f.log 2>/dev/null | cut -c1-400" > "$DST/cluster/cluster-run-$f.log"
    done
    for a in A D B C1 C2 X Z; do
      mkdir -p "$DST/cluster/$a"
      ssh pc99 "cd $RF/cluster/out/$a 2>/dev/null && tar cf - --exclude='*.log' --exclude='*.out' --exclude='rs.log.copy' --exclude='histogram-full.txt.gz' --exclude='rs-conf.xml' --exclude='SecurityAuth.audit' . 2>/dev/null; cd $RF/cluster/out/$a && tar cf - flood-*.out 2>/dev/null" | tar xif - -C "$DST/cluster/$a" 2>/dev/null
      ssh pc99 "cd $RF/cluster/out/$a 2>/dev/null && grep -hE 'FifoRpcScheduler|RpcServerFactory|NettyRpcServer|for buffer allocation|ERROR|Exception|WARN.*ipc' rs.log.copy 2>/dev/null | cut -c1-400 | sort -u | head -60" > "$DST/cluster/$a/rs-log-excerpt.txt"
      ssh pc99 "cd $RF/cluster/out/$a 2>/dev/null && grep -E 'Full GC' gc-rs.log 2>/dev/null | tail -12 | cut -c1-300" > "$DST/cluster/$a/gc-rs-excerpt.txt"
    done
    ;;
esac
du -sh "$DST"
