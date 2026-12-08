#!/usr/bin/env bash
# Stage-4 harness o12, cluster tier (B3 as amended A4-A6) on pc75: HBase 2.6.7 pseudo-distributed on local FS
# (HBase-managed ZooKeeper, HMaster, one RegionServer), daemons started with hbase-daemon.sh (no ssh to localhost),
# fresh daemons and data per run; workload = `hbase pe` as filed.
# Usage on the node: setsid -f bash $B/harness/cluster-run.sh > $B/cluster-run.nohup 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
B=/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2-run1
RUN=$B/cluster; HB=$B/hbase; O=$RUN/out
mkdir -p $O
exec > >(tee -a $O/cluster-run.log) 2>&1
export HBASE_CONF_DIR=$RUN/conf HBASE_LOG_DIR=$RUN/logs HBASE_PID_DIR=$RUN/pids HBASE_HEAPSIZE=2g HBASE_MANAGES_ZK=true
PORTS='2181|16000|16010|16020|16030'
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
PPOLL=""; CPID=""
rj() { ps -eo pid,args | awk -v r="$RUN/" '$2 ~ /java$/ && index($0, r) {print $1}'; }
stopall() {
  [ -n "$PPOLL" ] && { kill $PPOLL 2>/dev/null; wait $PPOLL 2>/dev/null; PPOLL=""; }
  timeout 180 $HB/bin/hbase master stop --shutDownCluster > $O/stop-master-$1.out 2>&1
  for i in $(seq 1 120); do [ -z "$(ps -eo pid,args | awk -v r="$RUN/" '$2 ~ /java$/ && index($0, r) && /HRegionServer|HMaster/ {print $1}')" ] && break; sleep 1; done
  timeout 60 $HB/bin/hbase-daemon.sh stop zookeeper > $O/stop-zk-$1.out 2>&1
  for i in $(seq 1 120); do [ -z "$(rj)" ] && break; sleep 1; done
  for p in $(rj); do log "killing leftover $p: $(ps -o args= -p $p | grep -oE 'proc_[a-z]+')"; kill $p; sleep 10; kill -9 $p 2>/dev/null; done
  log "after stop ($1): java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')] ports left: [$(ss -ltn | grep -E ":($PORTS)\b" | tr '\n' ' ')]"
}
trap 'log "EXIT trap"; stopall final' EXIT
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1)"
df -h /mydata | tail -1; free -g | head -2
log "java before: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
ss -ltn | grep -E ":($PORTS)\b" && { log "FATAL: HBase ports busy"; trap - EXIT; exit 1; }
[ -x $HB/bin/hbase ] || { log "FATAL: no distribution copy at $HB"; trap - EXIT; exit 1; }
rm -rf $RUN/conf; cp -r $HB/conf $RUN/conf
python3 - "$RUN" <<'PY'
import sys; run=sys.argv[1]; p=run+'/conf/hbase-site.xml'; s=open(p).read()
s=s.replace('<value>./tmp</value>','<value>%s/data/tmp</value>'%run)
s=s.replace('<name>hbase.cluster.distributed</name>\n    <value>false</value>','<name>hbase.cluster.distributed</name>\n    <value>true</value>')
props=[('hbase.rootdir','file://%s/data/hbase'%run),('hbase.wal.dir','file://%s/data/wal'%run),
       ('hbase.zookeeper.property.dataDir','%s/data/zk'%run),('hbase.wal.provider','filesystem'),
       # client side, read by `hbase pe` from the same conf dir (B3a): lift the per-server limits
       ('hbase.client.max.perrequest.heapsize','1073741824'),('hbase.client.max.perrequest.rows','1000000')]
add=''.join('  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n'%kv for kv in props)
s=s.replace('</configuration>',add+'</configuration>'); open(p,'w').write(s)
PY
grep -A1 '<name>' $RUN/conf/hbase-site.xml | grep -v '^--'
grep -q '<value>true</value>' $RUN/conf/hbase-site.xml || { log "FATAL: distributed not set"; trap - EXIT; exit 1; }
$HB/bin/hbase version 2>&1 | head -1
md5sum $B/harness/*
JQ='Hadoop:service=HBase,name=RegionServer,sub='
jmx1() { curl -s "http://localhost:16030/jmx?qry=$JQ$1" | python3 -c '
import json,sys
want=("receivedbytes","sentbytes","requestsize_num_ops","requestsize_max","queuesize","numcallsingeneralqueue",
      "putbatch_num_ops","put_num_ops","writerequestcount","totalrequestcount")
b=json.load(sys.stdin)["beans"][0]
print(" ".join("%s=%s"%(k,v) for k,v in sorted(b.items()) if k.lower() in want))'; }
jmx() { local v; for t in 1 2 3 4 5; do v=$(jmx1 $1 2>/dev/null); [ -n "$v" ] && break; sleep 1; done; echo "$v"; }
poll() { while sleep 1; do echo "$(date +%T) $(jmx IPC)"; done; }
shell() { echo "$1" | timeout 300 $HB/bin/hbase shell -n 2>&1; }
waitup() { for i in $(seq 1 90); do shell status > $O/status.out; grep -q ", 1 servers," $O/status.out && return 0; sleep 2; done; return 1; }

runK() {  # tag C B mode(bm|bypass)
  local id=$1 C=$2 BUF=$3 mode=$4 F=$O/$1
  log "=========== $id: C=$C B=$BUF mode=$mode"
  ss -ltn | grep -E ":($PORTS)\b" && { log "FATAL: ports busy before $id"; exit 1; }
  rm -rf $RUN/data $RUN/logs $RUN/pids; mkdir -p $RUN/data $RUN/logs $RUN/pids
  local t0=$(date +%s)
  for d in zookeeper master regionserver; do $HB/bin/hbase-daemon.sh start $d; sleep 2; done
  waitup || { cat $O/status.out; log "FATAL: HBase not up ($id)"; exit 1; }
  log "HBase up after $(( $(date +%s) - t0 )) s: $(grep servers $O/status.out | head -1)"
  for r in master regionserver zookeeper; do p=$(cat $RUN/pids/hbase-$USER-$r.pid); log "$r pid $p: $(ps -o args= -p $p | tr ' ' '\n' | grep -E '^-Xm|GC$' | tr '\n' ' ')"; done
  shell "create 'TestTable', 'info0'" > $F.create; grep -E 'Created table|ERROR' $F.create
  sleep 15   # JMX metrics cache (~10 s): PRE after table creation traffic has been published
  { echo "PRE $(date +%T) IPC $(jmx IPC)"; echo "PRE $(date +%T) Server $(jmx Server)"; } > $F.jmx
  poll > $F.poll & PPOLL=$!
  local ts=$(date +%s)
  if [ $mode = bm ]; then
    HBASE_HEAPSIZE=2g timeout 900 $HB/bin/hbase pe -Dhbase.client.max.submit.heapsize=$C --nomapred \
      --valueSize=10000 --rows=10000 --bufferSize=$BUF sequentialWrite 1 > $F.pe 2>&1
  else
    HBASE_HEAPSIZE=2g timeout 900 $HB/bin/hbase pe -Dhbase.client.max.submit.heapsize=$C --nomapred \
      --valueSize=10000 --rows=9000 --autoFlush=true --multiPut=3000 sequentialWrite 1 > $F.pe 2>&1
  fi
  local rc=$?
  log "pe exit $rc after $(( $(date +%s) - ts )) s"
  sleep 15; kill $PPOLL; wait $PPOLL 2>/dev/null; PPOLL=""   # poll past one JMX cache period
  { echo "POST $(date +%T) IPC $(jmx IPC)"; echo "POST $(date +%T) Server $(jmx Server)"; } >> $F.jmx
  cat $F.jmx
  grep -E 'Finished|Summary|rows|Exception|ERROR' $F.pe | grep -v '^\s*at ' | head -12
  echo "pe retry/exception lines: $(grep -cE 'attempt=[0-9]+/[0-9]+ failed|Exception' $F.pe)"
  echo "polled RequestSize_max max: $(grep -oiE 'RequestSize_max=[0-9]+' $F.poll | cut -d= -f2 | sort -n | tail -1)"
  echo "polled QueueSize max: $(grep -oiE 'QueueSize=[0-9]+' $F.poll | cut -d= -f2 | sort -n | tail -1)"
  shell "count 'TestTable'" > $F.count; grep -E 'row\(s\)' $F.count | tail -1
  echo "RS log pushback/ERROR lines: $(grep -cE 'RegionTooBusyException|CallQueueTooBigException|RequestTooBig|Blocking updates' $RUN/logs/*regionserver*.log) / $(grep -c ' ERROR ' $RUN/logs/*regionserver*.log)"
  mkdir -p $O/logs-$id; cp $RUN/logs/*.log $O/logs-$id/ 2>/dev/null; cp $RUN/logs/*.out $O/logs-$id/ 2>/dev/null
  stopall $id
}
runK K1 1048576 33554432 bm
runK K2 4194304 33554432 bm
runK K3 16777216 33554432 bm
runK K4 67108864 33554432 bm
runK K5 67108864 8388608 bm
runK K6 1048576 0 bypass
du -sh $RUN/data
trap - EXIT
log "after all: java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')] ports left: [$(ss -ltn | grep -E ":($PORTS)\b" | tr '\n' ' ')]"
log "cluster runs done"
