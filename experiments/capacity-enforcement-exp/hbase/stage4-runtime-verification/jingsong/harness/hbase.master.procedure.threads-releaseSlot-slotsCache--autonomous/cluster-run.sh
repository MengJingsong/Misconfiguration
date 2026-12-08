#!/usr/bin/env bash
# Cluster tier (B3 as amended A7-A10) of case o23: standalone HBase 2.6.7 (one HMaster JVM with the in-process
# RegionServer and ZooKeeper), run A (hbase.master.procedure.threads=4, no MasterProcWALs) then run B (=64, after
# mkdir <rootdir>/MasterProcWALs, which forces RegionProcedureStore.tryMigrate). Same workload in both.
# Usage on the node: cluster-run.sh            Output: $RD/cluster/{A,B}/
set -uo pipefail
RD=/mydata/jingsong-s4-hbase/hbase.master.procedure.threads-releaseSlot-slotsCache-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
J8=$JAVA_HOME/bin
H=$RD/hbase; C=$RD/conf
mkdir -p "$RD/cluster"
exec > >(tee -a "$RD/cluster/cluster-run.log") 2>&1
echo "== $(date '+%F %T %Z') cluster-run.sh on $(hostname -s)"
grep -q '^jingsong-hbase-s4 o23 ' /mydata/s4/NODE-LOCK/owner || { echo "node lock not o23"; exit 3; }
echo "which hadoop: $(command -v hadoop || echo none)"
if ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; then echo "PORTS BUSY"; exit 1; fi
[ -d "$H" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
"$H/bin/hbase" version 2>/dev/null | head -1
rm -rf "$C"; cp -r "$H/conf" "$C"
sed -i "s#<value>./tmp</value>#<value>$RD/tmp</value>#" "$C/hbase-site.xml"
python3 - "$C/hbase-site.xml" "$RD" <<'PY'
import sys
f, rd = sys.argv[1], sys.argv[2]
s = open(f).read()
add = f"""  <property><name>hbase.rootdir</name><value>file://{rd}/root</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>{rd}/zk</value></property>
  <property><name>hbase.master.procedure.threads</name><value>KNOB</value></property>
</configuration>"""
open(f, "w").write(s.replace("</configuration>", add))
PY
export HBASE_CONF_DIR=$C HBASE_PID_DIR=$RD/pids HBASE_HEAPSIZE=1G HBASE_MASTER_OPTS="-verbose:class"
DDL=$RD/cluster/ddl.rb
{ for i in $(seq 0 199); do echo "create 't$i','f'"; echo "disable 't$i'"; echo "drop 't$i'"; done; echo "exit"; } > "$DDL"
wait_gone() { for i in $(seq 1 180); do kill -0 "$1" 2>/dev/null || return 0; sleep 1; done; echo "pid $1 still alive"; return 1; }
hist() { # $1 run dir, $2 phase, $3 pid
  local n f; n=$(ls "$1/hist" | wc -l); f=$1/hist/$(printf %03d "$n")-$2.txt
  "$J8/jcmd" "$3" GC.class_histogram > "$f" 2>&1
  awk -v t="$(date +%s)" -v ph="$2" '
    $4=="org.apache.hadoop.hbase.procedure2.util.ByteSlot"{b=$2}
    $4=="org.apache.hadoop.hbase.procedure2.store.wal.WALProcedureStore"{w=$2}
    $4=="org.apache.hadoop.hbase.procedure2.store.region.RegionProcedureStore"{r=$2}
    $1=="Total"{ti=$2; tb=$3}
    END{printf "HIST t=%s phase=%s ByteSlot=%d WALProcedureStore=%d RegionProcedureStore=%d totalInstances=%s totalBytes=%s\n", t, ph, b, w, r, ti, tb}' "$f" >> "$1/hist-summary.txt"
  tail -1 "$1/hist-summary.txt"
  "$J8/jstat" -gcutil "$3" | tail -1 | sed "s/^/JSTAT t=$(date +%s) /" >> "$1/jstat.txt"; }
run() { # $1 name, $2 knob, $3 migrate yes|no
  local D=$RD/cluster/$1; mkdir -p "$D/hist"
  echo "=== run $1: hbase.master.procedure.threads=$2 migrate=$3 $(date '+%F %T %Z')"
  sed -i "s#<name>hbase.master.procedure.threads</name><value>[^<]*</value>#<name>hbase.master.procedure.threads</name><value>$2</value>#" "$C/hbase-site.xml"
  grep -o '<name>hbase.master.procedure.threads</name><value>[^<]*</value>\|<name>hbase.rootdir</name><value>[^<]*</value>' "$C/hbase-site.xml"
  cp "$C/hbase-site.xml" "$D/hbase-site.xml"
  if [ "$3" = yes ]; then mkdir -p "$RD/root/MasterProcWALs"; fi
  echo "MasterProcWALs before start: $(ls -d "$RD/root/MasterProcWALs" 2>/dev/null || echo absent)" | tee "$D/procwals.txt"
  export HBASE_LOG_DIR=$D/logs
  local t0; t0=$(date +%s); "$H/bin/start-hbase.sh"
  local pid; pid=$(cat "$RD/pids/hbase-$USER-master.pid")
  for i in $(seq 1 240); do grep -q 'Master has completed initialization' "$D"/logs/*master*.log 2>/dev/null && break; sleep 1; done
  echo "master pid $pid; initialised after $(( $(date +%s) - t0 )) s"
  ps -o args= -p "$pid" | tr ' ' '\n' | grep -E '^-Xm|^-XX:\+Use.*GC|verbose' | tr '\n' ' '; echo
  echo "MasterProcWALs after init: $(ls -d "$RD/root/MasterProcWALs" 2>/dev/null || echo absent)" | tee -a "$D/procwals.txt"
  sleep 5; hist "$D" startup "$pid"
  touch "$D/sampling"
  ( while [ -e "$D/sampling" ]; do sleep 30; [ -e "$D/sampling" ] && hist "$D" workload "$pid" > /dev/null; done ) &
  local sp=$!
  "$H/bin/hbase" pe --nomapred --rows=10000 randomWrite 4 > "$D/pe.out" 2>&1 &
  local pp=$!
  local d0; d0=$(date +%s)
  "$H/bin/hbase" shell -n "$DDL" > "$D/ddl.out" 2>&1; echo "DDL_EXIT $? after $(( $(date +%s) - d0 )) s" | tee "$D/ddl-exit.txt"
  wait "$pp"; echo "PE_EXIT $?" | tee "$D/pe-exit.txt"
  rm -f "$D/sampling"; wait "$sp"
  hist "$D" final "$pid"
  echo "created tables: $(grep -c '^Created table t' "$D/ddl.out")" | tee -a "$D/ddl-exit.txt"
  grep -E 'Region Procedure Store, number threads|core workers|WALProcedureStore wal directory|Migration of WALProcedureStore|Migrated .* existing procedures|WALProcedureStore max pid|Master has completed initialization' "$D"/logs/*master*.log > "$D/master-lines.txt"
  grep -E '\[Loaded org\.apache\.hadoop\.hbase\.procedure2\.(util\.ByteSlot|store\.wal\.WALProcedureStore|store\.region\.RegionProcedureStore) ' "$D"/logs/*master*.out > "$D/loaded.txt"
  echo "loaded lines: ByteSlot=$(grep -c 'util.ByteSlot ' "$D/loaded.txt") WALProcedureStore=$(grep -c 'wal.WALProcedureStore ' "$D/loaded.txt") RegionProcedureStore=$(grep -c 'region.RegionProcedureStore ' "$D/loaded.txt") (all [Loaded lines: $(grep -c '^\[Loaded' "$D"/logs/*master*.out))" | tee "$D/loaded-counts.txt"
  cat "$D/master-lines.txt"; cat "$D/hist-summary.txt"
  "$H/bin/stop-hbase.sh" > "$D/stop.out" 2>&1
  wait_gone "$pid" || { "$H/bin/hbase-daemon.sh" stop master; wait_gone "$pid" || kill "$pid"; }
  echo "run $1 stopped $(date '+%F %T %Z')"; }
run A 4 no
run B 64 yes
sleep 2
echo "=== after: java: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); ports: $(ss -ltn | grep -cE ':(2181|16000|16010|16020|16030)\b')"
echo "== done $(date '+%F %T %Z')"
