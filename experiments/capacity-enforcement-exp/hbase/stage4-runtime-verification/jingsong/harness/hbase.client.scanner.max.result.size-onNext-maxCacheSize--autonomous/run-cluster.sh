#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A8) on pc99, standalone HBase from a distribution copy.
# On the node: setsid -f bash $R/harness/run-cluster.sh > $R/logs/run-cluster.out 2>&1
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.client.scanner.max.result.size-onNext-maxCacheSize-run1
H=$R/hbase
OUTD=$R/cluster
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs/hbase HBASE_PID_DIR=$R/pids HBASE_HEAPSIZE=2G
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC')] $*"; }
die() { log "FATAL $*"; teardown; exit 1; }
teardown() {
  log "teardown"
  for p in $(ps -eo pid,args | awk '/[S]canCapProbe/{print $1}'); do kill -9 $p 2>/dev/null; done
  if ps -eo args | grep -q '[H]Master'; then $H/bin/stop-hbase.sh 2>&1 | tail -2; fi
  for i in $(seq 1 60); do ps -eo args | grep -q '[H]Master' || break; sleep 2; done
  ps -eo args | grep -q '[H]Master' && { log "HMaster still up, kill"; ps -eo pid,args | awk '/[H]Master/{print $1}' | xargs -r kill -9; }
  log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); ports: $(ss -ltn | grep -cE ':(2181|16000|16010|16020|16030) ')"
}
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
java -version 2>&1
[ "$(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)" = 0 ] || die "java already running"
ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' && die "ports busy"
mkdir -p $OUTD $R/logs/hbase $R/pids $R/probe
# ---- conf (A5)
rm -rf $R/conf $R/client-conf $R/client-conf-4m $R/tmp $R/pids/*
cp -r $H/conf $R/conf
sed -i "s#<value>./tmp</value>#<value>$R/tmp</value>#" $R/conf/hbase-site.xml
grep -A1 hbase.tmp.dir $R/conf/hbase-site.xml
cp -r $R/conf $R/client-conf
printf '\nlogger.atrs.name = org.apache.hadoop.hbase.client.AsyncTableResultScanner\nlogger.atrs.level = DEBUG\n' >> $R/client-conf/log4j2.properties
cp -r $R/client-conf $R/client-conf-4m
sed -i 's#</configuration>#  <property>\n    <name>hbase.client.scanner.max.result.size</name>\n    <value>4194304</value>\n  </property>\n</configuration>#' $R/client-conf-4m/hbase-site.xml
grep -c 'hbase.client.scanner.max.result.size' $R/client-conf/hbase-site.xml $R/client-conf-4m/hbase-site.xml
tail -3 $R/client-conf/log4j2.properties
# ---- start (standalone)
log "start-hbase.sh"
$H/bin/start-hbase.sh 2>&1 | tail -2
for i in $(seq 1 90); do grep -q 'Master has completed initialization' $R/logs/hbase/*master*.log 2>/dev/null && break; sleep 2; done
grep -q 'Master has completed initialization' $R/logs/hbase/*master*.log || die "master not ready"
log "master ready"
ps -eo pid,args | awk '/[H]Master/{print $1}' | while read p; do jcmd $p VM.flags 2>&1 | tr ' ' '\n' | grep -E 'MaxHeapSize|UseConcMarkSweepGC'; done
# ---- load (B3c)
log "PE load"
$H/bin/hbase pe --nomapred --rows=10000 --valueSize=10240 sequentialWrite 1 > $R/logs/pe-load.log 2>&1 || die "PE failed"
tail -3 $R/logs/pe-load.log
echo "flush 'TestTable'" | $H/bin/hbase shell -n > $R/logs/flush.log 2>&1 || die "flush failed"
sleep 5
NREG=$(ls -d $R/tmp/hbase/data/default/TestTable/*/ 2>/dev/null | grep -v '/\.' | wc -l)
log "TestTable regions on disk: $NREG"; du -sh $R/tmp/hbase
find $R/tmp/hbase/data/default/TestTable -path '*info0*' -type f -exec ls -l {} \;
[ "$NREG" = 1 ] || die "TestTable has $NREG regions"
# ---- probe (A6)
cp $R/harness/ScanCapProbe.java $R/probe/
md5sum $R/harness/ScanCapProbe.java
CP="$($H/bin/hbase classpath):$H/lib/client-facing-thirdparty/*"   # A9: add the log4j2 SLF4J binding
echo "$CP" | tr ':' '\n' | grep -c . ; echo "$CP" | tr ':' '\n' | grep -ci 'hadoop-common'
(cd $R/probe && javac -cp "$CP" ScanCapProbe.java) || die "javac"
# A10: finalize pending objects before every histogram (class loading leaves ZipFile inflater streams queued for
# finalization; a live-only histogram still counts them).
histo() { jcmd $1 GC.run > /dev/null 2>&1; jcmd $1 GC.run_finalization > /dev/null 2>&1; jcmd $1 GC.class_histogram > $2 2>&1; }
hist_b() { awk '$4=="[B"{print $3}' "$1"; }
hist_kv() { awk '$4 ~ /^org\.apache\.hadoop\.hbase\..*KeyValue$/ {n+=$2} END{print n+0}' "$1"; }
run_probe() {   # name mode M confdir
  local name=$1 mode=$2 m=$3 cc=$4 o=$OUTD/$1
  log "RUN $name mode=$mode m=$m conf=$(basename $cc)"
  java -Xms512m -Xmx512m -XX:+UseParallelGC -Dlog4j2.configurationFile=file:$cc/log4j2.properties \
    -cp "$cc:$CP:$R/probe" ScanCapProbe $mode $m > $o.probe.out 2>&1 &
  local pid=$! t0=$(date +%s)
  local got_base=0 got_stall=0 got_end=0
  while kill -0 $pid 2>/dev/null; do
    if [ $got_base = 0 ] && grep -q '^PHASE BASELINE' $o.probe.out; then sleep 2; histo $pid $o.base.txt; got_base=1; log "$name base hist"; fi
    if [ $got_stall = 0 ] && grep -qE '^PHASE (STALLED|HOLDING)' $o.probe.out; then sleep 2; histo $pid $o.stall.txt; jstat -gc $pid 1000 10 > $o.jstat.txt 2>&1; got_stall=1; log "$name stall hist + jstat"; fi
    if [ $got_end = 0 ] && grep -q '^PHASE END' $o.probe.out; then sleep 2; histo $pid $o.end.txt; got_end=1; log "$name end hist"; fi
    [ $(( $(date +%s) - t0 )) -gt 240 ] && { log "$name timeout, jstack + kill"; jstack $pid > $o.jstack.txt 2>&1; kill -9 $pid; }
    sleep 0.5
  done
  wait $pid; log "$name exit $?"
  local bb=$(hist_b $o.base.txt) bs=$(hist_b $o.stall.txt) be=$(hist_b $o.end.txt)
  local kb=$(hist_kv $o.base.txt) ks=$(hist_kv $o.stall.txt)
  log "$name SUMMARY B_base=$bb B_stall=$bs B_end=$be dB=$(( ${bs:-0} - ${bb:-0} )) drift=$(( ${be:-0} - ${bb:-0} )) KV_base=$kb KV_stall=$ks nKV=$(( ks - kb ))"
  grep -E '^(KEY|DEBUGENABLED|RPCS_|ROWS|C_PER_ROW|SUMHEAP|EXIT)' $o.probe.out
  grep -m1 'stop prefetching' $o.probe.out
  echo "stop-prefetching lines: $(grep -c 'stop prefetching' $o.probe.out)"
  DRIFT=$(( ${be:-0} - ${bb:-0} ))
}
RUNS="c16m-a:capped:16777216:client-conf c1m-a:capped:1048576:client-conf def-a:capped:-1:client-conf c4m-a:capped:4194304:client-conf uncapped:uncapped:-1:client-conf fileset4m:capped:-1:client-conf-4m c1m-b:capped:1048576:client-conf perscan4m:perscan:4194304:client-conf c16m-b:capped:16777216:client-conf c4m-b:capped:4194304:client-conf def-b:capped:-1:client-conf"
REPEAT=""
for spec in $RUNS; do
  IFS=: read name mode m cc <<< "$spec"
  run_probe $name $mode $m $R/$cc
  if [ "$DRIFT" -lt -2097152 ]; then log "$name drift $DRIFT < -2 MiB: repeat at the end"; REPEAT="$REPEAT $spec"; fi
  ps -eo args | grep -q '[H]Master' || die "HMaster died"
done
for spec in $REPEAT; do
  IFS=: read name mode m cc <<< "$spec"
  run_probe $name-r $mode $m $R/$cc
done
grep -hE 'ABORT|session expired|OutOfMemory' $R/logs/hbase/*.log | head -5
log "runs done"
teardown
log "done"
