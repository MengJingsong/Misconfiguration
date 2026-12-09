#!/usr/bin/env bash
# Stage-4 o45 attempt 2: copy small readings from the node run folder to run-a2/ on pc63 (not an instrument; adapted
# from attempt 1's fetch.sh). Usage: fetch.sh prefreeze | unit | cluster
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-attempt2
DST=~/writeup-hbase/s4/o45a2/run-a2
N=pc85
clarm() {   # $1 = node dir of the arm, $2 = local dest
  mkdir -p "$2"
  ssh $N "cd $1 2>/dev/null && tar cf - --exclude='*.log' --exclude='*.out' --exclude='rs.log.copy' --exclude='histogram-full.txt.gz' --exclude='rs-conf.xml' --exclude='SecurityAuth.audit' . 2>/dev/null; cd $1 && tar cf - flood-*.out 2>/dev/null" | tar xif - -C "$2" 2>/dev/null
  ssh $N "cd $1 2>/dev/null && grep -hE 'FifoRpcScheduler|RpcServerFactory|NettyRpcServer|for buffer allocation|ERROR|Exception|WARN.*ipc' rs.log.copy 2>/dev/null | cut -c1-400 | sort -u | head -60" > "$2/rs-log-excerpt.txt"
  ssh $N "cd $1 2>/dev/null && grep -E 'Full GC' gc-rs.log 2>/dev/null | tail -12 | cut -c1-300" > "$2/gc-rs-excerpt.txt"
}
case ${1:?prefreeze|unit|cluster} in
  prefreeze)
    mkdir -p "$DST/prefreeze/unit-ic/rep1" "$DST/prefreeze/cluster-ic"
    ssh $N "cat $RF/unit/instcheck/rep1/lines.txt" > "$DST/prefreeze/unit-ic/rep1/lines.txt"
    ssh $N "cd $RF/unit/instcheck/rep1 && cat org.*.txt 2>/dev/null; grep -E 'Tests run:|BUILD|Total time' mvn-*.log | tail -6" > "$DST/prefreeze/unit-ic/rep1/surefire-summary.txt"
    ssh $N "grep -vE '^\[(INFO|WARNING)\] (Download|Copying)' $RF/unit/unit-run-instcheck.log | cut -c1-700" > "$DST/prefreeze/unit-run-instcheck.log"
    ssh $N "grep -E 'BUILD|ERROR|Total time' $RF/unit/precheck-test-compile.log | tail -5; cat $RF/unit/unit-run-precheck.log" > "$DST/prefreeze/unit-run-precheck.log"
    ssh $N "cat $RF/cluster/flood-selftest.txt" > "$DST/prefreeze/flood-selftest.txt"
    ssh $N "cat $RF/prefreeze-chain.out | grep -E 'rc=|=== prefreeze'" > "$DST/prefreeze/prefreeze-chain-summary.txt"
    for f in precheck setup instcheck; do
      ssh $N "grep -vE 'zookeeper.ZooKeeper: Client environment|^\s+at |INFO  \[' $RF/cluster/cluster-run-$f.log | cut -c1-400" > "$DST/prefreeze/cluster-run-$f.log"
    done
    for a in ICA ICC1 ICC2; do clarm "$RF/cluster/ic/$a" "$DST/prefreeze/cluster-ic/$a"; done
    ;;
  unit)
    mkdir -p "$DST/unit"
    for r in rep1 rep2 rep3 regression; do
      mkdir -p "$DST/unit/$r"
      ssh $N "cd $RF/unit/$r && cat lines.txt 2>/dev/null" > "$DST/unit/$r/lines.txt"
      ssh $N "cd $RF/unit/$r && cat org.*.txt 2>/dev/null; grep -E 'Tests run:|BUILD|Total time' mvn-*.log | tail -6" > "$DST/unit/$r/surefire-summary.txt"
    done
    ssh $N "grep -vE '^\[(INFO|WARNING)\] (Download|Copying)' $RF/unit/unit-run-run.log | cut -c1-700" > "$DST/unit/unit-run-run.log"
    ;;
  cluster)
    mkdir -p "$DST/cluster"
    for f in arms arm-A arm-D arm-B arm-C1 arm-C2 arm-X arm-Z; do
      ssh $N "grep -vE 'zookeeper.ZooKeeper: Client environment|^\s+at |INFO  \[' $RF/cluster/cluster-run-$f.log 2>/dev/null | cut -c1-400" > "$DST/cluster/cluster-run-$f.log"
    done
    for a in A D B C1 C2 X Z; do clarm "$RF/cluster/out/$a" "$DST/cluster/$a"; done
    ;;
esac
du -sh "$DST"
