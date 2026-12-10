#!/usr/bin/env bash
# Cluster tier (B3 as amended, 2026-12-10), order 75,
# hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous.
# Runs ON the node (pc99). Usage: cluster-run.sh <phase> <arm> <duration-s>
#   phase = instcheck | main (output under $R/cluster/<phase>/<arm>/)
#   arm   = m2 | m4 | m8 | pc (MEMSTORE_FLUSHSIZE 4 MiB, m = 4) | ns (no-stall, m = 2)
# One fresh pseudo-distributed HBase per arm (ZooKeeper, HMaster, HRegionServer: three JVMs, hbase-daemon.sh, A5),
# local filesystem, default ports. HBASE_HEAPSIZE=1G, HBASE_OPTS=-XX:+UseG1GC (A5), RegionServer -Xms2g -Xmx2g.
# Steps per arm (B3e as amended): start -> create blk + wu -> warm-up (A7: writer on wu, 1500 puts, flush wu) ->
# seed blk twice (100 puts + flush, as filed) -> store files -> baseline live heap x2 (A8) -> sampler (5 s) ->
# writer (DURATION) -> plateau readings timed from FIRSTBUSY (+30 s live heap, +60 s live heap, +70 s region /jmx;
# ns arm: from the writer START, +90/+120/+130 s) -> writer end -> final readings -> drop blk -> stop -> leftovers.
set -uo pipefail
PHASE=${1:?phase}; ARM=${2:?arm}; DUR=${3:?duration}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
JCMD=$JAVA_HOME/bin/jcmd
A=$R/cluster/$PHASE/$ARM
[ -e "$A" ] && { echo "$A exists"; exit 2; }
mkdir -p "$A"/{conf,logs,pids,tmp,zk,root,wal,readings}
exec > >(tee -a "$A/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE $ARM DUR=$DUR start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o75 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o75"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); if [ -n "$J" ]; then echo "java of $USER running before start"; ps -u "$USER" -o pid,cmd; exit 3; fi
ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' && { echo "port busy"; exit 3; }
[ -x "$HB/bin/hbase" ] || { cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$HB" || exit 3; }
cp "$HB"/conf/* "$A/conf/"
case $ARM in
  m2) MULT=2; FS=8388608; STALL=1 ;;
  m4) MULT=4; FS=8388608; STALL=1 ;;
  m8) MULT=8; FS=8388608; STALL=1 ;;
  pc) MULT=4; FS=4194304; STALL=1 ;;
  ns) MULT=2; FS=8388608; STALL=0 ;;
  *) echo "bad arm"; exit 2 ;;
esac
STALLXML=""
if [ "$STALL" = 1 ]; then
  STALLXML="  <!-- stall memstore flushes so the memstore climbs from F to F*m (A4) -->
  <property><name>hbase.hstore.blockingStoreFiles</name><value>1</value></property>
  <property><name>hbase.hstore.blockingWaitTime</name><value>900000</value></property>
  <property><name>hbase.regionserver.compaction.enabled</name><value>false</value></property>"
fi
cat > "$A/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <!-- B3a as filed, literal paths for <RUN> -->
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$A/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$A/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$A/tmp</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$A/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <!-- knob (B3b) -->
  <property><name>hbase.hregion.memstore.block.multiplier</name><value>$MULT</value></property>
$STALLXML
</configuration>
XML
export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids HBASE_HEAPSIZE=1G HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"
echo "arm=$ARM MULT=$MULT FS=$FS STALL=$STALL B=$((MULT*FS))"
grep -E '<name>' "$A/conf/hbase-site.xml"
for d in zookeeper master regionserver; do "$HB/bin/hbase-daemon.sh" --config "$A/conf" start $d; sleep 2; done
for i in $(seq 1 60); do ls "$A"/logs/hbase-*-master-*.log >/dev/null 2>&1 && ls "$A"/logs/hbase-*-regionserver-*.log >/dev/null 2>&1 && break; sleep 1; done
ML=$(ls "$A"/logs/hbase-*-master-*.log); RL=$(ls "$A"/logs/hbase-*-regionserver-*.log)
python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 300 || echo "master not ready"
ZPID=$(cat "$A"/pids/hbase-*-zookeeper.pid); MPID=$(cat "$A"/pids/hbase-*-master.pid); RPID=$(cat "$A"/pids/hbase-*-regionserver.pid)
echo "pids zk=$ZPID master=$MPID rs=$RPID"
ps -o args= -p "$RPID" | tr ' ' '\n' | grep -E '^-Xm|UseParallel|UseConcMark|UseG1|block' | sort | uniq -c
mark() { echo "MARK $1 $(date +%s.%N)" | tee -a "$A/marks.txt"; }
SH() { "$HB/bin/hbase" --config "$A/conf" shell -n "$1" > "$A/shell-$2.out" 2>&1; local rc=$?; echo "--- shell $2 rc=$rc epoch $(date +%s.%N)"; grep -E 'DONE|ERROR|FILES|START|RESULT|FIRSTBUSY|OTHER' "$A/shell-$2.out" | head -8; }
mark started
cat > "$A/ddl-create.rb" <<RB
puts status
create 'blk', {NAME => 'f', VERSIONS => 1}, MEMSTORE_FLUSHSIZE => '$FS', SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'
create 'wu', {NAME => 'f', VERSIONS => 1}, SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'
describe 'blk'
puts "CREATE-DONE"
exit
RB
SH "$A/ddl-create.rb" create
mark created
# warm-up arm (A7), discarded: the same writer, 1500 puts into table wu, then flush wu
TABLE=wu MAXPUTS=1500 DURATION=120 PREFIX=wu SH "$H/writer.rb" warmup
printf "flush 'wu'\nputs 'WUFLUSH-DONE'\nexit\n" > "$A/ddl-wuflush.rb"; SH "$A/ddl-wuflush.rb" wuflush
mark warmed
# seeding as filed (B3c): two rounds of 100 small puts + flush -> 2 store files
cat > "$A/ddl-seed.rb" <<'RB'
for r in 1..2
  for i in 0..99; put 'blk', "seed#{i}", 'f:q', 'x'; end
  flush 'blk'
  sleep 3
end
puts "SEED-DONE"
exit
RB
SH "$A/ddl-seed.rb" seed
sleep 5
NF=$(ls "$A"/root/data/default/blk/*/f/ 2>/dev/null | wc -l)
echo "FILES blk store files after seeding: $NF" | tee "$A/readings/storefiles-after-seed.txt"
ls -la "$A"/root/data/default/blk/*/f/ >> "$A/readings/storefiles-after-seed.txt" 2>&1
mark seeded
python3 "$LIB/jvm.py" jmx "$RPID" java.lang:type=Memory HeapMemoryUsage > "$A/readings/jmx-agent-start.json" 2>&1   # starts the local agent before any baseline
python3 "$LIB/jvm.py" http-jmx http://localhost:16030/jmx 'Hadoop:service=HBase,name=RegionServer,sub=Regions' > "$A/readings/jmx-regions-pre.json" 2>&1
python3 "$LIB/jvm.py" live-heap "$RPID" > "$A/readings/heap-base1.json" 2>&1; echo "base1 rc=$?"; mark base1
sleep 10
python3 "$LIB/jvm.py" live-heap "$RPID" > "$A/readings/heap-base2.json" 2>&1; echo "base2 rc=$?"; mark base2
# sampler (B3d): every 5 s, Server JMX + du (context only)
( while :; do
    echo "SAMPLE $(date +%s.%N)"
    python3 "$LIB/jvm.py" http-jmx http://localhost:16030/jmx 'Hadoop:service=HBase,name=RegionServer,sub=Server' 2>&1 \
      | grep -E '"(memStoreHeapSize|memStoreOffHeapSize|memStoreSize|blockedRequestCount)"' | tr -d ' \n'; echo
    du -sb "$A/wal" "$A/root" 2>/dev/null | tr '\n' ' '; echo
    sleep 5
  done ) > "$A/readings/sampler.txt" 2>&1 &
SPID=$!
echo "sampler pid $SPID"
WOUT=$A/shell-writer.out
mark writer-start
TABLE=blk DURATION=$DUR "$HB/bin/hbase" --config "$A/conf" shell -n "$H/writer.rb" > "$WOUT" 2>&1 &
WPID=$!
echo "writer pid $WPID"
for i in $(seq 1 120); do grep -q '^START ' "$WOUT" && break; sleep 1; done
WSTART=$(awk '/^START /{for(i=1;i<=NF;i++) if($i ~ /^epoch=/){sub("epoch=","",$i); print $i}}' "$WOUT" | head -1)
echo "writer START epoch $WSTART"
T0=""
if [ "$STALL" = 1 ]; then
  while kill -0 "$WPID" 2>/dev/null; do grep -q '^FIRSTBUSY ' "$WOUT" && break; sleep 1; done
  T0=$(awk '/^FIRSTBUSY /{for(i=1;i<=NF;i++) if($i ~ /^epoch=/){sub("epoch=","",$i); print $i}}' "$WOUT" | head -1)
  echo "FIRSTBUSY epoch ${T0:-none}: $(grep '^FIRSTBUSY ' "$WOUT")"
  O1=30; O2=60; O3=70
else
  T0=$WSTART; O1=90; O2=120; O3=130
fi
mark t0
at() { python3 -c "import time,sys; d=float(sys.argv[1])-time.time(); time.sleep(d if d>0 else 0)" "$1"; }
if [ -n "$T0" ]; then
  at "$(python3 -c "print($T0+$O1)")"; mark p1; python3 "$LIB/jvm.py" live-heap "$RPID" > "$A/readings/heap-p1.json" 2>&1; echo "p1 rc=$?"
  at "$(python3 -c "print($T0+$O2)")"; mark p2; python3 "$LIB/jvm.py" live-heap "$RPID" > "$A/readings/heap-p2.json" 2>&1; echo "p2 rc=$?"
  at "$(python3 -c "print($T0+$O3)")"; mark p3; python3 "$LIB/jvm.py" http-jmx http://localhost:16030/jmx 'Hadoop:service=HBase,name=RegionServer,sub=Regions' > "$A/readings/jmx-regions-plateau.json" 2>&1; echo "p3 rc=$?"
  ls -la "$A"/root/data/default/blk/*/f/ > "$A/readings/storefiles-plateau.txt" 2>&1
else
  echo "NO FIRSTBUSY before the writer ended: plateau readings not taken"
fi
wait "$WPID"; echo "writer rc=$? $(grep '^RESULT' "$WOUT")"
mark writer-end
sleep 6
python3 "$LIB/jvm.py" http-jmx http://localhost:16030/jmx 'Hadoop:service=HBase,name=RegionServer,sub=Server' > "$A/readings/jmx-server-final.json" 2>&1
kill "$SPID" 2>/dev/null; wait "$SPID" 2>/dev/null
ls -la "$A"/root/data/default/blk/*/f/ > "$A/readings/storefiles-end.txt" 2>&1
printf "disable 'blk'\ndrop 'blk'\nputs 'DROP-DONE'\nexit\n" > "$A/ddl-drop.rb"; SH "$A/ddl-drop.rb" drop
mark dropped
echo "--- stop epoch $(date +%s.%N)"
"$HB/bin/hbase" --config "$A/conf" master stop --shutDownCluster > "$A/stop-master.out" 2>&1; echo "master stop rc=$?"
python3 "$LIB/jvm.py" wait-exit "$RPID" --timeout 180; python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 180
"$HB/bin/hbase-daemon.sh" --config "$A/conf" stop zookeeper; python3 "$LIB/jvm.py" wait-exit "$ZPID" --timeout 120
for p in "$RPID" "$MPID" "$ZPID"; do kill -0 "$p" 2>/dev/null && { echo "kill leftover $p"; kill "$p"; sleep 10; kill -0 "$p" 2>/dev/null && kill -9 "$p"; }; done
sleep 3
python3 "$LIB/jvm.py" leftovers --ports 2181,16000,16010,16020,16030 --ignore "cluster-run.sh|chain.sh|tee -a" > "$A/readings/leftovers.json" 2>&1; echo "leftovers rc=$? (0 = clean apart from this script)"
grep -E 'too many store files|Region is too busy|Blocking updates|Finished flush of|Flush requested|Waited .* on a compaction' "$RL" > "$A/readings/rs-key-lines.txt"
for k in 'too many store files' 'Region is too busy' 'Blocking updates' 'Finished flush of'; do echo "$k: $(grep -c "$k" "$RL")"; done | tee "$A/readings/rs-key-counts.txt"
echo "=== cluster-run.sh $PHASE $ARM end $(date '+%F %T %Z') epoch $(date +%s)"
