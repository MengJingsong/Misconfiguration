#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A7, 2026-12-10), order 74,
# hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous. Runs ON the node (pc75).
# Usage: cluster-run.sh instcheck|run
#   run (frozen B3): Lb = 1048576, N = 20; classes A=Lb/2 B=Lb-31 C=Lb-30 D=2Lb E=3Lb (row starts 0/100/200/300/400)
#       p1 site 1048576: cs1m | p2 site 4194304: cs4m | p3 site 0: cs0, then csalt (alter -> 1048576 online)
#       p4 no site key (default 10485760): csdef with A-E plus F = 10485729 and G = 10485730 (N = 3, rows 500/600)
#   instcheck (pre-freeze, other values): Lb = 262144, N = 4; p1 site 262144 (i1), p2 site 1048576 (i4),
#       p3 site 0 (i0, ialt alter -> 262144), p4 default (idef: A-E, F/G N = 1)
# Standalone HBase (one HMaster JVM with master, RS and ZK) from the distribution copy in the run folder,
# HBASE_HEAPSIZE=2G, -XX:+UseG1GC, non-default ports (ZK 22181, master 26000/26010, RS 26020/26030),
# memstore flush size 512 MiB (no automatic flush), WAL cleaner TTL 1 day, RSRpcServices logger at DEBUG.
set -uo pipefail
MODE=${1:?instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize-run1
H=$R/hbase; HS=$R/harness; C=$R/cluster/$MODE
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
PORTS=2181,16000,16010,16020,16030,22181,26000,26010,26020,26030
rm -rf "${C:?}"; mkdir -p "$C"/{logs,pids,tmp,client,out}
exec > >(tee -a "$C/cluster-run.log") 2>&1
echo "=== cluster-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o74 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o74: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
if [ "$MODE" = run ]; then
  LB=1048576; N=20; NFG=3; T1=cs1m; T4=cs4m; T0=cs0; TA=csalt; TD=csdef; S1=1048576; S4=4194304
else
  LB=262144; N=4; NFG=1; T1=i1; T4=i4; T0=i0; TA=ialt; TD=idef; S1=262144; S4=1048576
fi
VA=$((LB/2)); VB=$((LB-31)); VC=$((LB-30)); VD=$((2*LB)); VE=$((3*LB)); VF=10485729; VG=10485730
echo "classes A=$VA B=$VB C=$VC D=$VD E=$VE F=$VF G=$VG N=$N NFG=$NFG" | tee "$C/out/classes.txt"
ROOT=$C/tmp/hbase
printf '\nlogger.rsrpc.name = org.apache.hadoop.hbase.regionserver.RSRpcServices\nlogger.rsrpc.level = DEBUG\n' > "$C/log4j-extra"
mkconf() {   # $1 = site value or -
  rm -rf "$C/conf"; cp -r "$H/conf" "$C/conf"
  cat "$C/log4j-extra" >> "$C/conf/log4j2.properties"
  sed -i "s#<value>./tmp</value>#<value>$C/tmp</value>#" "$C/conf/hbase-site.xml"
  addprop hbase.zookeeper.property.clientPort 22181
  addprop hbase.master.port 26000
  addprop hbase.master.info.port 26010
  addprop hbase.regionserver.port 26020
  addprop hbase.regionserver.info.port 26030
  addprop hbase.hregion.memstore.flush.size 536870912
  addprop hbase.master.logcleaner.ttl 86400000
  [ "$1" != "-" ] && addprop hbase.server.keyvalue.maxsize "$1"
  echo "--- conf for site=$1"; grep -E '<name>|<value>' "$C/conf/hbase-site.xml" | tr -d ' ' | paste - - | tee "$C/out/site-$1.txt"
}
addprop() { sed -i "s#</configuration>#  <property><name>$1</name><value>$2</value></property>\n</configuration>#" "$C/conf/hbase-site.xml"; }
export HBASE_CONF_DIR=$C/conf HBASE_LOG_DIR=$C/logs HBASE_PID_DIR=$C/pids HBASE_HEAPSIZE=2G HBASE_CLASSPATH=$C/client
export HBASE_OPTS="-XX:+UseG1GC"
mark() { echo "MARK $* epoch=$(date +%s) $(date -u '+%T') UTC" | tee -a "$C/out/marks.txt"; }
mkconf -
javac -cp "$("$H/bin/hbase" classpath)" -d "$C/client" "$HS/PutLoop.java" || { echo "javac failed"; exit 4; }
MPID=
start_hbase() {   # $1 phase, $2 site value or -
  mkconf "$2"
  if ss -ltn | grep -E ":(${PORTS//,/|})\b"; then echo "PORTS BUSY"; exit 5; fi
  local t0 ML FE=; t0=$(date +%s)
  ML=$(ls "$C"/logs/hbase-"$USER"-master-*.log 2>/dev/null | head -1)
  [ -n "$ML" ] && FE=--from-end
  "$H/bin/start-hbase.sh"
  MPID=$(cat "$C/pids/hbase-$USER-master.pid")
  trap 'echo "EXIT TRAP: stopping master $MPID"; "$H/bin/stop-hbase.sh"; python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 240' EXIT
  for i in $(seq 1 60); do [ -n "$ML" ] && break; ML=$(ls "$C"/logs/hbase-"$USER"-master-*.log 2>/dev/null | head -1); sleep 1; done
  echo "master log $ML $FE"
  python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 240 $FE \
    > "$C/out/wait-log-$1.json" || { echo "master not ready"; exit 6; }
  echo "master pid $MPID ready after $(( $(date +%s) - t0 )) s"
  ps -o args= -p "$MPID" | tr ' ' '\n' | grep -E '^-Xm|^-XX:\+Use.*GC' | sed 's/^/  master cmdline: /'
  mark "started $1 site=$2 pid=$MPID"
}
stop_hbase() {
  mark "stopping $1"
  "$H/bin/stop-hbase.sh" > "$C/out/stop-$1.out" 2>&1
  python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 240 > "$C/out/wait-exit-$1.json"; cat "$C/out/wait-exit-$1.json"
  trap - EXIT
  mark "stopped $1"
}
hshell() {   # $1 = name, stdin = ruby
  cat > "$C/out/shell-$1.rb"; echo "exit" >> "$C/out/shell-$1.rb"
  "$H/bin/hbase" shell -n "$C/out/shell-$1.rb" > "$C/out/shell-$1.out" 2>&1
  echo "shell $1 rc=$?"; grep -vE '^SLF4J|^$' "$C/out/shell-$1.out" | grep -iE 'error|exception|Took|CONFIGURATION|=>' | head -20
}
walsize() {   # $1 tag
  sleep 2
  local w o; w=$(du -sb "$ROOT/WALs" 2>/dev/null | cut -f1); o=$(du -sb "$ROOT/oldWALs" 2>/dev/null | cut -f1)
  echo "WAL $1 WALs=${w:-NA} oldWALs=${o:-NA} sum=$(( ${w:-0} + ${o:-0} )) epoch=$(date +%s)" | tee -a "$C/out/wal.txt"
}
putclass() {   # $1 table $2 class $3 V $4 N $5 rowStart
  walsize "before $1 $2"
  mark "class $1 $2 start"
  "$H/bin/hbase" PutLoop "$1" "$3" "$4" "$5" "$2" > "$C/out/client-$1-$2.log" 2>&1
  echo "client $1 $2 rc=$?"; grep -E '^(DESC|CLASS) ' "$C/out/client-$1-$2.log" | tee -a "$C/out/client-lines.txt" | cut -c1-300
  mark "class $1 $2 end"
  walsize "after $1 $2"
}
classes() {   # $1 table
  putclass "$1" A $VA $N 0; putclass "$1" B $VB $N 100; putclass "$1" C $VC $N 200
  putclass "$1" D $VD $N 300; putclass "$1" E $VE $N 400
}
finish_table() {   # $1 table: memstore (recorded only), flush, HFile stats
  local t=$1
  for i in $(seq 0 12); do
    curl -s "http://localhost:26010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions" > "$C/out/jmx.tmp"
    v=$(grep -oE "\"Namespace_default_table_${t}_region_[0-9a-f]+_metric_memStoreSize\": [0-9]+" "$C/out/jmx.tmp" | grep -oE '[0-9]+$')
    echo "MEMSTORE $t i=$i epoch=$(date +%s) value=${v:-NA}" >> "$C/out/memstore.txt"
    [ "$i" -lt 12 ] && sleep 5
  done
  tail -1 "$C/out/memstore.txt"
  echo "flush '$t'" | hshell "flush-$t"
  local dir n; dir=$(ls -d "$ROOT"/data/default/"$t"/*/f 2>/dev/null | head -1)
  n=$(find "$dir" -maxdepth 1 -type f | wc -l)
  echo "STOREDIR $t dir=$dir nfiles=$n" | tee -a "$C/out/storefiles.txt"
  local k=0
  for f in $(find "$dir" -maxdepth 1 -type f | sort); do
    k=$((k+1))
    echo "STOREFILE $t bytes=$(stat -c %s "$f") file=$f" | tee -a "$C/out/storefiles.txt"
    "$H/bin/hbase" hfile -s -f "file://$f" > "$C/out/hfile-$t-$k.txt" 2>&1
    echo "hfile rc=$?"
  done
  walsize "after-flush $t"
}
# ---------------- p1: site S1 ----------------
start_hbase p1 "$S1"
echo "create '$T1', 'f'
describe '$T1'
list_regions '$T1'" | hshell create-$T1
classes "$T1"; finish_table "$T1"
stop_hbase p1
# ---------------- p2: site S4 ----------------
start_hbase p2 "$S4"
echo "create '$T4', 'f'
describe '$T4'" | hshell create-$T4
classes "$T4"; finish_table "$T4"
stop_hbase p2
# ---------------- p3: site 0, then online alter ----------------
start_hbase p3 0
echo "create '$T0', 'f'
describe '$T0'" | hshell create-$T0
classes "$T0"; finish_table "$T0"
echo "create '$TA', 'f'
alter '$TA', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '$S1'}
describe '$TA'" | hshell "create-alter-$TA"
classes "$TA"; finish_table "$TA"
stop_hbase p3
# ---------------- p4: no site key (default) ----------------
start_hbase p4 -
echo "create '$TD', 'f'
describe '$TD'" | hshell create-$TD
classes "$TD"; putclass "$TD" F $VF $NFG 500; putclass "$TD" G $VG $NFG 600; finish_table "$TD"
stop_hbase p4
# ---------------- evidence copies and leftovers ----------------
grep -h 'exceeds limit of' "$C"/logs/hbase-*-master-*.log* | cut -c1-400 > "$C/out/rs-cellsize-lines.txt" 2>/dev/null
echo "RS DEBUG 'exceeds limit' lines: $(grep -c 'exceeds limit' "$C/out/rs-cellsize-lines.txt")"
python3 "$LIB/jvm.py" leftovers --ports "$PORTS" --ignore 'cluster-run.sh|tee -a .*cluster-run.log' > "$C/out/leftovers.json" 2>&1; echo "leftovers rc=$?"
cat "$C/out/leftovers.json"
echo "=== cluster-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
