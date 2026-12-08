#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A6) on pc99: HBase 2.6.7 pseudo-distributed on local FS (HBase-managed ZK, master,
# 1 RegionServer; a second RegionServer for E), daemons started with hbase-daemon.sh (no ssh to localhost).
# Client: hbase pe (one thread, --nomapred, --autoFlush=false, 64 MiB write buffer, 10,240-byte values, 20,000 rows).
# Usage on the node: setsid -f bash $B/harness/cluster-run.sh > $B/cluster-run.nohup 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
B=/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-run1
RUN=$B/cluster; HB=$RUN/hbase; O=$RUN/out
mkdir -p $O
exec > >(tee -a $O/cluster-run.log) 2>&1
export HBASE_CONF_DIR=$RUN/conf HBASE_LOG_DIR=$RUN/logs HBASE_PID_DIR=$RUN/pids HBASE_HEAPSIZE=2G HBASE_MANAGES_ZK=true
PORTS='2181|16000|16010|16020|16021|16030|16031'
JCMD=$JAVA_HOME/bin/jcmd; JSTAT=$JAVA_HOME/bin/jstat
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
die() { log "FATAL: $*"; exit 1; }
HELPERS=""; PEPID=""
rj() { ps -eo pid,args | awk -v r="$RUN/" '$2 ~ /java$/ && index($0, r) {print $1}'; }
killhelpers() { for p in $HELPERS; do kill $p 2>/dev/null; done; sleep 1; for p in $HELPERS; do kill -9 $p 2>/dev/null; wait $p 2>/dev/null; done; HELPERS=""; }
cleanup() {
  log "teardown"
  killhelpers
  [ -n "$PEPID" ] && kill -0 $PEPID 2>/dev/null && { log "killing client $PEPID"; kill -9 $PEPID; }
  if [ -x $HB/bin/hbase ]; then
    timeout 120 $HB/bin/local-regionservers.sh stop 1 > $O/stop-rs1.out 2>&1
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
  [('hbase.rootdir','file://%s/rootdir'%run),('hbase.zookeeper.property.dataDir','%s/zk'%run)])
s=s.replace('</configuration>',add+'</configuration>'); open(p,'w').write(s)
PY
grep -A1 '<name>' $RUN/conf/hbase-site.xml | grep -v '^--'
grep -q '<value>true</value>' $RUN/conf/hbase-site.xml || die "distributed not set"
echo "client keys under test in daemon conf: $(grep -c '<name>hbase.client.max' $RUN/conf/hbase-site.xml)"
mkdir -p $RUN/logs $RUN/pids $RUN/tmp $RUN/zk $RUN/rootdir $RUN/probe
$HB/bin/hbase version 2>&1 | head -1
ls $HB/lib | grep hbase-mapreduce
md5sum $B/harness/*
CPI="$($HB/bin/hbase --internal-classpath classpath)"
(cd $B/harness && javac -cp "$CPI" -d $RUN/probe CapAdmin.java) || die "javac failed"
export HBASE_CLASSPATH=$RUN/probe
t0=$(date +%s)
for d in zookeeper master regionserver; do $HB/bin/hbase-daemon.sh start $d; sleep 2; done
waitservers() {  # $1 = number of live RS
  for i in $(seq 1 90); do echo status | $HB/bin/hbase shell -n > $O/status.out 2>&1; grep -q ", $1 servers," $O/status.out && return 0; sleep 2; done; return 1; }
waitservers 1 || { cat $O/status.out; die "HBase not up"; }
log "HBase up after $(( $(date +%s) - t0 )) s: $(grep servers $O/status.out | head -1)"
for r in master regionserver zookeeper; do pf=$RUN/pids/hbase-$USER-$r.pid; p=$(cat $pf); log "$r pid $p: $(ps -o args= -p $p | tr ' ' '\n' | grep -E '^-Xm|GC$' | tr '\n' ' ')"; done

# A5: /jmx values are refreshed about every 10 s; reads are spaced by 15 s from the client run; empty answers retried.
jmx1() { curl -s "http://localhost:$1/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC" | python3 -c 'import json,sys; b=json.load(sys.stdin)["beans"][0]; print(" ".join("%s=%s"%(k,v) for k,v in sorted(b.items()) if k.lower() in ("receivedbytes","requestsize_num_ops","requestsize_max","requestsize_min")))';
         curl -s "http://localhost:$1/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server" | python3 -c 'import json,sys; b=json.load(sys.stdin)["beans"][0]; print("rpcMultiRequestCount=%s"%b["rpcMultiRequestCount"])'; }
jmx() { local v; for t in 1 2 3 4 5; do v=$(jmx1 $1 2>/dev/null | tr '\n' ' '); [ "$(echo $v | wc -w)" -ge 5 ] && break; sleep 1; done; echo "$v"; }
poll() { while sleep 1; do echo "$(date +%T) 16030 $(jmx 16030)"; [ "$1" = 2 ] && echo "$(date +%T) 16031 $(jmx 16031)"; done; }
admin() { $HB/bin/hbase CapAdmin "$1" > $O/admin-$1-$2.out 2>&1; grep -E '^(REGION|SPLITPOLICY|SERVERS|move|balancer)|Exception' $O/admin-$1-$2.out; }
RSLOGS() { ls $RUN/logs/hbase-*-regionserver-*.log; }
errcount() { cat $(RSLOGS) | grep -cE 'RegionTooBusyException|CallQueueTooBigException|RequestTooBig|Over memstore limit|Blocking updates'; }
admin create1 init
log "idle baseline 30 s"
sleep 15
{ echo "IDLE_BEFORE $(date +%T) $(jmx 16030)"; sleep 30; echo "IDLE_AFTER $(date +%T) $(jmx 16030)"; } | tee $O/idle-16030.txt
PEARGS='--nomapred --autoFlush=false --bufferSize=67108864 --valueSize=10240 --rows=20000 --table=SubmitCap --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'
runPE() {  # id nrs nmt(1/0) peopts cmd -Dkey=value...
  local id=$1 nrs=$2 nmt=$3 peopts=$4 cmd=$5; shift 5
  local F=$O/$id
  log "=== $id: nrs=$nrs nmt=$nmt HBASE_PE_OPTS='$peopts' $cmd $*"
  if [ $nrs = 2 ]; then admin create2 $id; else admin create1 $id; fi
  local e0=$(errcount)
  sleep 15
  { echo "BEFORE $(date +%T) 16030 $(jmx 16030)"; [ $nrs = 2 ] && echo "BEFORE $(date +%T) 16031 $(jmx 16031)"; } > $F.jmx
  poll $nrs > $F.poll & HELPERS="$!"
  local ts=$(date +%s)
  HBASE_PE_OPTS="$peopts" timeout 900 $HB/bin/hbase pe "$@" $PEARGS $cmd 1 > $F.pe.log 2>&1 &
  PEPID=$!
  local jp=""
  for i in $(seq 1 100); do jp=$(ps -eo pid,args | awk '$2 ~ /java$/ && /PerformanceEvaluation/ {print $1}' | head -1); [ -n "$jp" ] && break; sleep 0.1; done
  log "PE wrapper $PEPID, JVM $jp: $(ps -o args= -p $jp 2>/dev/null | tr ' ' '\n' | grep -E '^-Xm|^-XX:(MaxDirect|NativeMemory)|GC$' | tr '\n' ' ')"
  if [ -n "$jp" ]; then
    $JSTAT -gc $jp 1000 > $F.jstat 2>&1 & HELPERS="$HELPERS $!"
    if [ $nmt = 1 ]; then
      ( while kill -0 $jp 2>/dev/null; do echo "$(date +%T.%3N) $($JCMD $jp VM.native_memory summary 2>/dev/null | grep -A1 -E '^-\s+Internal' | tr -s ' \n' ' ')"; done ) > $F.nmt 2>&1 &
      HELPERS="$HELPERS $!"
    fi
  fi
  wait $PEPID; local rc=$?; PEPID=""
  log "client exit $rc after $(( $(date +%s) - ts )) s; RS log pushback lines in this run: $(( $(errcount) - e0 ))"
  sleep 15
  killhelpers
  { echo "AFTER $(date +%T) 16030 $(jmx 16030)"; [ $nrs = 2 ] && echo "AFTER $(date +%T) 16031 $(jmx 16031)"; } >> $F.jmx
  echo "EXIT $rc" >> $F.jmx
  grep -E 'Finished class|Finished .* rows|OutOfDirectMemoryError' $F.pe.log | head -5
  echo "client retry/exception lines: $(grep -cE 'attempt=[0-9]+/[0-9]+|Exception' $F.pe.log); OutOfDirectMemoryError lines: $(grep -c OutOfDirectMemoryError $F.pe.log)"
  cat $F.jmx
  for port in 16030 16031; do echo "polled $port RequestSize_max max: $(grep " $port " $F.poll | grep -oiE 'RequestSize_max=[0-9]+' | cut -d= -f2 | sort -n | tail -1)"; done
  [ -s $F.nmt ] && echo "NMT samples: $(wc -l < $F.nmt)"
}
CK='-Dhbase.client.max.perrequest.heapsize=1073741824 -Dhbase.client.max.perrequest.rows=1000000'
NMTOPTS='-Xmx1g -XX:MaxDirectMemorySize=512m -XX:NativeMemoryTracking=summary'
FOPTS='-Xmx1g -XX:MaxDirectMemorySize=48m'
runPE A 1 1 "$NMTOPTS" sequentialWrite -Dhbase.client.max.submit.heapsize=1048576 $CK
runPE B 1 1 "$NMTOPTS" sequentialWrite -Dhbase.client.max.submit.heapsize=4194304 $CK
runPE C 1 1 "$NMTOPTS" sequentialWrite -Dhbase.client.max.submit.heapsize=16777216 $CK
runPE D 1 1 "$NMTOPTS" sequentialWrite -Dhbase.client.max.submit.heapsize=1073741824 $CK
runPE F16 1 0 "$FOPTS" sequentialWrite -Dhbase.client.max.submit.heapsize=16777216 $CK
runPE F1G 1 0 "$FOPTS" sequentialWrite -Dhbase.client.max.submit.heapsize=1073741824 $CK
log "E: second RegionServer"
$HB/bin/local-regionservers.sh start 1
waitservers 2 || { cat $O/status.out; die "second RS not up"; }
log "2 RS up: $(grep servers $O/status.out | head -1)"
runPE E4 2 1 "$NMTOPTS" randomWrite -Dhbase.client.max.submit.heapsize=4194304
runPE E1G 2 1 "$NMTOPTS" randomWrite -Dhbase.client.max.submit.heapsize=1073741824
admin regions end
log "RS log totals: $(for f in $(RSLOGS); do echo "$(basename $f): $(grep -cE 'RegionTooBusyException|CallQueueTooBigException|RequestTooBig|Over memstore limit|Blocking updates' $f) pushback, $(grep -c ' ERROR ' $f) ERROR;"; done)"
du -sh $RUN/rootdir
log "cluster runs done"
