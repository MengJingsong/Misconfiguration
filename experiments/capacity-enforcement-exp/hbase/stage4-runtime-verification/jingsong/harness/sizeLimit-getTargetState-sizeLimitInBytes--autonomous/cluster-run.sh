#!/usr/bin/env bash
# Cluster tier (B3 as amended A6-A7) on pc99, HBase 2.6.7 standalone on the local file system.
# Usage on the node:  setsid -f bash $B/harness/cluster-run.sh [precheck] > $B/cluster-run.nohup 2>&1 < /dev/null
# "precheck" = prepare distribution copy and conf, check ports/lock/java, no daemon (before the freeze).
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_CLASSPATH
B=/mydata/jingsong-s4-hbase/sizeLimit-getTargetState-sizeLimitInBytes-run1
RUN=$B/cluster; H=$RUN/hbase-2.6.7; O=$RUN/out
MODE=${1:-run}
mkdir -p $RUN/logs $RUN/pids $RUN/tmp $RUN/zk $O
exec > >(tee -a $O/cluster-run-$MODE.log) 2>&1
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC') | $(date +%s)] $*"; }
JDK8=/usr/lib/jvm/java-8-openjdk-amd64/bin
ulimit -n 65536
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner); ulimit -n $(ulimit -n)"
grep -q 'jingsong-hbase-s4 o15' /mydata/s4/NODE-LOCK/owner || { log "lock not o15: stop"; exit 1; }
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1)"
J=$(ps -eo user,pid,comm | awk '$3=="java"'); [ -z "$J" ] || { log "java running: $J"; exit 1; }
P=$(ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' || true); [ -z "$P" ] || { log "ports busy: $P"; exit 1; }
df -h /mydata | tail -1
md5sum $B/harness/*

[ -x $H/bin/hbase ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $H
cp $B/harness/w.rb $RUN/w.rb

CHORES='hbase.master.quotas.observer.chore.period=5000
hbase.master.quotas.observer.chore.delay=5000
hbase.regionserver.quotas.region.size.reporting.chore.period=5000
hbase.regionserver.quotas.region.size.reporting.chore.delay=5000
hbase.regionserver.quotas.policy.refresher.chore.period=5000
hbase.regionserver.quotas.policy.refresher.chore.delay=5000
hbase.regionserver.quotas.fs.utilization.chore.period=10000
hbase.regionserver.quotas.fs.utilization.chore.delay=10000'

write_conf() {  # $1 = 5s | default
  rm -rf $RUN/conf; cp -r $H/conf $RUN/conf
  {
    echo '<?xml version="1.0"?>'; echo '<configuration>'
    pr() { echo "  <property><name>$1</name><value>$2</value></property>"; }
    pr hbase.cluster.distributed false
    pr hbase.rootdir file://$RUN/hbase
    pr hbase.tmp.dir $RUN/tmp
    pr hbase.zookeeper.property.dataDir $RUN/zk
    pr hbase.unsafe.stream.capability.enforce false
    pr hbase.quota.enabled true
    if [ "$1" = 5s ]; then echo "$CHORES" | while IFS='=' read k v; do pr $k $v; done; fi
    echo '</configuration>'
  } > $RUN/conf/hbase-site.xml
  cat >> $RUN/conf/hbase-env.sh <<EOF
export HBASE_HEAPSIZE=2G
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
EOF
  sed -i 's/%.1000m/%.8000m/' $RUN/conf/log4j2.properties   # A7: the TRACE region-report line must not be cut
  cat >> $RUN/conf/log4j2.properties <<'EOF'
logger.o15quotas.name = org.apache.hadoop.hbase.quotas
logger.o15quotas.level = DEBUG
logger.o15chore.name = org.apache.hadoop.hbase.quotas.QuotaObserverChore
logger.o15chore.level = TRACE
EOF
  log "conf ($1):"; cat $RUN/conf/hbase-site.xml; tail -3 $RUN/conf/hbase-env.sh; tail -4 $RUN/conf/log4j2.properties
}
export HBASE_CONF_DIR=$RUN/conf HBASE_LOG_DIR=$RUN/logs HBASE_PID_DIR=$RUN/pids HBASE_HEAPSIZE=2G

hsh() {  # $1 = output file tag; stdin = shell commands
  local f=$O/shell-$1.out
  timeout 300 $H/bin/hbase shell -n > $f 2>&1; local rc=$?
  log "shell $1 rc=$rc"; grep -vE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T|SLF4J|^$' $f | tail -40
}

MPID=
start_hbase() {
  local N0=$(cat $RUN/logs/hbase-*-master-*.log 2>/dev/null | wc -l)
  log "start-hbase.sh (master log lines before: $N0)"; $H/bin/start-hbase.sh
  for i in $(seq 1 60); do sleep 3
    MPID=$(cat $RUN/pids/hbase-*-master.pid 2>/dev/null || true)
    tail -n +$((N0+1)) $RUN/logs/hbase-*-master-*.log 2>/dev/null | grep -q 'Master has completed initialization' && break
  done
  log "master pid $MPID; init line: $(tail -n +$((N0+1)) $RUN/logs/hbase-*-master-*.log | grep -h 'Master has completed initialization' | tail -1 | cut -c1-120)"
  for i in $(seq 1 30); do
    echo "list_namespace_tables 'hbase'" | hsh nstables-$1 | grep -q quota && break; sleep 5
  done
  log "MaxHeapSize: $($JDK8/jinfo -flag MaxHeapSize $MPID 2>&1)"
  log "flags: $($JDK8/jcmd $MPID VM.command_line 2>&1 | grep -E 'jvm_args' | grep -oE '(-Xmx[^ ]+|-XX:\+Use[A-Za-z]+GC)' | tr '\n' ' ')"
  log "open files limit: $(grep 'open files' /proc/$MPID/limits)"
}

stop_hbase() {
  [ -n "$MPID" ] || MPID=$(cat $RUN/pids/hbase-*-master.pid 2>/dev/null || true)
  log "stop-hbase.sh (master pid $MPID)"; timeout 300 $H/bin/stop-hbase.sh
  for i in $(seq 1 60); do [ -n "$MPID" ] && kill -0 $MPID 2>/dev/null || break; sleep 2; done
  if [ -n "$MPID" ] && kill -0 $MPID 2>/dev/null; then log "pid $MPID still alive -> kill"; kill $MPID; sleep 10; kill -9 $MPID 2>/dev/null; fi
  MPID=
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
}

SPID=
sampler() {  # $1 = table
  local T=$1 F=$O/du-$1.csv D=$RUN/hbase/data/default/$1
  echo "epoch,H,crc,du_table,du_wals,du_oldwals,du_archive,df_used" > $F
  while [ ! -e $O/stop-$T ]; do
    local Hb crc dut duw duo dua dfu
    Hb=$(find $D -path '*/f/*' -type f ! -name '*.crc' -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}')
    crc=$(find $D -type f -name '*.crc' -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}')
    dut=$(du -sb $D 2>/dev/null | cut -f1); duw=$(du -sb $RUN/hbase/WALs 2>/dev/null | cut -f1)
    duo=$(du -sb $RUN/hbase/oldWALs 2>/dev/null | cut -f1); dua=$(du -sb $RUN/hbase/archive 2>/dev/null | cut -f1)
    dfu=$(df -B1 --output=used /mydata | tail -1 | tr -d ' ')
    echo "$(date +%s.%N | cut -c1-14),$Hb,$crc,${dut:-0},${duw:-0},${duo:-0},${dua:-0},$dfu" >> $F
    echo "$(date +%s.%N | cut -c1-14) $(curl -s --max-time 2 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Quotas' \
      | python3 -I -c 'import sys,json; b=json.load(sys.stdin)["beans"]; print(b[0].get("tag.tableSpaceQuotaOverview","-") if b else "-")' 2>/dev/null)" >> $O/jmx-$T.log
    sleep 5
  done
}

readings() {  # $1 = table, $2 = tag
  local T=$1 D=$RUN/hbase/data/default/$1
  log "READ $2 $T H=$(find $D -path '*/f/*' -type f ! -name '*.crc' -printf '%s\n' | awk '{s+=$1} END{print s+0}') \
nfiles=$(find $D -path '*/f/*' -type f ! -name '*.crc' | wc -l) crc=$(find $D -type f -name '*.crc' -printf '%s\n' | awk '{s+=$1} END{print s+0}') \
du_table=$(du -sb $D | cut -f1) du_wals=$(du -sb $RUN/hbase/WALs 2>/dev/null | cut -f1) du_oldwals=$(du -sb $RUN/hbase/oldWALs 2>/dev/null | cut -f1) \
du_archive=$(du -sb $RUN/hbase/archive 2>/dev/null | cut -f1) df_used=$(df -B1 --output=used /mydata | tail -1 | tr -d ' ') \
master_fds=$(ls /proc/$MPID/fd 2>/dev/null | wc -l)"
  find $D -type f -printf '%s %P\n' | sort -k2 > $O/files-$T-$2.txt
  log "JMX $2 $T $(curl -s --max-time 5 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Quotas' \
      | python3 -I -c 'import sys,json; b=json.load(sys.stdin)["beans"]; print(b[0].get("tag.tableSpaceQuotaOverview","-") if b else "-")')"
}

run_case() {  # $1 table, $2 LIMIT ('' = no quota), $3 MAXMB, $4 snapshot wait seconds
  local T=$1 LIM=$2 M=$3 WAITS=$4
  log "=== RUN $T LIMIT=${LIM:-none} MAXMB=$M"
  hsh create-$T <<EOF
create '$T', {NAME => 'f', COMPRESSION => 'NONE', DATA_BLOCK_ENCODING => 'NONE'}, {COMPACTION_ENABLED => false, SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
describe '$T'
EOF
  if [ -n "$LIM" ]; then
    echo "set_quota TYPE => SPACE, TABLE => '$T', LIMIT => '$LIM', POLICY => NO_INSERTS" | hsh setquota-$T
    local t0=$(date +%s) ok=0
    while [ $(( $(date +%s) - t0 )) -lt $WAITS ]; do
      if echo "list_quota_snapshots({TABLE => '$T'})" | hsh snapwait-$T | grep -E "^ *$T " ; then ok=1; break; fi
      sleep 5
    done
    log "SNAPWAIT $T ok=$ok after $(( $(date +%s) - t0 )) s"
  fi
  rm -f $O/stop-$T; sampler $T & SPID=$!
  log "WRITER start $T"
  TBL=$T MAXMB=$M timeout 3600 $H/bin/hbase shell -n $RUN/w.rb < /dev/null > $O/w-$T.raw 2>&1
  log "WRITER exit $? $T"
  grep -E 'REJECTED|accepted_mb|DONE' $O/w-$T.raw | tee $O/w-$T.log
  log "wait 60 s"; sleep 60
  readings $T final
  cat > $O/cmd-final-$T.txt <<EOF
list_quota_snapshots({TABLE => '$T'})
put '$T','x','f:q','v'
EOF
  hsh final-$T < $O/cmd-final-$T.txt
  touch $O/stop-$T; wait $SPID; SPID=
  local q=""; [ -n "$LIM" ] && q="set_quota TYPE => SPACE, TABLE => '$T', LIMIT => NONE"
  hsh drop-$T <<EOF
$q
disable '$T'
drop '$T'
EOF
}

cleanup() { [ -n "$SPID" ] && kill $SPID 2>/dev/null; [ -n "$MPID" ] && stop_hbase; }

if [ "$MODE" = precheck ]; then
  write_conf 5s
  $H/bin/hbase version 2>&1 | head -1
  log "precheck done"; exit 0
fi
trap cleanup EXIT

write_conf 5s
start_hbase 5s
run_case qcap_64m 64M 192 60
run_case qcap_256m 256M 768 60
run_case qcap_1g 1G 3072 60
run_case qctl '' 768 0
stop_hbase
cp $RUN/logs/hbase-*-master-*.log $O/master-5s.log.full
write_conf default
start_hbase default
run_case qtime_256m 256M 1024 600
stop_hbase
cp $RUN/logs/hbase-*-master-*.log $O/master-default.log.full
trap - EXIT
log "cluster done; java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]; ports: [$(ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' | tr '\n' ' ')]"
