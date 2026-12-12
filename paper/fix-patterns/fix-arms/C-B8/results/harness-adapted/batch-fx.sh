#!/usr/bin/env bash
# A18 option A, C-B8 fix arm (FX-design.md, frozen 2026-12-11): S condition, P64 load, 1 GiB heap, container 2 GiB.
# T = cassandra-stock (unpatched), FX = cassandra-fx (fx.diff). Order: t-1 (gate), fx-1, t-2, fx-2, t-3, fx-3.
B=/mydata/jingsong-oom/a18-fx/C-B8
cd $B
PIDF=/mydata/s4/DRIVER-a18fx-C-B8.pid
echo $$ > $PIDF
# wait for any other batch-fx/arm3 driver (excluding this process)
while ps -eo pid=,args= | awk -v me=$$ '$1!=me' | grep -qE '^ *[0-9]+ bash harness/(batch-fx|arm3)\.sh'; do sleep 10; done
export REPLAY_TIMEOUT=900 DROP_SSTABLES=1 KEEP_DUMP=0 HISTO_AFTER=20
CAP_END=${CAP_END:?}   # epoch seconds: node-time cap (1.5 h from lock)
STOCK_SHA=c9caf71d644b8868e0643e95207d6b76192229cd581896c26a4da10e0659b234
FX_SHA=$(sha256sum $B/cassandra-fx/build/apache-cassandra-5.0.9-SNAPSHOT.jar | cut -d' ' -f1)
blog() { echo "[$(date +%T)] $*" | tee -a $B/batch.log; }
valid() { # run expected_sha -> 0 if valid
  local a=$B/runs/$1/arm.log
  grep -q "jar_count=1 $2 " $a || { blog "invalid $1: jar sha/count"; return 1; }
  [ $(grep -c 'max=2147483648 swap.max=0' $a) -ge 2 ] || { blog "invalid $1: memory.max/swap.max"; return 1; }
  grep -qE 'removed [1-9][0-9]* sstables' $a || { blog "invalid $1: no sstables removed"; return 1; }
  grep -q 'remaining Data.db: 0' $a || { blog "invalid $1: Data.db left"; return 1; }
  grep -q 'replay: Replaying seen' $a || { blog "invalid $1: no Replaying line"; return 1; }
  return 0
}
tooom() { grep -q 'java.lang.OutOfMemoryError' $B/runs/$1/replay/stdout.txt 2>/dev/null && grep -q 'replay: outcome=died' $B/runs/$1/arm.log; }
LASTRUN=
run1() { # arm n -> sets LASTRUN; returns 2 on stop
  local arm=$1 n=$2 id cdir sha
  [ -e $B/STOP ] && { blog "STOP file present"; return 2; }
  [ $(date +%s) -ge $CAP_END ] && { blog "node-time cap reached before $arm-$n"; return 2; }
  if [ $arm = t ]; then cdir=$B/cassandra-stock sha=$STOCK_SHA; else cdir=$B/cassandra-fx sha=$FX_SHA; fi
  id=a18-$arm-s-p64-1g-r$n
  for sfx in "" b; do
    local BM=$cdir/build/lib/jars/byteman-4.0.20.jar
    local FS="-javaagent:$BM=boot:$BM,script:$B/harness/flush-stall.btm -Db8.flushdelay=10000"
    blog "start $id$sfx CDIR=$cdir"
    CDIR=$cdir bash harness/arm3.sh $id$sfx 1024 map 5900 150 64 $FS > /dev/null 2>&1
    blog "end $id$sfx: $(grep -h 'RESULT' $B/runs/$id$sfx/arm.log)"
    LASTRUN=$id$sfx
    valid $id$sfx $sha && return 0
    [ -n "$sfx" ] && { blog "second invalid run ($id$sfx): stop"; return 2; }
    [ $(date +%s) -ge $CAP_END ] && { blog "cap reached, no rerun"; return 2; }
  done
}
main() {
  run1 t 1 || return
  if tooom $LASTRUN; then ORDER="fx:1 t:2 fx:2 t:3 fx:3"; else
    blog "gate: t-1 did not OOM; running t-2"
    run1 t 2 || return
    tooom $LASTRUN || { blog "gate: t-1 and t-2 did not OOM: S endpoint not reproduced on x86; FX not run (D9)"; return; }
    ORDER="fx:1 fx:2 t:3 fx:3"
  fi
  for r in $ORDER; do run1 ${r%:*} ${r#*:}; [ $? = 2 ] && return; done
  blog "batch complete"
}
main
blog "driver exit; left: daemon=$(pgrep -fc '[o]rg.apache.cassandra.service.CassandraDaemon') client=$(pgrep -fc '[B]8Load')"
rm -f $PIDF
