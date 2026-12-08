#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A7) on pc99: HBase 2.6.7 pseudo-distributed on the local FS (HBase-managed ZooKeeper,
# HMaster, one HRegionServer; separate JVMs started with hbase-daemon.sh, no ssh to localhost), HBASE_HEAPSIZE=2G.
# Client: hbase pe --nomapred sequentialWrite 8 (8 threads, 8 connections, one BufferedMutator each), 10,000 rows of
# 10,000-byte values per thread; the tested key is passed with -D (client-only; no daemon restart between values).
# Usage on the node: setsid -f bash $B/harness/cluster-run.sh > $B/cluster/cluster-run.nohup 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
B=/mydata/jingsong-s4-hbase/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest-run1
RUN=$B/cluster; HB=$RUN/hbase; O=$RUN/out
mkdir -p $O
exec > >(tee -a $O/cluster-run.log) 2>&1
export HBASE_CONF_DIR=$RUN/conf HBASE_LOG_DIR=$RUN/logs HBASE_PID_DIR=$RUN/pids HBASE_HEAPSIZE=2G HBASE_MANAGES_ZK=true
PORTS='2181|16000|16010|16020|16030'
JSTAT=$JAVA_HOME/bin/jstat
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
die() { log "FATAL: $*"; exit 1; }
HELPERS=""; PEPID=""
rj() { ps -eo pid,args | awk -v r="$RUN/" '$2 ~ /java$/ && index($0, r) {print $1}'; }
killhelpers() { for p in $HELPERS; do kill $p 2>/dev/null; done; sleep 1; for p in $HELPERS; do kill -9 $p 2>/dev/null; wait $p 2>/dev/null; done; HELPERS=""; }
cleanup() {
  log "teardown"
  killhelpers
  [ -n "$PEPID" ] && kill -0 $PEPID 2>/dev/null && { log "killing client $PEPID"; kill -9 $PEPID; }
  for p in $(ps -eo pid,args | awk '$2 ~ /java$/ && /PerformanceEvaluation/ {print $1}'); do log "killing PE JVM $p"; kill -9 $p; done
  if [ -x $HB/bin/hbase ]; then
    timeout 180 $HB/bin/hbase master stop --shutDownCluster > $O/stop-master.out 2>&1
    for i in $(seq 1 150); do [ -z "$(ps -eo pid,args | awk -v r="$RUN/" '$2 ~ /java$/ && index($0, r) && /HRegionServer|HMaster/ {print $1}')" ] && break; sleep 1; done
    timeout 60 $HB/bin/hbase-daemon.sh stop zookeeper > $O/stop-zk.out 2>&1
  fi
  for i in $(seq 1 120); do [ -z "$(rj)" ] && break; sleep 1; done
  for p in $(rj); do log "killing leftover $p: $(ps -o args= -p $p | grep -oE 'proc_[a-z]+' )"; kill $p; sleep 10; kill -9 $p 2>/dev/null; done
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
  log "ports left: [$(ss -ltn | grep -E ":($PORTS)\b" | tr '\n' ' ')]"
  log "user processes: $(ps -u $USER -o pid=,args= | grep -vE 'sshd|bash|ps -u|grep|tee|sleep' | tr '\n' ';')"
}
trap cleanup EXIT
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1)"
df -h /mydata | tail -1; free -g | head -2
log "java before: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
ss -ltn | grep -E ":($PORTS)\b" && die "HBase ports busy"
[ -d $HB ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $HB
rm -rf $RUN/conf; cp -r $HB/conf $RUN/conf
python3 - "$RUN" <<'PY'
import sys; run=sys.argv[1]; p=run+'/conf/hbase-site.xml'; s=open(p).read()
s=s.replace('<value>./tmp</value>','<value>%s/tmp</value>'%run)
s=s.replace('<name>hbase.cluster.distributed</name>\n    <value>false</value>','<name>hbase.cluster.distributed</name>\n    <value>true</value>')
add=''.join('  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n'%kv for kv in
  [('hbase.rootdir','file://%s/hbase-root'%run),('hbase.wal.dir','file://%s/hbase-wal'%run),
   ('hbase.zookeeper.quorum','localhost'),('hbase.zookeeper.property.dataDir','%s/zk'%run)])
s=s.replace('</configuration>',add+'</configuration>'); open(p,'w').write(s)
PY
grep -A1 '<name>' $RUN/conf/hbase-site.xml | grep -v '^--'
grep -q '<value>true</value>' $RUN/conf/hbase-site.xml || die "distributed not set"
echo "client keys under test in daemon conf: $(grep -c '<name>hbase.client.max' $RUN/conf/hbase-site.xml)"
mkdir -p $RUN/logs $RUN/pids $RUN/tmp $RUN/zk $RUN/hbase-root $RUN/hbase-wal
$HB/bin/hbase version 2>&1 | head -1
md5sum $B/harness/*
t0=$(date +%s)
for d in zookeeper master regionserver; do $HB/bin/hbase-daemon.sh start $d; sleep 2; done
waitservers() { for i in $(seq 1 90); do echo status | $HB/bin/hbase shell -n > $O/status.out 2>&1; grep -q ", $1 servers," $O/status.out && return 0; sleep 2; done; return 1; }
waitservers 1 || { cat $O/status.out; die "HBase not up"; }
log "HBase up after $(( $(date +%s) - t0 )) s: $(grep servers $O/status.out | head -1)"
for r in master regionserver zookeeper; do pf=$RUN/pids/hbase-$USER-$r.pid; p=$(cat $pf); log "$r pid $p: $(ps -o args= -p $p | tr ' ' '\n' | grep -E '^-Xm|GC$' | tr '\n' ' ')"; done
RSPID=$(cat $RUN/pids/hbase-$USER-regionserver.pid)
# RS /jmx (values refreshed about every 10 s): IPC bean (RequestSize_*, queueSize, receivedBytes) and rpcMultiRequestCount
jmx1() { curl -s "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC" | python3 -c 'import json,sys; b=json.load(sys.stdin)["beans"][0]; print(" ".join("%s=%s"%(k,v) for k,v in sorted(b.items()) if k.lower() in ("receivedbytes","requestsize_num_ops","requestsize_max","requestsize_min","queuesize")))';
         curl -s "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server" | python3 -c 'import json,sys; b=json.load(sys.stdin)["beans"][0]; print("rpcMultiRequestCount=%s"%b["rpcMultiRequestCount"])'; }
jmx() { local v; for t in 1 2 3 4 5; do v=$(jmx1 2>/dev/null | tr '\n' ' '); [ "$(echo $v | wc -w)" -ge 6 ] && break; sleep 1; done; echo "$v"; }
poll() { while sleep 1; do echo "$(date +%T) $(jmx) VmRSS_kB=$(awk '/VmRSS/{print $2}' /proc/$RSPID/status)"; done; }
shell() { echo "$1" | timeout 600 $HB/bin/hbase shell -n 2>&1; }
RSLOG() { ls $RUN/logs/hbase-*-regionserver-*.log; }
errcount() { grep -cE 'RegionTooBusyException|CallQueueTooBigException|RequestTooBig|Over memstore limit|Blocking updates' $(RSLOG); }
log "idle baseline 30 s"
sleep 15
{ echo "IDLE_BEFORE $(date +%T) $(jmx)"; poll & P=$!; sleep 30; kill $P; wait $P 2>/dev/null; echo "IDLE_AFTER $(date +%T) $(jmx)"; } > $O/idle.txt
cat $O/idle.txt | sed -n '1p;$p'
PEBASE='-Dhbase.client.max.submit.heapsize=1073741824 -Dhbase.client.max.perrequest.rows=1000000'
SP='--splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'
runPE() {  # id L peopts...
  local id=$1 L=$2; shift 2
  local F=$O/$id
  log "=== $id: L=$L pe opts: $*"
  shell "disable 'TestTable'; drop 'TestTable'" > $F.drop.out
  local e0=$(errcount)
  { echo "BEFORE $(date +%T) $(jmx)"; } > $F.jmx
  poll > $F.poll & HELPERS="$!"
  $JSTAT -gc $RSPID 1000 > $F.rs-jstat 2>&1 & HELPERS="$HELPERS $!"
  local ts=$(date +%s)
  timeout 1200 $HB/bin/hbase pe -Dhbase.client.max.perrequest.heapsize=$L $PEBASE --nomapred --valueSize=10000 --rows=10000 $SP "$@" sequentialWrite 8 > $F.pe.log 2>&1 &
  PEPID=$!
  local jp=""
  for i in $(seq 1 100); do jp=$(ps -eo pid,args | awk '$2 ~ /java$/ && /PerformanceEvaluation/ {print $1}' | head -1); [ -n "$jp" ] && break; sleep 0.1; done
  log "PE wrapper $PEPID, JVM $jp: $(ps -o args= -p $jp 2>/dev/null | tr ' ' '\n' | grep -E '^-Xm|^-Dhbase.client|GC$' | tr '\n' ' ')"
  wait $PEPID; local rc=$?; PEPID=""
  log "client exit $rc after $(( $(date +%s) - ts )) s; RS pushback lines in this run: $(( $(errcount) - e0 ))"
  sleep 30
  killhelpers
  { echo "AFTER $(date +%T) $(jmx)"; echo "EXIT $rc"; } >> $F.jmx
  grep -E 'Finished class|Finished .* rows' $F.pe.log | head -10
  echo "client retry/exception lines: $(grep -cE 'attempt=[0-9]+/[0-9]+|Exception' $F.pe.log)"
  shell "count 'TestTable', INTERVAL => 100000, CACHE => 1000" > $F.count.out
  echo "COUNT $(grep -oE '^[0-9]+ row\(s\)' $F.count.out | tail -1)" | tee -a $F.jmx
  cat $F.jmx
  echo "polled RequestSize_max max: $(grep -oiE 'RequestSize_max=[0-9]+' $F.poll | cut -d= -f2 | sort -n | tail -1); queueSize max: $(grep -oE 'queueSize=[0-9]+' $F.poll | cut -d= -f2 | sort -n | tail -1)"
}
runPE L262144 262144 --autoFlush=false --bufferSize=67108864
runPE L1048576 1048576 --autoFlush=false --bufferSize=67108864
runPE L4194304 4194304 --autoFlush=false --bufferSize=67108864
runPE L16777216 16777216 --autoFlush=false --bufferSize=67108864
runPE CALL262144 262144 --autoFlush=true --multiPut=1000 --bufferSize=67108864
runPE CBUF16777216 16777216 --autoFlush=false --bufferSize=2097152
shell "disable 'TestTable'; drop 'TestTable'" > $O/final-drop.out
log "RS log totals: $(grep -cE 'RegionTooBusyException|CallQueueTooBigException|RequestTooBig|Over memstore limit|Blocking updates' $(RSLOG)) pushback, $(grep -c ' ERROR ' $(RSLOG)) ERROR"
du -sh $RUN/hbase-root $RUN/hbase-wal
log "cluster runs done"
