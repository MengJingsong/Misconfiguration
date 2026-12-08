#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A6) on pc99: HBase 2.6.7 pseudo-distributed on local FS (HBase-managed ZK, master,
# 1 RegionServer; a second RegionServer for K8), daemons started with hbase-daemon.sh (no ssh to localhost).
# Usage on the node: setsid -f bash $B/harness/cluster-run.sh > $B/cluster-run.nohup 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
B=/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit-run1
RUN=$B/cluster; HB=$RUN/hbase; O=$RUN/out
mkdir -p $O
exec > >(tee -a $O/cluster-run.log) 2>&1
export HBASE_CONF_DIR=$RUN/conf HBASE_LOG_DIR=$RUN/logs HBASE_PID_DIR=$RUN/pids HBASE_HEAPSIZE=2g HBASE_MANAGES_ZK=true
PORTS='2181|16000|16010|16020|16021|16030|16031'
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
die() { log "FATAL: $*"; exit 1; }
CPID=""; PPID1=""
rj() { ps -eo pid,args | awk -v r="$RUN/" '$2 ~ /java$/ && index($0, r) {print $1}'; }
cleanup() {
  log "teardown"
  [ -n "$PPID1" ] && kill $PPID1 2>/dev/null
  [ -n "$CPID" ] && kill -0 $CPID 2>/dev/null && { log "killing client $CPID"; kill -9 $CPID; }
  if [ -x $HB/bin/hbase ]; then
    timeout 120 $HB/bin/local-regionservers.sh stop 1 > $O/stop-rs1.out 2>&1
    timeout 180 $HB/bin/hbase master stop --shutDownCluster > $O/stop-master.out 2>&1
    for i in $(seq 1 120); do [ -z "$(ps -eo pid,args | awk -v r="$RUN/" '$2 ~ /java$/ && index($0, r) && /HRegionServer|HMaster/ {print $1}')" ] && break; sleep 1; done
    timeout 60 $HB/bin/hbase-daemon.sh stop zookeeper > $O/stop-zk.out 2>&1
  fi
  for i in $(seq 1 120); do [ -z "$(rj)" ] && break; sleep 1; done
  for p in $(rj); do log "killing leftover $p: $(ps -o args= -p $p | grep -oE 'proc_[a-z]+' )"; kill $p; sleep 10; kill -9 $p 2>/dev/null; done
  log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
  log "ports left: [$(ss -ltn | grep -E ":($PORTS)\b" | tr '\n' ' ')]"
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
  [('hbase.rootdir','file://%s/rootdir'%run),('hbase.zookeeper.property.dataDir','%s/zk'%run)])
s=s.replace('</configuration>',add+'</configuration>'); open(p,'w').write(s)
PY
grep -A1 '<name>' $RUN/conf/hbase-site.xml | grep -v '^--'
grep -q '<value>true</value>' $RUN/conf/hbase-site.xml || die "distributed not set"
echo "hbase.client.max keys in daemon conf: $(grep -c 'hbase.client.max' $RUN/conf/hbase-site.xml)"
mkdir -p $RUN/logs $RUN/pids $RUN/tmp $RUN/zk $RUN/rootdir $RUN/probe
$HB/bin/hbase version 2>&1 | head -1
md5sum $B/harness/*
CPI="$($HB/bin/hbase --internal-classpath classpath)"
(cd $B/harness && javac -cp "$CPI" -d $RUN/probe SubmitCapProbe.java CapAdmin.java) || die "javac failed"
ls -R $RUN/probe | grep class
export HBASE_CLASSPATH=$RUN/probe
t0=$(date +%s)
for d in zookeeper master regionserver; do $HB/bin/hbase-daemon.sh start $d; sleep 2; done
waitservers() {  # $1 = number of live RS
  for i in $(seq 1 90); do echo status | $HB/bin/hbase shell -n > $O/status.out 2>&1; grep -q ", $1 servers," $O/status.out && return 0; sleep 2; done; return 1; }
waitservers 1 || { cat $O/status.out; die "HBase not up"; }
log "HBase up after $(( $(date +%s) - t0 )) s: $(grep servers $O/status.out | head -1)"
for r in master regionserver zookeeper; do pf=$RUN/pids/hbase-$USER-$r.pid; p=$(cat $pf); log "$r pid $p: $(ps -o args= -p $p | tr ' ' '\n' | grep -E '^-Xm|GC$' | tr '\n' ' ')"; done

JMXQ='qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'
# defect 1 fix (2026-12-08): the /jmx values are cached by the metrics source for ~10 s, so reads are spaced by 15 s
# from the client run, and an empty answer is retried (attempt 1 read stale or empty values).
jmx1() { curl -s "http://localhost:$1/jmx?$JMXQ" | python3 -c 'import json,sys; b=json.load(sys.stdin)["beans"][0]; print(" ".join("%s=%s"%(k,v) for k,v in sorted(b.items()) if k.lower() in ("receivedbytes","sentbytes","requestsize_num_ops","requestsize_max","queuesize","numcallsingeneralqueue")))'; }
jmx() { local v; for t in 1 2 3 4 5; do v=$(jmx1 $1 2>/dev/null); [ -n "$v" ] && break; sleep 1; done; echo "$v"; }
poll() { while sleep 1; do echo "$(date +%T) 16030 $(jmx 16030)"; [ "$1" = 2 ] && echo "$(date +%T) 16031 $(jmx 16031)"; done; }
admin() { $HB/bin/hbase CapAdmin "$@" > $O/admin-$1-$2.out 2>&1; grep -E '^(REGION|SPLITPOLICY|SERVERS|move|balancer)|Exception' $O/admin-$1-$2.out; }
admin create1 init
log "idle baseline 60 s"
{ echo "IDLE_BEFORE $(date +%T) $(jmx 16030)"; sleep 60; echo "IDLE_AFTER $(date +%T) $(jmx 16030)"; } | tee $O/idle-16030.txt
RSLOGS() { ls $RUN/logs/hbase-*-regionserver-*.log; }
errcount() { cat $(RSLOGS) | grep -cE 'RegionTooBusyException|CallQueueTooBigException|RequestTooBig|Over memstore limit|Blocking updates'; }
runK() {  # id nrs mode n W buckets keys...
  local id=$1 nrs=$2; shift 2
  local F=$O/k$id
  log "=== K$id: $*"
  local e0=$(errcount)
  sleep 15   # defect 1 fix: let the JMX cache expire after the previous truncate
  { echo "BEFORE $(date +%T) 16030 $(jmx 16030)"; [ $nrs = 2 ] && echo "BEFORE $(date +%T) 16031 $(jmx 16031)"; } > $F.jmx
  poll $nrs > $F.poll & PPID1=$!
  local ts=$(date +%s)
  HBASE_OPTS="-Xmx2g" timeout 600 $HB/bin/hbase org.apache.hadoop.hbase.client.SubmitCapProbe "$@" > $F.out 2>&1
  local rc=$?
  sleep 15; kill $PPID1; wait $PPID1 2>/dev/null; PPID1=""   # defect 1 fix: poller runs past one JMX cache period
  { echo "AFTER $(date +%T) 16030 $(jmx 16030)"; [ $nrs = 2 ] && echo "AFTER $(date +%T) 16031 $(jmx 16031)"; } >> $F.jmx
  log "client exit $rc after $(( $(date +%s) - ts )) s; RS log pushback lines in this run: $(( $(errcount) - e0 ))"
  grep -E '^(CONF|h=|MUTATOR|multiCalls)' $F.out
  echo "client retry/exception lines: $(grep -cE 'attempt=[0-9]+/[0-9]+ failed|Exception' $F.out)"
  cat $F.jmx
  echo "polled RequestSize_max max: $(grep -oiE 'RequestSize_max=[0-9]+' $F.poll | cut -d= -f2 | sort -n | tail -1)"
}
CK='hbase.client.max.perrequest.heapsize=1073741824 hbase.client.max.perrequest.rows=10000000'
runK 1 1 bm 26000 10000 536870912 1 hbase.client.max.submit.heapsize=1048576 $CK;  admin truncate1 k1
runK 2 1 bm 26000 10000 536870912 1 hbase.client.max.submit.heapsize=4194304 $CK;  admin truncate1 k2
runK 3 1 bm 26000 10000 536870912 1 hbase.client.max.submit.heapsize=16777216 $CK; admin truncate1 k3
runK 4 1 bm 26000 10000 536870912 1 hbase.client.max.submit.heapsize=67108864 $CK; admin truncate1 k4
runK 5 1 bm 26000 10000 536870912 1 hbase.client.max.submit.heapsize=67108864;     admin truncate1 k5
runK 6a 1 bm 8160 10000 4194304 1 hbase.client.max.submit.heapsize=1073741824 $CK;  admin truncate1 k6a
runK 6b 1 bm 8160 10000 16777216 1 hbase.client.max.submit.heapsize=1073741824 $CK; admin truncate1 k6b
runK 7 1 putlist 2000 10000 0 1 hbase.client.max.submit.heapsize=1048576;          admin truncate1 k7
log "K8: second RegionServer"
$HB/bin/local-regionservers.sh start 1
waitservers 2 || { cat $O/status.out; die "second RS not up"; }
log "2 RS up: $(grep servers $O/status.out | head -1)"
admin create2 k8
runK 8a 2 bm 26000 10000 536870912 2;                                     admin truncate2 k8a
runK 8b 2 bm 26000 10000 536870912 2 hbase.client.max.submit.heapsize=67108864; admin truncate2 k8b
runK 8c 2 bm 26000 10000 536870912 2 hbase.client.max.submit.heapsize=1048576;  admin regions k8c
log "RS log totals: $(for f in $(RSLOGS); do echo "$(basename $f): $(grep -cE 'RegionTooBusyException|CallQueueTooBigException|RequestTooBig|Over memstore limit|Blocking updates' $f) pushback, $(grep -c ' ERROR ' $f) ERROR;"; done)"
du -sh $RUN/rootdir
log "cluster runs done"
