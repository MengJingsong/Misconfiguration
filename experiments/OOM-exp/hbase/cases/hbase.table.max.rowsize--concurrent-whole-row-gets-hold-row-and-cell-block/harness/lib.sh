#!/bin/bash
# C7 shared shell functions (sourced by load.sh and run.sh). Layout (design §2.5): one copy of the distribution
# $B/hbase (never edited), conf dirs $B/conf (default deployment) and $B/conf-int (+ hbase.table.max.rowsize=268435456),
# one data dir $B/data (hbase.tmp.dir: hbase.rootdir and ZooKeeper data follow it), per run $B/runs/<run>/.
B=/mydata/jingsong-oom-hbase/C7; HS=$B/harness; H=$B/hbase; D=$B/data; G=$B/golden
J8=/usr/lib/jvm/java-8-openjdk-amd64
export JAVA_HOME=$J8 PATH=$J8/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS HBASE_ZOOKEEPER_OPTS
ts() { date '+%F %T.%3N'; }
note() { echo "$(ts) $*" | tee -a $R/run.log; }
CP() { echo "$1:$H/lib/*:$H/lib/client-facing-thirdparty/*:$HS/classes"; }

hbase_up() { pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | grep -qE ':(2181|160[0-2][0-9]|16030) '; }

# start_cluster <conf dir> <heap: 2g|1536m|...|default> <rs opts>; sets ZPID MPID RSPID
start_cluster() {
  local CONF=$1 HEAP=$2 RSOPTS=$3
  export HBASE_CONF_DIR=$CONF HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
  cd $R
  $H/bin/hbase-daemon.sh start zookeeper > $R/s/start-zk.out 2>&1
  sleep 3
  $H/bin/hbase-daemon.sh start master > $R/s/start-master.out 2>&1
  local HSENV=(); [ "$HEAP" != default ] && HSENV=(HBASE_HEAPSIZE=$HEAP)
  systemd-run --user --scope -q -p MemorySwapMax=0 --unit=c7-rs-$RUN-$$ \
    env "${HSENV[@]}" HBASE_REGIONSERVER_OPTS="$RSOPTS" $H/bin/hbase-daemon.sh start regionserver > $R/s/start-rs.out 2>&1
  note "RS scope: $(systemctl --user show c7-rs-$RUN-$$.scope -p MemorySwapMax -p MemoryMax 2>/dev/null | tr '\n' ' ')"
  RSPID=$(cat $R/pids/hbase-$USER-regionserver.pid); MPID=$(cat $R/pids/hbase-$USER-master.pid); ZPID=$(cat $R/pids/hbase-$USER-zookeeper.pid)
  ln -sf gc-rs-pid$RSPID.log $R/logs/gc-rs.log; ln -sf rs-vm-pid$RSPID.log $R/logs/rs-vm.log
  note "pids zk=$ZPID master=$MPID rs=$RSPID heap=$HEAP conf=$CONF"
  local i; for i in $(seq 300); do grep -q "Master has completed initialization" $R/logs/hbase-$USER-master-*.log 2>/dev/null && break; sleep 1; done
  note "master initialized after ${i}s"
  jcmd $RSPID VM.flags > $R/rs-vmflags.txt 2>&1; ps -o args= -p $RSPID > $R/rs-cmdline.txt
  jcmd $MPID VM.flags > $R/master-vmflags.txt 2>&1; jcmd $ZPID VM.flags > $R/zk-vmflags.txt 2>&1
}

# kill everything this run started (data is restored from the golden copy before every run, so no clean shutdown needed)
kill_cluster() {
  local p i
  # kill the hbase-daemon.sh wrappers first with SIGKILL: their trap (cleanAfterRun) would otherwise start a cleanup JVM
  # (`HMaster clear`, `zkcli delete`) after the daemon dies, which outlives the run (CAL, is-1, 2026-12-09)
  pkill -9 -u $USER -f 'hbase-daemon.sh' 2>/dev/null
  for p in $RSPID $MPID $ZPID; do kill -TERM $p 2>/dev/null; done
  for i in $(seq 30); do kill -0 $RSPID 2>/dev/null || kill -0 $MPID 2>/dev/null || kill -0 $ZPID 2>/dev/null || break; sleep 1; done
  for p in $RSPID $MPID $ZPID; do kill -9 $p 2>/dev/null; done
  sleep 2
  systemctl --user stop c7-rs-$RUN-$$.scope 2>/dev/null
  for i in $(seq 30); do pgrep -u $USER -f 'Dproc_(zookeeper|master|regionserver|zkcli)' >/dev/null || break; sleep 1; done
  pkill -9 -u $USER -f 'Dproc_(zookeeper|master|regionserver|zkcli)' 2>/dev/null
  pkill -9 -u $USER -f 'hbase-daemon.sh' 2>/dev/null
  sleep 3
  local LEFT=$(pgrep -u $USER -af 'Dproc_(zookeeper|master|regionserver|zkcli)|java.* (C7Get|C7Probe|C7Wait|C7Load)')
  [ -n "$LEFT" ] && note "WARNING: processes left: $LEFT"
  ss -ltn | grep -E ':(2181|160[0-2][0-9]|16030) ' && note "WARNING: ports left"
}

# restore $D from the golden copy: everything copied, except the c7 store-file directories, which are hard-linked
# (HFiles are immutable and the golden ones are read-only; a run only reads them)
restore_data() {
  rm -rf $D
  rsync -a --exclude='/hbase/data/default/c7/*/f/' $G/ $D/
  local f r
  for f in $G/hbase/data/default/c7/*/f; do r=$(basename $(dirname $f)); cp -al $f $D/hbase/data/default/c7/$r/f; done
}
