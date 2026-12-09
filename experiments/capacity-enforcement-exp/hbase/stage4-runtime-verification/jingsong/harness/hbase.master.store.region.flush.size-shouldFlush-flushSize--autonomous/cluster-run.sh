#!/usr/bin/env bash
# Cluster tier (B3 as amended A6-A9, 2026-12-08), order 57, hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous.
# Runs ON the node (pc91). Usage: cluster-run.sh <phase> <arm-label> <F bytes> <alters>
#   phase = instcheck | main (output under $R/cluster/<phase>/<arm-label>/)
# One boot per arm, from empty data dirs: pseudo-distributed (ZooKeeper, HMaster, HRegionServer as separate JVMs,
# started with hbase-daemon.sh), local filesystem, non-default ports 21891/16100/16110/16120/16130.
# Steps: conf -> start -> wait 'Master has completed initialization' -> Constructor line check -> create.rb (tables +
# discarded warm-up) -> live-heap baseline B -> sampler (2 s) -> alter.rb (N alters) -> stop sampler -> live-heap E1
# -> flushstore.rb (forced master-store flush) -> live-heap E2 -> listings -> stop master+RS, ZK -> wait for the JVMs
# -> leftovers -> extract log lines.
set -uo pipefail
PHASE=${1:?phase}; ARM=${2:?arm}; F=${3:?F}; NALT=${4:?alters}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.master.store.region.flush.size-shouldFlush-flushSize-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
A=$R/cluster/$PHASE/$ARM
[ -e "$A" ] && { echo "$A exists"; exit 2; }
mkdir -p "$A"/{conf,logs,pids,tmp,zk}
exec > >(tee -a "$A/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE $ARM F=$F alters=$NALT start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o57 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o57"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); if [ -n "$J" ]; then echo "java of $USER running before start"; ps -u "$USER" -o pid,cmd; exit 3; fi
[ -x "$HB/bin/hbase" ] || { cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB" || exit 3; }
cp "$HB"/conf/* "$A/conf/"
cat > "$A/conf/hbase-site.xml" <<EOF
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$A/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$A/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$A/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$A/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>21891</value></property>
  <property><name>hbase.master.port</name><value>16100</value></property>
  <property><name>hbase.master.info.port</name><value>16110</value></property>
  <property><name>hbase.regionserver.port</name><value>16120</value></property>
  <property><name>hbase.regionserver.info.port</name><value>16130</value></property>
  <!-- the knob -->
  <property><name>hbase.master.store.region.flush.size</name><value>$F</value></property>
  <!-- held fixed (B3b): only the size disjunct may fire -->
  <property><name>hbase.master.store.region.flush.per.changes</name><value>1000000</value></property>
  <property><name>hbase.master.store.region.flush.interval.ms</name><value>3600000</value></property>
  <property><name>hbase.master.store.region.maxwals</name><value>1000</value></property>
  <property><name>hbase.master.store.region.compact.min</name><value>100000</value></property>
  <property><name>hbase.master.store.region.walroll.period.ms</name><value>3600000</value></property>
  <!-- A7: completed procedures stay in memory for the whole arm (no eviction inside the window) -->
  <property><name>hbase.procedure.cleaner.evict.ttl</name><value>3600000</value></property>
  <property><name>hbase.procedure.cleaner.acked.evict.ttl</name><value>3600000</value></property>
</configuration>
EOF
export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids HBASE_HEAPSIZE=1g HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_MASTER_OPTS="-Xms1g -Xmx1g -XX:NativeMemoryTracking=summary -Xloggc:$A/logs/master-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
echo "HBASE_OPTS=$HBASE_OPTS"; echo "HBASE_MASTER_OPTS=$HBASE_MASTER_OPTS"; echo "HBASE_HEAPSIZE=$HBASE_HEAPSIZE"
grep -A0 'flush.size\|per.changes\|interval.ms\|maxwals\|compact.min\|walroll\|evict' "$A/conf/hbase-site.xml"
ss -ltn | grep -E ':(21891|16100|16110|16120|16130)\b' && { echo "port busy"; exit 3; }
for d in zookeeper master regionserver; do "$HB/bin/hbase-daemon.sh" --config "$A/conf" start $d; sleep 2; done
ML=$(ls "$A"/logs/hbase-*-master-*.log)
python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 240 || { echo "master not ready"; }
MPID=$(cat "$A"/pids/hbase-*-master.pid); RPID=$(cat "$A"/pids/hbase-*-regionserver.pid); ZPID=$(cat "$A"/pids/hbase-*-zookeeper.pid)
echo "pids master=$MPID rs=$RPID zk=$ZPID"
ps -o pid,args -p "$MPID" | tr ' ' '\n' | grep -E '^-X|UseG1|UseConcMark' | sort -u
grep -E 'Constructor flushSize=|Injected flushSize=' "$ML"
grep -q "Constructor flushSize=$F," "$ML" && echo "KNOB-OK flushSize=$F" || echo "KNOB-MISMATCH"
shellrun() { local f=$1; shift; echo "--- shell $f start epoch $(date +%s.%N)"; env "$@" "$HB/bin/hbase" --config "$A/conf" shell -n "$H/$f" > "$A/shell-${f%.rb}.out" 2>&1; local rc=$?; echo "--- shell $f end epoch $(date +%s.%N) rc=$rc"; grep -E 'DONE|BEGIN|END|ERROR' "$A/shell-${f%.rb}.out" | grep -v '^ALTER-DONE' | head -20; return $rc; }
shellrun create.rb || echo "create rc!=0"
sleep 5
echo "--- baseline B epoch $(date +%s.%N)"
python3 "$LIB/jvm.py" live-heap "$MPID" --classes org.apache.hadoop.hbase.KeyValue > "$A/heap-B.json"; cat "$A/heap-B.json" | tr -d '\n '; echo
rm -f "$A/sampler.stop"
setsid python3 "$H/sampler.py" "$MPID" "$A/samples.jsonl" "$A/sampler.stop" 2 > "$A/sampler.err" 2>&1 < /dev/null &
SPID=$!; echo "sampler pid $SPID"
shellrun alter.rb O57_ALTERS="$NALT" || echo "alter rc!=0"
touch "$A/sampler.stop"
python3 "$LIB/jvm.py" wait-exit "$SPID" --timeout 60 >/dev/null 2>&1 || true
while kill -0 "$SPID" 2>/dev/null; do sleep 1; done
echo "sampler stopped; samples $(wc -l < "$A/samples.jsonl") errors $(grep -c error "$A/samples.jsonl")"
sleep 10
echo "--- E1 epoch $(date +%s.%N)"
python3 "$LIB/jvm.py" live-heap "$MPID" --classes org.apache.hadoop.hbase.KeyValue > "$A/heap-E1.json"; cat "$A/heap-E1.json" | tr -d '\n '; echo
shellrun flushstore.rb || echo "flushstore rc!=0"
sleep 3
echo "--- E2 epoch $(date +%s.%N)"
python3 "$LIB/jvm.py" live-heap "$MPID" --classes org.apache.hadoop.hbase.KeyValue > "$A/heap-E2.json"; cat "$A/heap-E2.json" | tr -d '\n '; echo
ENC=$(ls "$A/root/MasterData/data/master/store/" | grep -v '^\.' | head -1); echo "master region enc=$ENC"
for cf in info proc rs state; do echo "store $cf: $(ls "$A/root/MasterData/data/master/store/$ENC/$cf" 2>/dev/null | wc -l) files"; done
ls -l "$A/root/MasterData/data/master/store/$ENC/proc/" > "$A/proc-hfiles.txt" 2>&1
ls -l "$A/wal/MasterData/WALs/"* > "$A/master-wals.txt" 2>&1; du -sb "$A/wal/MasterData/WALs" "$A/wal/MasterData/oldWALs" "$A/root/archive" 2>/dev/null
echo "--- stop epoch $(date +%s.%N)"
"$HB/bin/hbase" --config "$A/conf" master stop --shutDownCluster > "$A/stop-master.out" 2>&1; echo "master stop rc=$?"
python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 180; python3 "$LIB/jvm.py" wait-exit "$RPID" --timeout 180
"$HB/bin/hbase-daemon.sh" --config "$A/conf" stop zookeeper
python3 "$LIB/jvm.py" wait-exit "$ZPID" --timeout 120
for p in $MPID $RPID $ZPID; do kill -0 $p 2>/dev/null && { echo "kill -9 leftover $p"; kill -9 $p; }; done
python3 "$LIB/jvm.py" leftovers --ports 21891,16100,16110,16120,16130 --ignore "cluster-run.sh|chain.sh|tee -a" > "$A/leftovers.json" 2>&1; echo "leftovers rc=$? (0 = clean apart from this script)"
grep -nE "Constructor flushSize=|Injected flushSize=|Flushing $ENC|Finished flush of .* for $ENC|Force flush master local region|Region is too busy|is too busy\.\.\. retry|ABORTING|aborting|Failed to flush master local region" "$ML" > "$A/flush-lines.txt"
echo "flush lines $(wc -l < "$A/flush-lines.txt"); too-busy $(grep -c 'too busy' "$A/flush-lines.txt"); abort $(grep -ci 'abort' "$A/flush-lines.txt")"
echo "=== cluster-run.sh $PHASE $ARM end $(date '+%F %T %Z') epoch $(date +%s)"
