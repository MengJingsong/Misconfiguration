#!/usr/bin/env bash
# Stage-4 o46: copy small readings from the node run folder to run1/ on pc63 (not an instrument; adapted from o44).
# Usage: fetch.sh unit | cluster | cluster-attempt1 | cluster-attempt2 | prefreeze
set -uo pipefail
RF=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2-run1
W=~/writeup-hbase/s4/o46/run1
case ${1:?unit|cluster|prefreeze} in
  unit)
    mkdir -p "$W/unit"
    ssh pc72 "cd $RF/unit && tar cf - unit-run-run.log lines-unit.txt lines-u3-config.txt *.txt *.xml 2>/dev/null" | tar xf - -C "$W/unit"
    for T in TestMasterFifoQueueCap TestMasterFifoQueueCapMini TestFifoRpcScheduler; do
      ssh pc72 "grep -E 'Tests run:|BUILD|Total time|ERROR\]' $RF/unit/mvn-$T.log | head -20" > "$W/unit/mvn-summary-$T.txt"
    done
    # the Mini output is large: keep only the O46 lines and the scheduler/allocator lines
    f=$(ls "$W"/unit/*TestMasterFifoQueueCapMini-output.txt 2>/dev/null | head -1)
    [ -n "$f" ] && { grep -E '^O46-|Using MasterFifoRpcScheduler|for buffer allocation|harness: refused|CallQueueTooBig' "$f" | cut -c1-400 | head -400 > "$W/unit/TestMasterFifoQueueCapMini-output-excerpt.txt"; rm -f "$f"; }
    ;;
  cluster|cluster-attempt1|cluster-attempt2)
    if [ "$1" = cluster ]; then SRC=$RF/cluster; DST=$W/cluster; else n=${1#cluster-}; SRC=$RF/cluster/$n; DST=$W/cluster-$n; fi
    mkdir -p "$DST"
    for f in cluster-run-arms.log cluster-run-arm-A.log cluster-run-arm-D.log cluster-run-arm-B.log cluster-run-arm-C.log cluster-run-arm-C1.log cluster-run-arm-C2.log; do
      ssh pc72 "grep -v '+ javac' $SRC/$f 2>/dev/null | grep -vE 'zookeeper\.|ZooKeeper|ClientCnxn' | cut -c1-400" > "$DST/$f"
    done
    for a in A D B C C1 C2; do
      mkdir -p "$DST/$a"
      ssh pc72 "cd $SRC/out/$a 2>/dev/null && tar cf - --exclude='*.log' --exclude='*.out' --exclude='master.log.copy' --exclude='histogram-full.txt.gz' --exclude='master-conf.xml' --exclude='rs-conf.xml' --exclude='SecurityAuth.audit' --exclude='*.log.copy' --exclude='hbase-*.out' . 2>/dev/null" | tar xf - -C "$DST/$a" 2>/dev/null
      ssh pc72 "cd $SRC/out/$a && cat qfill-main.out qfill-warm1.out qfill-warm2.out 2>/dev/null | head -0; tar cf - qfill-*.out 2>/dev/null" | tar xf - -C "$DST/$a" 2>/dev/null
      ssh pc72 "cd $SRC/out/$a 2>/dev/null && grep -hE 'MasterFifoRpcScheduler|buffer allocation|HoldCreateObserver|ERROR|Exception|WARN.*ipc|harness: refused' master.log.copy 2>/dev/null | cut -c1-300 | sort -u | head -60" > "$DST/$a/master-log-excerpt.txt"
      ssh pc72 "cd $SRC/out/$a 2>/dev/null && grep -h 'failed to get live region servers from master' hbase-*-regionserver-*.log 2>/dev/null | cut -c1-200" > "$DST/$a/rs-bootstrap-warn.txt"
      ssh pc72 "cd $SRC/out/$a 2>/dev/null && grep -E 'Full GC|Pause Full' gc-master.log 2>/dev/null | tail -12 | cut -c1-300" > "$DST/$a/gc-master-excerpt.txt"
    done
    ;;
  prefreeze)
    mkdir -p "$W/prefreeze"
    for d in instcheck-1 instcheck; do
      mkdir -p "$W/prefreeze/$d"
      ssh pc72 "cd $RF/cluster/out/$d 2>/dev/null && tar cf - --exclude='*.log' --exclude='master.log.copy' --exclude='histogram-full.txt.gz' --exclude='master-conf.xml' --exclude='rs-conf.xml' --exclude='*.log.copy' --exclude='hbase-*.out' . 2>/dev/null" | tar xf - -C "$W/prefreeze/$d" 2>/dev/null
    done
    for f in cluster-run-precheck.log cluster-run-instcheck-1.log cluster-run-instcheck.log; do
      ssh pc72 "grep -v '+ javac' $RF/cluster/$f 2>/dev/null | grep -vE 'zookeeper\.|ZooKeeper|ClientCnxn' | cut -c1-300" > "$W/prefreeze/$f"
    done
    ssh pc72 "cat $RF/unit/unit-run-precheck.log" > "$W/prefreeze/unit-run-precheck.log"
    ;;
esac
du -sh "$W"
