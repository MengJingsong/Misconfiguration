#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A5) on pc82: HBase 2.6.7 standalone, hbase.rootdir on the local file system.
# Usage on the node:
#   setsid -f bash "$B/harness/cluster-run.sh" <precheck|instcheck|run> > "$B/cluster/cluster-run-<mode>.nohup" 2>&1 < /dev/null
# precheck  = distribution copy + conf only (no daemon)
# instcheck = small pre-freeze arms (fast L=8M, control 4 batches, default-chores L=8M): analysis end-to-end check
# run       = run 1 as frozen: fast {32M,128M,512M} + control 160 batches; default chores 128M
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_CLASSPATH
B=/mydata/jingsong-s4-hbase/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes-run1
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
MODE=${1:?mode}
RUN="$B/cluster/$MODE"; H="$B/cluster/hbase-2.6.7"; O="$RUN/out"
mkdir -p "$RUN"/{root,tmp,zk,logs,pids} "$O"
exec > >(tee -a "$O/cluster-run-$MODE.log") 2>&1
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC') | $(date +%s)] $*"; }
ulimit -n 65536
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner); ulimit -n $(ulimit -n)"
grep -q 'jingsong-hbase-s4 o63' /mydata/s4/NODE-LOCK/owner || { log "lock not o63: stop"; exit 1; }
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1)"
J=$(ps -eo user,pid,comm | awk '$3=="java"'); [ -z "$J" ] || { log "java running: $J"; exit 1; }
P=$(ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' || true); [ -z "$P" ] || { log "ports busy: $P"; exit 1; }
df -B1 /mydata | tail -1; df -h /mydata | tail -1
sha256sum "$B"/harness/*.sh "$B"/harness/*.rb "$B"/harness/*.py
python3 "$LIB/jvm.py" version
[ -x "$H/bin/hbase" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
cp "$B/harness/writer.rb" "$RUN/writer.rb"
JDK8=/usr/lib/jvm/java-8-openjdk-amd64/bin

FAST='hbase.regionserver.quotas.region.size.reporting.chore.period=5000
hbase.regionserver.quotas.region.size.reporting.chore.delay=5000
hbase.master.quotas.observer.chore.period=5000
hbase.master.quotas.observer.chore.delay=5000
hbase.regionserver.quotas.policy.refresher.chore.period=5000
hbase.regionserver.quotas.policy.refresher.chore.delay=5000'

write_conf() {  # $1 = fast | default  (B3a; every knob rewritten at each start)
  rm -rf "$RUN/conf"; cp -r "$H/conf" "$RUN/conf"
  {
    echo '<?xml version="1.0"?>'; echo '<configuration>'
    pr() { echo "  <property><name>$1</name><value>$2</value></property>"; }
    pr hbase.cluster.distributed false
    pr hbase.rootdir "file://$RUN/root"
    pr hbase.tmp.dir "$RUN/tmp"
    pr hbase.zookeeper.property.dataDir "$RUN/zk"
    pr hbase.unsafe.stream.capability.enforce false
    pr hbase.quota.enabled true
    pr hbase.hstore.blockingStoreFiles 1000
    if [ "$1" = fast ]; then echo "$FAST" | while IFS='=' read -r k v; do pr "$k" "$v"; done; fi
    echo '</configuration>'
  } > "$RUN/conf/hbase-site.xml"
  cat >> "$RUN/conf/hbase-env.sh" <<EOF
export HBASE_HEAPSIZE=2g
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
EOF
  sed -i 's/%.1000m/%.8000m/' "$RUN/conf/log4j2.properties"   # A5: the TRACE region-report line must not be cut
  cat >> "$RUN/conf/log4j2.properties" <<'EOF'
logger.o63quotas.name = org.apache.hadoop.hbase.quotas
logger.o63quotas.level = DEBUG
logger.o63chore.name = org.apache.hadoop.hbase.quotas.QuotaObserverChore
logger.o63chore.level = TRACE
logger.o63rsq.name = org.apache.hadoop.hbase.quotas.RegionServerSpaceQuotaManager
logger.o63rsq.level = TRACE
EOF
  log "conf ($1):"; cat "$RUN/conf/hbase-site.xml"; tail -3 "$RUN/conf/hbase-env.sh"; tail -6 "$RUN/conf/log4j2.properties"
}
export HBASE_CONF_DIR="$RUN/conf" HBASE_LOG_DIR="$RUN/logs" HBASE_PID_DIR="$RUN/pids" HBASE_HEAPSIZE=2g

hsh() {  # $1 = output tag; stdin = shell commands
  local f="$O/shell-$1.out"
  timeout 300 "$H/bin/hbase" shell -n > "$f" 2>&1; local rc=$?
  log "shell $1 rc=$rc"; grep -vE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T|SLF4J|^$' "$f" | tail -25
}

MPID=
mlog() { ls "$RUN"/logs/hbase-*-master-*.log 2>/dev/null | head -1; }
start_hbase() {  # $1 = profile tag
  local N0=0; [ -n "$(mlog)" ] && N0=$(wc -l < "$(mlog)")
  log "start-hbase.sh ($1; master log lines before: $N0)"; "$H/bin/start-hbase.sh"
  for i in $(seq 1 60); do sleep 3
    MPID=$(cat "$RUN"/pids/hbase-*-master.pid 2>/dev/null || true)
    [ -n "$(mlog)" ] && tail -n +$((N0+1)) "$(mlog)" | grep -q 'Master has completed initialization' && break
  done
  log "master pid $MPID; init: $(tail -n +$((N0+1)) "$(mlog)" | grep -h 'Master has completed initialization' | tail -1 | cut -c1-100)"
  for i in $(seq 1 30); do
    if echo "list_namespace_tables 'hbase'" | hsh nstables-$1 | grep -q quota; then break; fi; sleep 5
  done
  log "MaxHeapSize: $($JDK8/jinfo -flag MaxHeapSize "$MPID" 2>&1)"
  log "open files limit: $(grep 'open files' /proc/$MPID/limits)"
}

stop_hbase() {
  [ -n "$MPID" ] || MPID=$(cat "$RUN"/pids/hbase-*-master.pid 2>/dev/null || true)
  log "stop-hbase.sh (master pid $MPID)"; timeout 300 "$H/bin/stop-hbase.sh"
  if [ -n "$MPID" ]; then
    python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 180; local rc=$?
    log "wait-exit rc=$rc"
    if kill -0 "$MPID" 2>/dev/null; then log "pid $MPID still alive -> kill"; kill "$MPID"; sleep 15; kill -9 "$MPID" 2>/dev/null; fi
  fi
  MPID=
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
}

jmxq() {  # Master quota tag (A5: attribute name tag.tableSpaceQuotaOverview, value "[{table=t, usage=n, limit=m}]")
  curl -s --max-time 3 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Quotas' > "$O/.jmx.tmp" 2>/dev/null
  python3 -I -c 'import sys,json
try:
  b=json.load(open(sys.argv[1]))["beans"]; print(b[0].get("tag.tableSpaceQuotaOverview","NA") if b else "NA", "nviol=%s" % (b[0].get("numTablesInQuotaViolation","NA") if b else "NA"))
except Exception as e: print("NA")' "$O/.jmx.tmp"
}

hbytes() {  # B3d: data bytes of the table = HFiles under */f/*, without .tmp and .crc
  find "$1" -type f -path '*/f/*' ! -path '*/.tmp/*' ! -name '*.crc' -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}'
}

SPID=
sampler() {  # $1 = table; every 2 s: data bytes (primary) + secondary totals + Master JMX quota tag
  local T=$1 F="$O/du-$1.csv" D="$RUN/root/data/default/$1"
  echo "epoch,data_bytes,all_table_bytes_incl_crc_tmp,archive_bytes,wals_bytes,oldwals_bytes,df_used" > "$F"
  while [ ! -e "$O/stop-$T" ]; do
    local e hb all arc w ow dfu
    e=$(date +%s.%N | cut -c1-14); hb=$(hbytes "$D")
    all=$(find "$D" -type f -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}')
    arc=$(find "$RUN/root/archive" -type f -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}')
    w=$(du -sb "$RUN/root/WALs" 2>/dev/null | cut -f1); ow=$(du -sb "$RUN/root/oldWALs" 2>/dev/null | cut -f1)
    dfu=$(df -B1 --output=used /mydata | tail -1 | tr -d ' ')
    echo "$e,$hb,$all,$arc,${w:-0},${ow:-0},$dfu" >> "$F"
    echo "$(date +%s.%N | cut -c1-14) $(jmxq)" >> "$O/jmx-$T.log"
    sleep 2
  done
}

readings() {  # $1 = table, $2 = tag
  local T=$1 D="$RUN/root/data/default/$1"
  log "READ $2 $T data_bytes=$(hbytes "$D") nfiles=$(find "$D" -type f -path '*/f/*' ! -path '*/.tmp/*' ! -name '*.crc' | wc -l) \
all_table_bytes=$(find "$D" -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}') crc_files=$(find "$D" -name '*.crc' | wc -l) \
archive_bytes=$(find "$RUN/root/archive" -type f -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}') \
wals=$(du -sb "$RUN/root/WALs" 2>/dev/null | cut -f1) oldwals=$(du -sb "$RUN/root/oldWALs" 2>/dev/null | cut -f1) \
df_used=$(df -B1 --output=used /mydata | tail -1 | tr -d ' ') master_fds=$(ls /proc/$MPID/fd 2>/dev/null | wc -l)"
  log "JMX $2 $T $(jmxq)"
  log "LOGCLOCK $2 epoch=$(date +%s.%N | cut -c1-14) lastMasterLogLine=$(tail -1 "$(mlog)" | cut -c1-23)"
  find "$D" -type f -printf '%s %P\n' | sort -k2 > "$O/files-$T-$2.txt"
}

run_case() {  # $1 table, $2 LIMIT ('' = no quota), $3 MAX_BATCHES, $4 post-writer wait seconds
  local T=$1 LIM=$2 M=$3 WAITS=$4
  log "=== RUN $T LIMIT=${LIM:-none} MAX_BATCHES=$M PERIOD_S=4 wait=$WAITS"
  df -B1 /mydata | tail -1
  hsh create-$T <<EOF
create '$T', {NAME => 'f', COMPRESSION => 'NONE', DATA_BLOCK_ENCODING => 'NONE'}, {COMPACTION_ENABLED => false, SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
describe '$T'
EOF
  if [ -n "$LIM" ]; then
    echo "set_quota TYPE => SPACE, TABLE => '$T', LIMIT => '$LIM', POLICY => NO_INSERTS" | hsh setquota-$T
    sleep 15
    echo "list_quota_snapshots({TABLE => '$T'})" | hsh snapwait-$T
  fi
  rm -f "$O/stop-$T"; sampler "$T" & SPID=$!
  log "WRITER start $T"
  TBL=$T MAX_BATCHES=$M PERIOD_S=4 timeout 3600 "$H/bin/hbase" shell -n "$RUN/writer.rb" < /dev/null > "$O/w-$T.raw" 2>&1
  log "WRITER exit $? $T"
  grep -E '^[0-9]+\.[0-9]+,[0-9]+,[0-9]+,(ok|REJECTED)' "$O/w-$T.raw" > "$O/w-$T.csv"
  log "writer lines: $(wc -l < "$O/w-$T.csv"); last: $(tail -1 "$O/w-$T.csv" | cut -c1-400)"
  log "wait $WAITS s (sampling)"; sleep "$WAITS"
  echo "flush '$T'" | hsh flush-$T
  readings "$T" final
  echo "list_quota_snapshots({TABLE => '$T'})" | hsh final-$T
  touch "$O/stop-$T"; wait "$SPID"; SPID=
  local q=""; [ -n "$LIM" ] && q="set_quota TYPE => SPACE, TABLE => '$T', LIMIT => NONE"
  hsh drop-$T <<EOF
$q
disable '$T'
drop '$T'
EOF
}

cleanup() { [ -n "$SPID" ] && kill "$SPID" 2>/dev/null; [ -n "$MPID" ] && stop_hbase; }

if [ "$MODE" = precheck ]; then
  write_conf fast
  "$H/bin/hbase" version 2>&1 | head -1
  log "precheck done"; exit 0
fi
trap cleanup EXIT
if [ "$MODE" = instcheck ]; then
  write_conf fast; start_hbase fast
  run_case qic8m 8M 200 60
  run_case qicnone '' 4 60
  stop_hbase; cp "$(mlog)" "$O/master-fast.log.full"
  mv "$RUN/logs" "$RUN/logs-fast"; mkdir -p "$RUN/logs"
  write_conf default; start_hbase default
  run_case qic8d 8M 200 150
  stop_hbase; cp "$(mlog)" "$O/master-default.log.full"
else
  write_conf fast; start_hbase fast
  run_case qt32m 32M 200 60
  run_case qt128m 128M 200 60
  run_case qt512m 512M 200 60
  run_case qtnone '' 160 60
  stop_hbase; cp "$(mlog)" "$O/master-fast.log.full"
  mv "$RUN/logs" "$RUN/logs-fast"; mkdir -p "$RUN/logs"
  write_conf default; start_hbase default
  run_case qt128d 128M 200 150
  stop_hbase; cp "$(mlog)" "$O/master-default.log.full"
fi
trap - EXIT
python3 "$LIB/jvm.py" leftovers --ports 2181,16000,16010,16020,16030 > "$O/leftovers.txt" 2>&1; log "leftovers rc=$? $(tr '\n' ' ' < "$O/leftovers.txt" | cut -c1-300)"
python3 -I "$B/harness/analyze.py" cluster "$O" "$MODE" > "$O/analyze-cluster.txt" 2>&1; cat "$O/analyze-cluster.txt"
log "cluster $MODE done"
