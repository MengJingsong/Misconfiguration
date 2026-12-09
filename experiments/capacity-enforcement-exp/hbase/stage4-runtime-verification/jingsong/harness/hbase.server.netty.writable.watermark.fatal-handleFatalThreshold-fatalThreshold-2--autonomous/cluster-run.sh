#!/usr/bin/env bash
# Cluster tier (B3) runner, executed ON the node (pc99). All data under $R. Subcommands:
#   setup                       copy the distribution and conf into $R, compile SlowReader
#   start <F>                   write F into hbase-site.xml, start ZK, master, RS (hbase-daemon.sh)
#   load                        create 't1' (DisabledRegionSplitPolicy), load 64 x 1 MiB, flush
#   arm <label> <F> <W> <hold>  one arm: warm-up, idle baseline, reader W, SIGSTOP for <hold> s, kill -9
#   stop                        stop RS, master, ZK; wait for the JVM pids themselves
# Times: every marker line carries epoch seconds (date +%s.%N), timezone-free.
set -uo pipefail
R=/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
H=$R/hbase
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
JCMD=$JAVA_HOME/bin/jcmd
IPC='http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'
ts() { date +%s.%N; }
log() { echo "[$(ts)] $*"; }

write_site() {  # $1 = F
  cat > $R/conf/hbase-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$R/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$R/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$R/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$R/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.server.allocator.pool.enabled</name><value>false</value></property>
  <property><name>hfile.block.cache.size</name><value>0.2</value></property>
  <property><name>hbase.netty.rpcserver.allocator</name><value>${ALLOC:-unpooled}</value></property>
  <property><name>hbase.server.netty.writable.watermark.fatal</name><value>$1</value></property>
</configuration>
EOF
}

write_env() {
  cat > $R/conf/hbase-env.sh <<EOF
export JAVA_HOME=$JAVA_HOME
export HBASE_HEAPSIZE=2G
export HBASE_LOG_DIR=$R/logs
export HBASE_PID_DIR=$R/pids
export HBASE_MANAGES_ZK=true
# A3: HBASE_OPTS set explicitly (bin/hbase adds CMS only when it is unset), so the RS G1 flag does not conflict
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="-XX:NativeMemoryTracking=summary -Xloggc:$R/logs/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
EOF
}

rspid() { cat $R/pids/hbase-$USER-regionserver.pid 2>/dev/null; }

case ${1:?cmd} in
setup)
  mkdir -p $R/logs $R/pids $R/tmp $R/client $R/arms
  [ -d $H ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $H
  [ -d $R/conf ] || cp -r $H/conf $R/conf
  write_env; write_site 0
  $H/bin/hbase version 2>&1 | head -1
  cp $R/harness/SlowReader.java $R/client/
  ( cd $R/client && javac -cp "$($H/bin/hbase classpath)" SlowReader.java ) && ls -la $R/client
  ;;
start)
  F=${2:?F}; write_site $F
  log "START F=$F"; grep -A0 watermark $R/conf/hbase-site.xml
  for d in zookeeper master regionserver; do $H/bin/hbase-daemon.sh start $d; done
  for i in $(seq 1 120); do
    if curl -s "$IPC" | grep -q '"numOpenConnections"' && \
       grep -q 'Master has completed initialization' $R/logs/hbase-$USER-master-*.log 2>/dev/null; then
      log "UP after ${i}s rspid=$(rspid)"; break; fi
    sleep 1
  done
  ps -o pid,args -p $(rspid) | tr ' ' '\n' | grep -E 'Xmx|G1|NativeMemory|loggc' | tr '\n' ' '; echo
  ;;
load)
  printf "create 't1', {NAME => 'f'}, {SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}\n" \
    > $R/client/create.rb
  $H/bin/hbase shell -n $R/client/create.rb 2>&1 | tail -3
  ( cd $R/client && java -Xmx1g -cp "$($H/bin/hbase classpath):." SlowReader load ) 2>&1 | grep -v DEBUG | tail -3
  printf "flush 't1'\n" > $R/client/flush.rb
  $H/bin/hbase shell -n $R/client/flush.rb 2>&1 | tail -2
  sleep 5; ls -la $R/root/data/default/t1/*/f/
  ;;
arm)
  L=${2:?label}; F=${3:?F}; W=${4:?W}; HOLD=${5:?hold}
  A=$R/arms/$L; mkdir -p $A; P=$(rspid)
  {
  log "ARM $L F=$F W=$W HOLD=$HOLD rspid=$P"
  grep -c 'exceeds fatal threshold' $R/logs/hbase-$USER-regionserver-*.log | sed 's/^/WARNLINES_BEFORE /'
  # discarded warm-up arm: same workload, W=8, 10 s, then the client exits (connection closed)
  ( cd $R/client && java -Xmx1g -cp "$($H/bin/hbase classpath):." SlowReader read 8 10 ) > $A/warmup.out 2>&1
  log "WARMUP done: $(grep -E '^DONE' $A/warmup.out)"
  sleep 12   # JMX cache (10 s)
  $JCMD $P GC.run >/dev/null; $JCMD $P GC.run >/dev/null
  for k in 1 2; do
    echo "HISTO idle$k $(ts)"; $JCMD $P GC.class_histogram | awk '$4=="[B" || $1=="Total"'
  done
  echo "NMT idle $(ts)"; $JCMD $P VM.native_memory summary | grep -A1 -E '^- +Internal'
  echo "JMX idle $(ts)"; curl -s "$IPC" | grep -E '"(nettyDirectMemoryUsage|nettyMaxPendingOutboundBytes|nettyTotalPendingOutboundBytes|maxOutboundBytesExceeded|numOpenConnections)"'
  } > $A/arm.log 2>&1
  # 1-s JMX poller
  ( while [ ! -e $A/stop-poll ]; do
      echo "T $(ts) $(curl -s --max-time 2 "$IPC" | grep -E '"(nettyDirectMemoryUsage|nettyMaxPendingOutboundBytes|nettyTotalPendingOutboundBytes|maxOutboundBytesExceeded|numOpenConnections)"' | tr -d ' \n')"
      sleep 1; done ) > $A/jmx.txt 2>&1 &
  POLL=$!
  ( cd $R/client && exec java -Xmx1g -cp "$($H/bin/hbase classpath):." SlowReader read $W ) > $A/reader.out 2>&1 &
  CP=$!
  {
  log "READER started pid=$CP"
  sleep 20
  log "STOP sent"; kill -STOP $CP
  for k in 20 30 40 50; do
    if [ $k = 20 ]; then sleep 20; else sleep 10; fi   # D1 (2026-12-08): first reading at STOP+20 s, as A4 says
    echo "HISTO stop+$k $(ts)"; $JCMD $P GC.class_histogram | awk '$4=="[B" || $1=="Total"'
    echo "NMT stop+$k $(ts)"; $JCMD $P VM.native_memory summary | grep -A1 -E '^- +Internal'
  done
  sleep $((HOLD - 50))
  log "KILL sent"; kill -9 $CP; wait $CP 2>/dev/null
  sleep 20
  $JCMD $P GC.run >/dev/null
  echo "HISTO post $(ts)"; $JCMD $P GC.class_histogram | awk '$4=="[B" || $1=="Total"'
  echo "NMT post $(ts)"; $JCMD $P VM.native_memory summary | grep -A1 -E '^- +Internal'
  sleep 2
  touch $A/stop-poll; wait $POLL
  log "ARM END"
  grep -c 'exceeds fatal threshold' $R/logs/hbase-$USER-regionserver-*.log | sed 's/^/WARNLINES_AFTER /'
  B=$(awk '/^WARNLINES_BEFORE/{print $2}' $A/arm.log); N=$(grep -c 'exceeds fatal threshold' $R/logs/hbase-$USER-regionserver-*.log)
  grep 'exceeds fatal threshold' $R/logs/hbase-$USER-regionserver-*.log | tail -n +$((B + 1)) | sed 's/^/WARN /'
  } >> $A/arm.log 2>&1
  ;;
stop)
  P=$(rspid); M=$(cat $R/pids/hbase-$USER-master.pid 2>/dev/null); Z=$(cat $R/pids/hbase-$USER-zookeeper.pid 2>/dev/null)
  log "STOP rs=$P master=$M zk=$Z"
  $H/bin/hbase master stop --shutDownCluster 2>&1 | tail -2
  for p in $P $M; do for i in $(seq 1 90); do kill -0 $p 2>/dev/null || break; sleep 1; done; done
  $H/bin/hbase-daemon.sh stop zookeeper
  for p in $Z; do for i in $(seq 1 30); do kill -0 $p 2>/dev/null || break; sleep 1; done; done
  for p in $P $M $Z; do kill -0 $p 2>/dev/null && { log "still alive $p, kill -9"; kill -9 $p; }; done
  ps -eo user,pid,comm | awk '$3=="java"'
  ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' || echo "no HBase ports"
  ;;
esac
