#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A6, 2026-12-09), order 76,
# hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous. Runs ON the node (pc75).
# Usage: cluster-run.sh instcheck|run
#   instcheck (pre-freeze, other tables and sizes): d=10000, max=12; i_64k (65536), i_def (default), i_off (0);
#             alter i_64k -> 32768 then 3 appends; phase 2 site 32768: i_site, i_off (recreated, 0).
#   run       (frozen B3): d=10000, max=150; t_256k, t_1m, t_def, t_off; alter t_1m -> 262144 then 5 appends;
#             phase 2 site 262144: t_site, t_off (recreated, 0).
# Standalone HBase (one HMaster JVM with master, RS and ZK), distribution copy in the run folder, HBASE_HEAPSIZE=2G,
# non-default ports (ZK 22181, master 26000/26010, RS 26020/26030), HRegion logger at DEBUG.
set -uo pipefail
MODE=${1:?instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize-run1
H=$R/hbase; HS=$R/harness; C=$R/cluster/$MODE
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
PORTS=2181,16000,16010,16020,16030,22181,26000,26010,26020,26030
rm -rf "${C:?}"; mkdir -p "$C"/{logs,pids,tmp,client,out}
exec > >(tee -a "$C/cluster-run.log") 2>&1
echo "=== cluster-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o76 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o76: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
declare -A LIM
if [ "$MODE" = run ]; then
  D=10000; MAX=150; P1=(t_256k t_1m t_def t_off); LIM=([t_off]=0 [t_256k]=262144 [t_1m]=1048576 [t_def]=-)
  ALT_T=t_1m; ALT_L=262144; ALT_N=5; SITE=262144; SITE_T=t_site; OFF_T=t_off
else
  D=10000; MAX=12; P1=(i_64k i_def i_off); LIM=([i_off]=0 [i_64k]=65536 [i_def]=-)
  ALT_T=i_64k; ALT_L=32768; ALT_N=3; SITE=32768; SITE_T=i_site; OFF_T=i_off
fi
ROOT=$C/tmp/hbase
cp -r "$H/conf" "$C/conf"
sed -i "s#<value>./tmp</value>#<value>$C/tmp</value>#" "$C/conf/hbase-site.xml"
addprop() { sed -i "s#</configuration>#  <property><name>$1</name><value>$2</value></property>\n</configuration>#" "$C/conf/hbase-site.xml"; }
addprop hbase.zookeeper.property.clientPort 22181
addprop hbase.master.port 26000
addprop hbase.master.info.port 26010
addprop hbase.regionserver.port 26020
addprop hbase.regionserver.info.port 26030
printf '\nlogger.hregion.name = org.apache.hadoop.hbase.regionserver.HRegion\nlogger.hregion.level = DEBUG\n' >> "$C/conf/log4j2.properties"
export HBASE_CONF_DIR=$C/conf HBASE_LOG_DIR=$C/logs HBASE_PID_DIR=$C/pids HBASE_HEAPSIZE=2G HBASE_CLASSPATH=$C/client
echo "--- hbase-site.xml"; cat "$C/conf/hbase-site.xml" | grep -v '^ *<!--\|^ *-->' | grep -E 'name|value'
mark() { echo "MARK $* epoch=$(date +%s) $(date -u '+%T') UTC" | tee -a "$C/out/marks.txt"; }
javac -cp "$("$H/bin/hbase" classpath)" -d "$C/client" "$HS/AppendLoop.java" || { echo "javac failed"; exit 4; }
MPID=
start_hbase() {
  if ss -ltn | grep -E ":(${PORTS//,/|})\b"; then echo "PORTS BUSY"; exit 5; fi
  local t0; t0=$(date +%s)
  local ML FE=
  ML=$(ls "$C"/logs/hbase-"$USER"-master-*.log 2>/dev/null | head -1)
  [ -n "$ML" ] && FE=--from-end   # phase 2 appends to the phase-1 log: wait only for a new line
  "$H/bin/start-hbase.sh"
  MPID=$(cat "$C/pids/hbase-$USER-master.pid")
  trap 'echo "EXIT TRAP: stopping master $MPID"; "$H/bin/stop-hbase.sh"; python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 240' EXIT
  for i in $(seq 1 60); do [ -n "$ML" ] && break; ML=$(ls "$C"/logs/hbase-"$USER"-master-*.log 2>/dev/null | head -1); sleep 1; done
  echo "master log $ML $FE"
  python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 240 $FE \
    > "$C/out/wait-log-$1.json" || { echo "master not ready"; exit 6; }
  echo "master pid $MPID ready after $(( $(date +%s) - t0 )) s"
  ps -o args= -p "$MPID" | tr ' ' '\n' | grep -E '^-Xm|^-XX:\+Use.*GC' | sed 's/^/  master cmdline: /'
  mark "started $1 pid=$MPID"
}
stop_hbase() {
  mark "stopping $1"
  "$H/bin/stop-hbase.sh" > "$C/out/stop-$1.out" 2>&1
  python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 240 > "$C/out/wait-exit-$1.json"; cat "$C/out/wait-exit-$1.json"
  trap - EXIT
  mark "stopped $1"
}
hshell() {   # $1 = name, stdin = ruby
  cat > "$C/out/shell-$1.rb"
  echo "exit" >> "$C/out/shell-$1.rb"
  "$H/bin/hbase" shell -n "$C/out/shell-$1.rb" > "$C/out/shell-$1.out" 2>&1
  echo "shell $1 rc=$?"; grep -vE '^SLF4J|^$' "$C/out/shell-$1.out" | grep -iE 'error|exception|Took|CONFIGURATION|row|=>' | head -20
}
create_stmt() {   # $1 table, $2 limit or -
  if [ "$2" = "-" ]; then echo "create '$1', 'f'"
  else echo "create '$1', 'f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '$2'}"; fi
}
walsize() { echo "WAL $1 $(du -sb "$ROOT/WALs" 2>/dev/null | cut -f1) oldWALs $(du -sb "$ROOT/oldWALs" 2>/dev/null | cut -f1)" | tee -a "$C/out/wal.txt"; }
appendloop() {   # $1 table $2 max $3 tag
  mark "append $3 start"
  "$H/bin/hbase" AppendLoop "$1" "$D" "$2" > "$C/out/client-$3.log" 2>&1
  echo "client $3 rc=$?"; grep -E '^(DESC|APPEND) ' "$C/out/client-$3.log" | tee -a "$C/out/client-lines.txt"
  mark "append $3 end"
}
measure() {   # $1 table, $2 tag (phase)
  local t=$1 tag=$2
  walsize "before-$tag-$t"
  appendloop "$t" "$MAX" "$tag-$t"
  # memstore (recorded only, A6): region metric refreshes every 45 s (MetricsRegionWrapperImpl.PERIOD) and /jmx
  # caches 10 s, so poll every 5 s for 60 s and keep every sample.
  for i in $(seq 0 12); do
    curl -s "http://localhost:26010/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions" > "$C/out/jmx.tmp"
    v=$(grep -oE "\"Namespace_default_table_${t}_region_[0-9a-f]+_metric_memStoreSize\": [0-9]+" "$C/out/jmx.tmp" | grep -oE '[0-9]+$')
    echo "MEMSTORE $tag-$t i=$i epoch=$(date +%s) value=${v:-NA}" >> "$C/out/memstore.txt"
    [ "$i" -lt 12 ] && sleep 5
  done
  tail -1 "$C/out/memstore.txt"
  echo "flush '$t'" | hshell "flush-$tag-$t"
  local dir; dir=$(ls -d "$ROOT"/data/default/"$t"/*/f 2>/dev/null | head -1)
  local n; n=$(find "$dir" -maxdepth 1 -type f | wc -l)
  echo "STOREDIR $tag-$t dir=$dir nfiles=$n" | tee -a "$C/out/storefiles.txt"
  for f in $(find "$dir" -maxdepth 1 -type f); do
    echo "STOREFILE $tag-$t bytes=$(stat -c %s "$f") du_b=$(du -b "$f" | cut -f1) file=$f" | tee -a "$C/out/storefiles.txt"
    "$H/bin/hbase" hfile -s -f "file://$f" > "$C/out/hfile-$tag-$t.txt" 2>&1
    echo "hfile rc=$?"; grep -E 'Val length|Key length' "$C/out/hfile-$tag-$t.txt" | sed "s/^/HFILE $tag-$t /" | tee -a "$C/out/storefiles.txt"
  done
  walsize "after-$tag-$t"
}

# ---------------- phase 1 ----------------
start_hbase p1
{ for t in "${P1[@]}"; do create_stmt "$t" "${LIM[$t]}"; done
  for t in "${P1[@]}"; do echo "describe '$t'"; done; } | hshell create-p1
for t in "${P1[@]}"; do measure "$t" p1; done
# online change (alter -> region reopen) and no retroactive shrink
echo "alter '$ALT_T', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '$ALT_L'}
describe '$ALT_T'" | hshell "alter-$ALT_T"
appendloop "$ALT_T" "$ALT_N" "alter-$ALT_T"
stop_hbase p1
# ---------------- phase 2 ----------------
addprop hbase.server.keyvalue.maxsize "$SITE"
echo "--- phase 2 site value"; grep -o '<name>hbase.server.keyvalue.maxsize</name><value>[0-9]*</value>' "$C/conf/hbase-site.xml"
start_hbase p2
{ create_stmt "$SITE_T" -; echo "disable '$OFF_T'"; echo "drop '$OFF_T'"; create_stmt "$OFF_T" 0
  echo "describe '$SITE_T'"; echo "describe '$OFF_T'"; } | hshell create-p2
measure "$SITE_T" p2
measure "$OFF_T" p2
stop_hbase p2
# ---------------- evidence copies and leftovers ----------------
grep -h 'Cell with size\|Cell\[' "$C"/logs/hbase-*-master-*.log* > "$C/out/rs-cellsize-lines.txt" 2>/dev/null
echo "RS DEBUG 'Cell with size' lines: $(grep -c 'Cell with size' "$C/out/rs-cellsize-lines.txt")"
python3 "$LIB/jvm.py" leftovers --ports "$PORTS" --ignore 'cluster-run.sh|tee -a .*cluster-run.log' > "$C/out/leftovers.json" 2>&1; echo "leftovers rc=$?"
cat "$C/out/leftovers.json"
echo "=== cluster-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
