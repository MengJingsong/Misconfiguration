#!/bin/bash
# Cluster tier (B3) for order 58. Runs ON pc75. Usage:
#   cluster-run.sh setup | load | arm <phase> <name> <S> <read|readpar> <n> | stopall
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
ulimit -n 65536
RUN=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-run1
H="$RUN/hbase"; C="$RUN/conf"; HN="$RUN/harness"
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
export HBASE_CONF_DIR="$C" HBASE_LOG_DIR="$RUN/logs" HBASE_PID_DIR="$RUN/pids"
CMD=${1:?cmd}; shift
mkdir -p "$RUN/cluster"
exec > >(tee -a "$RUN/cluster/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') epoch $(date +%s)] $*"; }
RSLOG="$RUN/logs/hbase-$USER-regionserver-$(hostname).log"
MLOG="$RUN/logs/hbase-$USER-master-$(hostname).log"
CLASSES=org.apache.hadoop.hbase.mob.CachedMobFile,org.apache.hadoop.hbase.io.hfile.HFilePreadReader,org.apache.hadoop.hbase.regionserver.HStoreFile,org.apache.hadoop.hbase.regionserver.StoreFileReader
CP() { echo "$("$H/bin/hbase" classpath):$RUN/client"; }
client() { "$JAVA_HOME/bin/java" -Xmx4g -cp "$CLIENTCP" MobCacheLoad "$@"; }
pidof_d() { cat "$RUN/pids/hbase-$USER-$1.pid" 2>/dev/null; }
set_s() {
  python3 - "$C/hbase-site.xml" "$1" <<'PY'
import sys,re
p,s=sys.argv[1],sys.argv[2]
t=open(p).read()
t=re.sub(r'(<name>hbase.mob.file.cache.size</name>\s*<value>)[^<]*(</value>)', r'\g<1>'+s+r'\g<2>', t)
open(p,'w').write(t)
PY
  log "hbase.mob.file.cache.size set: $(grep 'hbase.mob.file.cache.size<' "$C/hbase-site.xml")"
}
start_cluster() {
  if [ -z "$(pidof_d zookeeper)" ] || ! kill -0 "$(pidof_d zookeeper)" 2>/dev/null; then
    "$H/bin/hbase-daemon.sh" start zookeeper; sleep 3
  fi
  local mlines=0; [ -f "$MLOG" ] && mlines=$(wc -l < "$MLOG")
  "$H/bin/hbase-daemon.sh" start master
  "$H/bin/hbase-daemon.sh" start regionserver
  python3 "$LIB/jvm.py" wait-log "$MLOG" "Master has completed initialization" --timeout 300 >/dev/null || { log "master not ready"; return 1; }
  if [ "${1:-check}" = check ]; then
    for i in $(seq 1 60); do client check && break; sleep 5; done
  else
    python3 "$LIB/jvm.py" ready hbase regionserver --timeout 300 >/dev/null; sleep 10
  fi
  log "cluster up: master $(pidof_d master) rs $(pidof_d regionserver) zk $(pidof_d zookeeper)"
}
stop_cluster() {
  local m r; m=$(pidof_d master); r=$(pidof_d regionserver)
  [ -n "$m$r" ] || return 0
  "$H/bin/hbase" master stop --shutDownCluster
  for p in $m $r; do python3 "$LIB/jvm.py" wait-exit "$p" --timeout 300 >/dev/null; done
  rm -f "$RUN/pids/hbase-$USER-master.pid" "$RUN/pids/hbase-$USER-regionserver.pid"
  log "master/rs stopped ($m $r)"
}
case "$CMD" in
setup)
  log "setup"
  rm -rf "${RUN:?}/hbase" "${RUN:?}/conf"
  cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
  cp -r "$H/conf" "$C"
  mkdir -p "$RUN/logs" "$RUN/pids" "$RUN/tmp" "$RUN/client"
  cat > "$C/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.tmp.dir</name><value>$RUN/tmp</value></property>
  <property><name>hbase.rootdir</name><value>file://$RUN/data/hbase</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$RUN/tmp/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.mob.file.cache.size</name><value>1000</value></property>
  <property><name>hbase.mob.cache.evict.period</name><value>86400</value></property>
  <property><name>hbase.hstore.blockingStoreFiles</name><value>1000</value></property>
  <property><name>hbase.regionserver.metrics.period</name><value>5000</value></property>
</configuration>
XML
  cat >> "$C/hbase-env.sh" <<ENV
# --- order 58 (stage 4) ---
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_HEAPSIZE=1G
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -Xloggc:$RUN/logs/rs-gc-%t.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
export HBASE_MANAGES_ZK=true
ENV
  cp "$HN/MobCacheLoad.java" "$RUN/client/"
  ( cd "$RUN/client" && "$JAVA_HOME/bin/javac" -cp "$("$H/bin/hbase" classpath)" MobCacheLoad.java ) && log "client compiled"
  "$H/bin/hbase" version 2>&1 | head -1
  ;;
load)
  CLIENTCP=$(CP)
  set_s 1000
  if [ -z "$(pidof_d regionserver)" ]; then start_cluster nocheck || exit 1; fi
  client create
  t0=$(date +%s); client load "${1:-100}"; log "load took $(( $(date +%s) - t0 )) s"
  client loadw
  log "MOB files mobt: $(find "$RUN"/data/hbase/mobdir/data/default/mobt -type f ! -name '.*' | wc -l)  mobw: $(find "$RUN"/data/hbase/mobdir/data/default/mobw -type f ! -name '.*' | wc -l)"
  log "store files mobt: $(find "$RUN"/data/hbase/data/default/mobt -path '*/f/*' -type f ! -name '.*' | wc -l)"
  du -sh "$RUN/data/hbase/mobdir" "$RUN/data/hbase/data" "$RUN/data/hbase/WALs" "$RUN/data/hbase/oldWALs" 2>/dev/null
  ;;
arm)
  PH=$1; NAME=$2; S=$3; MODE=$4; N=$5
  CLIENTCP=$(CP)
  O="$RUN/cluster/$PH/$NAME"; rm -rf "${O:?}"; mkdir -p "$O"
  log "ARM $PH/$NAME S=$S mode=$MODE n=$N"
  stop_cluster
  set_s "$S"
  start_cluster || exit 1
  RS=$(pidof_d regionserver)
  grep -E "MobFileCache (disabled|enabled)" "$RSLOG" | tail -1 > "$O/rs-mobcache-startline.txt"
  /usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd "$RS" VM.flags > "$O/rs-vmflags.txt" 2>&1
  cat /proc/$RS/limits | grep -i "open files" >> "$O/rs-vmflags.txt"
  sleep 30
  client warm | tee "$O/client-warm.txt"
  sleep 20
  python3 "$HN/sampler.py" "$RS" "$O/base-sample.tsv" /nonexistent 1.5
  python3 "$LIB/jvm.py" live-heap "$RS" --classes "$CLASSES" > "$O/livheap-base.json"
  L0=$(wc -l < "$RSLOG"); echo "$L0" > "$O/rslog-line0.txt"
  rm -f "$O/stop"
  python3 "$HN/sampler.py" "$RS" "$O/sample.tsv" "$O/stop" 900 &
  SP=$!
  sleep 3
  if [ "$MODE" = read ]; then client read "$N"; else client readpar "$N" 32; fi | tee "$O/client.txt"
  sleep 25
  touch "$O/stop"; wait $SP
  python3 "$HN/sampler.py" "$RS" "$O/end-sample.tsv" /nonexistent 1.5
  python3 "$LIB/jvm.py" live-heap "$RS" --classes "$CLASSES" > "$O/livheap-end.json"
  tail -n +"$((L0 + 1))" "$RSLOG" | grep -E "MobFileCache|ERROR|Exception" > "$O/rslog-window.txt"
  log "ARM $PH/$NAME done; stats lines in window: $(grep -c 'MobFileCache Statistics' "$O/rslog-window.txt")"
  ;;
stopall)
  stop_cluster
  z=$(pidof_d zookeeper); [ -n "$z" ] && { "$H/bin/hbase-daemon.sh" stop zookeeper; python3 "$LIB/jvm.py" wait-exit "$z" --timeout 120 >/dev/null; }
  log "stopall done"; ps -eo user,pid,comm | awk '$3=="java"'
  ;;
esac
