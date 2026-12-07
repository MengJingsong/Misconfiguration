#!/usr/bin/env bash
# Stage-4 cluster tier (B3, amendments A5-A7) for MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous. Runs ON pc72.
# Usage: run-cluster.sh <run-dir> <harness-dir>
# NameNode only, JDK 11, ports 19000/19870/19868. Logs every command to <run-dir>/cluster/run-cluster.log.
# Stops at the first failed check; always stops the NameNode and restores the original jar on exit.
set -euo pipefail
R=${1:?run dir}; H=${2:?harness dir}
RUN=$R/cluster; mkdir -p "$RUN"; LOG=$RUN/run-cluster.log
exec > >(tee -a "$LOG") 2>&1
step() { echo; echo "=== $(date -Is) STEP: $*"; }
run() { echo "+ $*"; "$@"; }
BASE=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
MUTJAR=$R/hadoop-hdfs-3.4.2-MUTATED-MAX_BLOCKS-1048576.jar
export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64
export HADOOP_HOME=$RUN/hadoop HADOOP_CONF_DIR=$RUN/conf HADOOP_LOG_DIR=$RUN/logs HADOOP_PID_DIR=$RUN/pids
export PATH=$JAVA_HOME/bin:$HADOOP_HOME/bin:$PATH
JAR=$HADOOP_HOME/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar
PAT='invalid number of blocks|Java heap space|OutOfMemoryError|Unexpected block size|EOFException|Error replaying edit log|Exiting with status|got unexpected exception'
nnprocs() { ps -u "$(id -un)" -o pid=,args= | awk '/proc_namenode/ && !/awk/' || true; }
cleanup() {
  echo "=== $(date -Is) cleanup"
  hdfs --daemon stop namenode 2>/dev/null || true
  sleep 2
  if [ -f "$JAR.orig" ]; then cp -f "$JAR.orig" "$JAR"; echo "restored original jar"; fi
  echo "NameNode processes left: [$(nnprocs)]"
}
trap cleanup EXIT

step "environment"
run hostname; run uname -r; run java -version
for p in 19000 19870 19868; do if ss -ltn | awk '{print $4}' | grep -qE "[:.]$p\$"; then echo "port $p busy"; exit 1; fi; done
echo "ports 19000 19870 19868 free"
[ -z "$(nnprocs)" ] || { echo "a NameNode is already running"; exit 1; }

step "B3a (A5) distribution copy and configuration"
[ -e "$HADOOP_HOME" ] || run cp -a "$BASE" "$HADOOP_HOME"
run hadoop version | head -1
rm -rf "$RUN/conf"; run cp -r "$HADOOP_HOME/etc/hadoop" "$RUN/conf"
mkdir -p "$RUN"/{logs,pids,jfr,name,tmp,out}
cat > "$RUN/conf/core-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>fs.defaultFS</name><value>hdfs://localhost:19000</value></property>
  <property><name>hadoop.tmp.dir</name><value>$RUN/tmp</value></property>
  <property><name>hadoop.security.authentication</name><value>simple</value></property>
</configuration>
XML
cat > "$RUN/conf/hdfs-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>dfs.namenode.name.dir</name><value>file://$RUN/name</value></property>
  <property><name>dfs.replication</name><value>1</value></property>
  <property><name>dfs.namenode.http-address</name><value>localhost:19870</value></property>
  <property><name>dfs.namenode.secondary.http-address</name><value>localhost:19868</value></property>
</configuration>
XML
cat >> "$RUN/conf/hadoop-env.sh" <<ENV

# stage-4 o35 (A5)
export JAVA_HOME=$JAVA_HOME
export HADOOP_LOG_DIR=$RUN/logs
export HADOOP_PID_DIR=$RUN/pids
ENV
run cat "$RUN/conf/core-site.xml" "$RUN/conf/hdfs-site.xml"; run tail -5 "$RUN/conf/hadoop-env.sh"
grep -nE '^[^#]*(HDFS_NAMENODE_OPTS|HADOOP_HEAPSIZE)' "$RUN/conf/hadoop-env.sh" || echo "hadoop-env.sh sets no NN opts/heap"
run sha256sum "$JAR"

setopts() {  # TAG HEAP
  export HDFS_NAMENODE_OPTS="-Xms64m -Xmx$2 -XX:+PrintCommandLineFlags -Xlog:gc*:file=$RUN/logs/nn-gc-$1.log -XX:StartFlightRecording=filename=$RUN/jfr/nn-$1.jfr,settings=profile,dumponexit=true"
  echo "HDFS_NAMENODE_OPTS=$HDFS_NAMENODE_OPTS"
}
nnlog() { ls "$RUN"/logs/hadoop-*-namenode-*.log 2>/dev/null | head -1; }

step "B3e.2 format"
hdfs namenode -format -nonInteractive > "$RUN/out/format.log" 2>&1; tail -3 "$RUN/out/format.log"

step "B3e.3-5 setup: start, mkdir, touchz, rollEdits (A8), stop"
setopts setup 1g
hdfs --daemon start namenode
run hdfs dfsadmin -safemode wait
run hdfs dfs -mkdir /s4
run hdfs dfs -touchz /s4/f
run hdfs dfs -ls /s4
run hdfs dfsadmin -rollEdits   # A8: finalize the segment holding OP_CLOSE
run hdfs --daemon stop namenode
sleep 3; [ -z "$(nnprocs)" ] || { echo "NameNode left after setup"; exit 1; }
mv "$(nnlog)" "$RUN/logs/nn-setup.log"; mv "$RUN"/logs/hadoop-*-namenode-*.out "$RUN/logs/nn-setup.out"

step "B3e.6-7 pristine copy and oev"
run cp -a "$RUN/name" "$RUN/name.pristine"
run ls -la "$RUN/name/current"
SEG=$(ls "$RUN"/name/current/edits_0* | grep -v inprogress | tail -1); SEGN=$(basename "$SEG"); echo "SEG=$SEGN"
run hdfs oev -i "$SEG" -o "$RUN/out/pristine.xml"
grep -c '<OPCODE>OP_CLOSE</OPCODE>' "$RUN/out/pristine.xml"
grep -q '<PATH>/s4/f</PATH>' "$RUN/out/pristine.xml" || { echo "/s4/f not in $SEGN"; exit 1; }
if grep -q '<BLOCK>' "$RUN/out/pristine.xml"; then echo "unexpected BLOCK in pristine"; exit 1; fi
grep -o '<OPCODE>[A-Z_]*</OPCODE>' "$RUN/out/pristine.xml" | tr '\n' ' '; echo
run sha256sum "$SEG"

arm() {  # HEAP N JARTAG
  local HEAP=$1 N=$2 JT=$3 TAG="h$1-n$2$3"
  step "B3e.8 arm TAG=$TAG"
  rm -rf "$RUN/name" && cp -a "$RUN/name.pristine" "$RUN/name"
  if [ "$N" != pristine ]; then
    python3 -I "$H/patch_numblocks.py" "$RUN/name/current/$SEGN" /s4/f "$N" | tee "$RUN/out/patch-$TAG.txt"
    grep -q "numBlocks 0 -> $N\$" "$RUN/out/patch-$TAG.txt" || { echo "patch did not print 0 -> $N"; exit 1; }
    { cmp -l "$RUN/name.pristine/current/$SEGN" "$RUN/name/current/$SEGN" || true; } | wc -l | sed 's/^/bytes differing from pristine: /'
  fi
  setopts "$TAG" "$HEAP"
  hdfs --daemon start namenode || echo "daemon start returned $?"
  local PID; PID=$(cat "$RUN"/pids/hadoop-*-namenode.pid 2>/dev/null || echo none); echo "NN pid $PID"
  local st=timeout
  for i in $(seq 60); do
    if ! kill -0 "$PID" 2>/dev/null; then st=exited; break; fi
    if grep -q 'NameNode RPC up at' "$(nnlog)" 2>/dev/null; then st=rpc-up; break; fi
    sleep 1
  done
  echo "ARM $TAG wait=$st after ${i}s"
  local L; L=$(nnlog)
  grep -E "$PAT" "$L" | tail -8 > "$RUN/out/out-$TAG.txt" || true
  cat "$RUN/out/out-$TAG.txt"
  if [ "$st" = rpc-up ]; then
    for i in $(seq 60); do hdfs dfsadmin -safemode get >/dev/null 2>&1 && break; sleep 1; done
    hdfs dfs -ls /s4 2>&1 | tee "$RUN/out/ls-$TAG.txt"
  fi
  hdfs --daemon stop namenode 2>/dev/null || true
  for i in $(seq 30); do [ -z "$(nnprocs)" ] && break; sleep 1; done
  [ -z "$(nnprocs)" ] || { echo "NameNode left after $TAG"; exit 1; }
  mv "$L" "$RUN/logs/nn-$TAG.log"; mv "$RUN"/logs/hadoop-*-namenode-*.out "$RUN/logs/nn-$TAG.out"
  { grep -oE 'MaxHeapSize=[0-9]+|UseCompressedOops|UseG1GC|UseParallelGC' "$RUN/logs/nn-$TAG.out" || true; } | sort -u | tr '\n' ' ' | sed 's/^/FLAGS /'; echo
  if [ -f "$RUN/jfr/nn-$TAG.jfr" ]; then
    jfr print --json --events jdk.ObjectAllocationOutsideTLAB "$RUN/jfr/nn-$TAG.jfr" > "$RUN/jfr/nn-$TAG.json"
    python3 -I "$H/jfr_blocks.py" "$RUN/jfr/nn-$TAG.json" | tee "$RUN/out/jfr-$TAG.txt"
  else
    echo "JFR no recording file" | tee "$RUN/out/jfr-$TAG.txt"
  fi
  grep -ciE 'humongous' "$RUN/logs/nn-gc-$TAG.log" | sed 's/^/GC humongous lines: /' || true
  echo "SUMMARY $TAG wait=$st outcome=[$(grep -oE 'invalid number of blocks: [0-9]+|got unexpected exception [A-Za-z ]+|Unexpected block size: -?[0-9]+|java.io.EOFException|Exiting with status [0-9]+' "$RUN/logs/nn-$TAG.log" | sort | uniq -c | tr -s ' ' | tr '\n' ';')] jfr=[$(head -1 "$RUN/out/jfr-$TAG.txt")] blockarr=[$(grep -oE '^BLOCKARR size=[0-9]+' "$RUN/out/jfr-$TAG.txt" | tr '\n' ';')]" | tee -a "$RUN/out/readings.txt"
}

for HEAP in 1g 256m; do
  for N in pristine 4194304 67108864 67108865 2147483647; do arm "$HEAP" "$N" ""; done
done

step "B3e.9 (A7) mutated jar"
[ -f "$MUTJAR" ] || { echo "mutated jar missing"; exit 1; }
run cp -a "$JAR" "$JAR.orig"
run cp -f "$MUTJAR" "$JAR"
mkdir -p "$RUN/out/jarcheck"; (cd "$RUN/out/jarcheck" && unzip -o -q "$JAR" 'org/apache/hadoop/hdfs/server/namenode/FSEditLogOp$AddCloseOp.class')
run javap -constants -cp "$RUN/out/jarcheck" 'org.apache.hadoop.hdfs.server.namenode.FSEditLogOp$AddCloseOp' | grep MAX_BLOCKS
for N in pristine 4194304 1048576 1048577; do arm 1g "$N" "-mut"; done
run cp -f "$JAR.orig" "$JAR"; run rm -f "$JAR.orig"
run sha256sum "$JAR"

step "done"
echo "NameNode processes left: [$(nnprocs)]"
trap - EXIT
echo "=== $(date -Is) DONE"
