#!/usr/bin/env bash
# Cluster tier (B3a-B3e as amended A5-A7) on pc85: HBase 2.6.7 pseudo-distributed on the local file system
# (HQuorumPeer + HMaster + HRegionServer, each started with hbase-daemon.sh; ssh to localhost does not work on the nodes).
# Usage on the node:
#   setsid -f bash $B/harness/cluster-run.sh <precheck|instcheck|run> > $B/cluster/cluster-run-<mode>.nohup 2>&1 < /dev/null
# precheck  = distribution copy + conf only, no daemon
# instcheck = pre-freeze instrument check (A7): small namespaces icns8 / icfree / iclag8, then stop and wipe all data
# run       = the frozen B3e procedure
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_CLASSPATH
B=/mydata/jingsong-s4-hbase/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes-run1
C=$B/cluster; H=$C/hbase; MODE=${1:?mode}; O=$C/out-$MODE
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
JDK8=/usr/lib/jvm/java-8-openjdk-amd64/bin
PORTS=2181,16000,16010,16020,16030
mkdir -p "$O"
exec > >(tee -a "$O/cluster-run-$MODE.log") 2>&1
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC') | $(date +%s)] $*"; }
ulimit -n 65536
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner); ulimit -n $(ulimit -n)"
grep -q 'jingsong-hbase-s4 o62' /mydata/s4/NODE-LOCK/owner || { log "lock not o62: stop"; exit 1; }
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1)"
md5sum "$B"/harness/*
# B3e step 1: nothing of ours running, ports free
J=$(ps -eo user,pid,comm | awk '$3=="java"'); [ -z "$J" ] || { log "java running: $J"; exit 1; }
P=$(ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' || true); [ -z "$P" ] || { log "ports busy: $P"; exit 1; }
df -h /mydata | tail -1

[ -x "$H/bin/hbase" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
cp "$B/harness/writer.rb" "$C/writer.rb"

CHORES='hbase.regionserver.quotas.region.size.reporting.chore.period=5000
hbase.regionserver.quotas.region.size.reporting.chore.delay=5000
hbase.master.quotas.observer.chore.period=5000
hbase.master.quotas.observer.chore.delay=5000
hbase.regionserver.quotas.policy.refresher.chore.period=5000
hbase.regionserver.quotas.policy.refresher.chore.delay=5000
hbase.regionserver.quotas.fs.utilization.chore.period=5000
hbase.regionserver.quotas.fs.utilization.chore.delay=5000
hbase.master.quotas.snapshot.chore.period=5000
hbase.master.quotas.snapshot.chore.delay=5000'

write_conf() {  # $1 = 5s | default   (B3a; every key rewritten from scratch at each start)
  rm -rf "$C/conf"; cp -r "$H/conf" "$C/conf"
  {
    echo '<?xml version="1.0"?>'; echo '<configuration>'
    pr() { echo "  <property><name>$1</name><value>$2</value></property>"; }
    pr hbase.cluster.distributed true
    pr hbase.rootdir "file://$C/root"
    pr hbase.wal.dir "file://$C/wal"
    pr hbase.tmp.dir "$C/tmp"
    pr hbase.zookeeper.property.dataDir "$C/zk"
    pr hbase.unsafe.stream.capability.enforce false
    pr hbase.quota.enabled true
    if [ "$1" = 5s ]; then echo "$CHORES" | while IFS='=' read -r k v; do pr "$k" "$v"; done; fi
    pr hbase.regionserver.compaction.enabled false
    pr hbase.regionserver.region.split.policy org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy
    echo '</configuration>'
  } > "$C/conf/hbase-site.xml"
  cat >> "$C/conf/hbase-env.sh" <<EOF
export HBASE_HEAPSIZE=1g
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$C/logs
export HBASE_PID_DIR=$C/pids
EOF
  sed -i 's/%\.1000m/%.20000m/' "$C/conf/log4j2.properties"
  cat >> "$C/conf/log4j2.properties" <<'EOF'
logger.o62quotas.name = org.apache.hadoop.hbase.quotas
logger.o62quotas.level = DEBUG
logger.o62chore.name = org.apache.hadoop.hbase.quotas.QuotaObserverChore
logger.o62chore.level = TRACE
EOF
  log "conf ($1):"; cat "$C/conf/hbase-site.xml"; tail -4 "$C/conf/hbase-env.sh"; tail -4 "$C/conf/log4j2.properties"
}
export HBASE_CONF_DIR=$C/conf HBASE_LOG_DIR=$C/logs HBASE_PID_DIR=$C/pids HBASE_HEAPSIZE=1g

hsh() {  # $1 = output tag; stdin = shell commands
  local f=$O/shell-$1.out
  timeout 300 "$H/bin/hbase" shell -n > "$f" 2>&1; local rc=$?
  log "shell $1 rc=$rc"; grep -vE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T|SLF4J|^$' "$f" | tail -30
}

pidof_role() { cat "$C/pids/hbase-$(id -un)-$1.pid" 2>/dev/null || true; }

start_hbase() {  # $1 = tag
  mkdir -p "$C/root" "$C/wal" "$C/tmp" "$C/zk" "$C/logs" "$C/pids"
  for d in zookeeper master regionserver; do log "hbase-daemon.sh start $d"; "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
  python3 "$LIB/jvm.py" ready hbase master --timeout 180
  python3 "$LIB/jvm.py" ready hbase regionserver --timeout 180
  local ok=0
  for i in $(seq 1 40); do
    echo "exists 'hbase:quota'" | hsh exists-quota-$1 | grep -q 'does exist' && { ok=1; break; }; sleep 5
  done
  log "hbase:quota exists: $ok"
  for r in zookeeper master regionserver; do
    local p; p=$(pidof_role $r)
    log "$r pid $p MaxHeapSize: $($JDK8/jinfo -flag MaxHeapSize $p 2>&1) open files: $(grep 'open files' /proc/$p/limits | awk '{print $4}')"
  done
  local mp; mp=$(pidof_role master)
  local tz; tz=$($JDK8/jcmd "$mp" VM.system_properties 2>/dev/null | grep '^user.timezone=' | cut -d= -f2)
  echo "user.timezone=${tz} offset=$(TZ=${tz:-UTC} date +%z)" | tee "$O/tz-$1.txt"
}

stop_hbase() {
  local mp rp zp; mp=$(pidof_role master); rp=$(pidof_role regionserver); zp=$(pidof_role zookeeper)
  log "stop: hbase master stop --shutDownCluster (master $mp, rs $rp, zk $zp)"
  timeout 300 "$H/bin/hbase" master stop --shutDownCluster
  for p in $mp $rp; do python3 "$LIB/jvm.py" wait-exit "$p" --timeout 180 || { log "kill $p"; kill "$p"; sleep 10; kill -9 "$p" 2>/dev/null; }; done
  "$H/bin/hbase-daemon.sh" stop zookeeper
  [ -n "$zp" ] && { python3 "$LIB/jvm.py" wait-exit "$zp" --timeout 120 || { kill "$zp"; sleep 5; kill -9 "$zp" 2>/dev/null; }; }
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
}

hbytes() { find "$C/root/data/$1" -type f -path '*/f/*' ! -path '*/.tmp/*' ! -name '.*.crc' -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}'; }
jmxq() { curl -s --max-time 5 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Quotas' -o "$O/.jmx.tmp" 2>/dev/null
  python3 -I -c 'import sys,json
try:
  b=json.load(open(sys.argv[1]))["beans"]; b=b[0] if b else {}
  print("ns=%s nviol=%s" % (str(b.get("tag.namespaceSpaceQuotaOverview","NA")).replace(" ",""), b.get("numNamespaceInQuotaViolation","NA")))
except Exception as e: print("ns=NA nviol=NA")' "$O/.jmx.tmp"; }

SPID=
sampler() {  # $1 = namespace; every 5 s (B3d)
  local N=$1 F=$O/disk-$1.csv
  echo "epoch,hfile_b,du_b,du_alloc,wal_b,archive_b,jmx" > "$F"
  while [ ! -e "$O/stop-$N" ]; do
    local D=$C/root/data/$N
    echo "$(date +%s.%N | cut -c1-14),$(hbytes $N),$(du -sb $D 2>/dev/null | cut -f1),$(du -sB1 $D 2>/dev/null | cut -f1),$(du -sb $C/wal 2>/dev/null | cut -f1),$(du -sb $C/root/archive 2>/dev/null | cut -f1),$(jmxq)" >> "$F"
    sleep 5
  done
}

final_readings() {  # $1 ns, $2 limit bytes (0 = none)
  local N=$1 D=$C/root/data/$1
  log "FINAL ns=$N L=$2 H=$(hbytes $N) nfiles=$(find $D -type f -path '*/f/*' ! -path '*/.tmp/*' ! -name '.*.crc' | wc -l) \
crc_b=$(find $D -type f -name '.*.crc' -printf '%s\n' | awk '{s+=$1} END{print s+0}') du_b=$(du -sb $D | cut -f1) du_alloc=$(du -sB1 $D | cut -f1) \
wal_b=$(du -sb $C/wal | cut -f1) archive_b=$(du -sb $C/root/archive 2>/dev/null | cut -f1) $(jmxq)"
  find "$D" -type f -printf '%s %P\n' | sort -k2 > "$O/files-$N-final.txt"
  hsh final-$N <<EOF
list_quota_snapshots
EOF
}

run_ns() {  # $1 ns, $2 LIMIT ('' = none), $3 L bytes, $4 ROUNDS, $5 CHUNK_MB, $6 SLEEP_S, $7 RATE_S, $8 drop|keep
  local N=$1 LIM=$2 LB=$3
  log "=== RUN $N LIMIT=${LIM:-none} ROUNDS=$4 CHUNK_MB=$5 SLEEP_S=$6 RATE_S=$7"
  hsh create-$N <<EOF
create_namespace '$N'
create '$N:t1', 'f', SPLITS => ['2','4','6','8']
create '$N:t2', 'f', SPLITS => ['2','4','6','8']
describe '$N:t1'
EOF
  [ -n "$LIM" ] && echo "set_quota TYPE => SPACE, NAMESPACE => '$N', LIMIT => '$LIM', POLICY => NO_INSERTS" | hsh setquota-$N
  log "wait 15 s"; sleep 15
  rm -f "$O/stop-$N"; sampler "$N" & SPID=$!
  log "WRITER start $N"
  NS=$N ROUNDS=$4 CHUNK_MB=$5 SLEEP_S=$6 RATE_S=$7 OUT=$O/w-$N.csv timeout 7200 "$H/bin/hbase" shell -n "$C/writer.rb" < /dev/null > "$O/w-$N.raw" 2>&1
  log "WRITER exit $? $N; lines $(wc -l < $O/w-$N.csv)"
  tail -3 "$O/w-$N.csv"
  log "wait 30 s"; sleep 30
  final_readings "$N" "$LB"
  touch "$O/stop-$N"; wait $SPID; SPID=
  if [ "$8" = drop ]; then
    local q=""; [ -n "$LIM" ] && q="set_quota TYPE => SPACE, NAMESPACE => '$N', LIMIT => NONE"
    hsh drop-$N <<EOF
$q
disable '$N:t1'
drop '$N:t1'
disable '$N:t2'
drop '$N:t2'
drop_namespace '$N'
EOF
    log "wait 15 s"; sleep 15
  fi
}

save_logs() {  # $1 tag
  for f in "$C"/logs/hbase-*-master-*.log "$C"/logs/hbase-*-regionserver-*.log; do cp "$f" "$O/$(basename "$f" .log)-$1.log.full"; done
  grep -hE 'moving into (violation|observance) of namespace space quota' "$C"/logs/hbase-*-master-*.log > "$O/master-decisions-$1.txt"
  grep -hE 'Processing [a-z0-9]+ with current=' "$C"/logs/hbase-*-master-*.log > "$O/master-processing-$1.txt"
  wc -l "$O/master-decisions-$1.txt" "$O/master-processing-$1.txt"
}

cleanup() { [ -n "$SPID" ] && kill "$SPID" 2>/dev/null; [ -n "$(pidof_role master)$(pidof_role zookeeper)" ] && stop_hbase; }

wipe_data() { log "wipe data dirs"; rm -rf "${C:?}/root" "${C:?}/wal" "${C:?}/tmp" "${C:?}/zk" "${C:?}/pids"; mkdir -p "$C/logs-old"; [ -d "$C/logs" ] && mv "$C/logs" "$C/logs-old/logs-$(date +%s)"; }

if [ "$MODE" = precheck ]; then
  write_conf 5s; "$H/bin/hbase" version 2>&1 | head -1; log "precheck done"; exit 0
fi
trap cleanup EXIT
wipe_data
if [ "$MODE" = instcheck ]; then
  write_conf 5s; start_hbase 5s
  run_ns icns8 8M 8388608 7 2 20 0 drop
  run_ns icfree '' 0 2 2 2 0 keep
  run_ns iclag8 8M 8388608 15 2 0 2.0 drop
  save_logs 5s
  stop_hbase
  python3 -I "$B/harness/analyze_cluster.py" "$O" instcheck | tee "$O/analyze-cluster.txt"
  trap - EXIT
  wipe_data
  python3 "$LIB/jvm.py" leftovers --ports $PORTS > "$O/leftovers.txt" 2>&1; log "leftovers rc=$? $(cat $O/leftovers.txt | tr '\n' ' ' | cut -c1-300)"
  log "instcheck done"; exit 0
fi
[ "$MODE" = run ] || { log "bad mode"; exit 1; }
# B3e steps 2-6 (5 s chores)
write_conf 5s; start_hbase 5s
run_ns capns64 64M 67108864 13 8 25 0 drop
run_ns capns128 128M 134217728 21 8 25 0 drop
run_ns capns256 256M 268435456 37 8 25 0 drop
run_ns freens '' 0 37 8 25 0 keep
run_ns caplag5 256M 268435456 200 4 0 2.0 drop
save_logs 5s
stop_hbase
# B3e step 7 (default chores, restart)
write_conf default; start_hbase default
run_ns caplagdef 256M 268435456 200 4 0 2.0 drop
save_logs default
stop_hbase
trap - EXIT
python3 -I "$B/harness/analyze_cluster.py" "$O" run | tee "$O/analyze-cluster.txt"
python3 "$LIB/jvm.py" leftovers --ports $PORTS > "$O/leftovers.txt" 2>&1; log "leftovers rc=$? $(cat $O/leftovers.txt | tr '\n' ' ' | cut -c1-300)"
log "cluster done; ports: [$(ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' | tr '\n' ' ')]"
