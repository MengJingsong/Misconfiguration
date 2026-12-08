#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A8) on pc75: standalone HBase from a distribution copy, client probe JVMs.
# On the node: setsid -f bash $R/harness/run-cluster.sh > $R/logs/run-cluster.out 2>&1
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize-run1
H=$R/hbase
OUTD=$R/cluster
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs/hbase HBASE_PID_DIR=$R/pids HBASE_HEAPSIZE=2g
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC')] $*"; }
die() { log "FATAL $*"; teardown; exit 1; }
teardown() {
  log "teardown"
  for p in $(ps -eo pid,args | awk '/[P]refetchProbe/{print $1}'); do kill -9 $p 2>/dev/null; done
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
[ -x $H/bin/hbase ] || die "no distribution copy at $H"
mkdir -p $OUTD $R/logs/hbase $R/pids $R/probe
# ---- conf (A5): shipped conf, absolute hbase.tmp.dir; the key is never set in the conf dir
rm -rf $R/conf $R/tmp $R/pids/*
cp -r $H/conf $R/conf
sed -i "s#<value>./tmp</value>#<value>$R/tmp</value>#" $R/conf/hbase-site.xml
grep -A1 hbase.tmp.dir $R/conf/hbase-site.xml
grep -c 'hbase.client.scanner' $R/conf/hbase-site.xml
# ---- start (standalone)
log "start-hbase.sh (HBASE_HEAPSIZE=$HBASE_HEAPSIZE)"
$H/bin/start-hbase.sh 2>&1 | tail -2
for i in $(seq 1 90); do grep -q 'Master has completed initialization' $R/logs/hbase/*master*.log 2>/dev/null && break; sleep 2; done
grep -q 'Master has completed initialization' $R/logs/hbase/*master*.log || die "master not ready"
log "master ready"
ps -eo pid,args | awk '/[H]Master/{print $1}' | while read p; do jcmd $p VM.flags 2>&1 | tr ' ' '\n' | grep -E 'MaxHeapSize|UseConcMarkSweepGC'; done
# ---- load (B3c as amended A5: one region kept by DisabledRegionSplitPolicy)
log "PE load"
$H/bin/hbase pe --nomapred --oneCon=true --valueSize=1024 --rows=400000 --table=pf \
  --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1 > $R/logs/pe-load.log 2>&1 || die "PE failed"
grep -E 'Finished|Elapsed|rows' $R/logs/pe-load.log | tail -3
printf "flush 'pf'\nmajor_compact 'pf'\n" | $H/bin/hbase shell -n > $R/logs/flush-compact.log 2>&1 || die "flush/compact failed"
for i in $(seq 1 60); do
  sleep 5
  st=$(echo "compaction_state 'pf'" | $H/bin/hbase shell -n 2>/dev/null | grep -oE 'NONE|MAJOR|MINOR|MAJOR_AND_MINOR' | head -1)
  log "compaction_state $st"; [ "$st" = NONE ] && break
done
[ "$st" = NONE ] || die "compaction not finished"
sleep 5
NREG=$(ls -d $R/tmp/hbase/data/default/pf/*/ 2>/dev/null | grep -v '/\.' | wc -l)
log "pf regions on disk: $NREG"; du -sh $R/tmp/hbase $R
find $R/tmp/hbase/data/default/pf -path '*info0*' -type f -exec ls -l {} \;
echo "describe 'pf'" | $H/bin/hbase shell -n 2>&1 | grep -iE 'SPLIT_POLICY|info0' | head -3
[ "$NREG" = 1 ] || die "pf has $NREG regions"
# ---- probe (A6)
cp $R/harness/PrefetchProbe.java $R/probe/
md5sum $R/harness/PrefetchProbe.java
CP="$($H/bin/hbase classpath):$H/lib/client-facing-thirdparty/*"
(cd $R/probe && javac -cp "$CP" PrefetchProbe.java) || die "javac"
histo() { jcmd $1 GC.run > /dev/null 2>&1; jcmd $1 GC.run_finalization > /dev/null 2>&1; jcmd $1 GC.class_histogram > $2 2>&1; }
hist_b() { awk '$4=="[B"{print $3}' "$1"; }
hist_tot() { awk '$1=="Total"{print $3}' "$1"; }
hist_kv() { awk '$4=="org.apache.hadoop.hbase.NoTagsKeyValue"{print $2}' "$1"; }
run_probe() {   # name m async scan
  local name=$1 m=$2 async=$3 scan=$4 o=$OUTD/$1
  log "RUN $name m=$m async=$async scan=$scan"
  java -Xmx2g -XX:+UseG1GC -Dm=$m -Dasync=$async -Dscan=$scan -cp "$R/probe:$CP" PrefetchProbe > $o.probe.out 2>&1 &
  local pid=$! t0=$(date +%s) ts=0
  jstat -gc $pid 1000 > $o.jstat.txt 2>&1 &
  local jpid=$!
  local got_base=0 got_s1=0 got_s2=0 got_end=0 d1=0 d2=0 d3=0
  : > $o.rss.txt
  while kill -0 $pid 2>/dev/null; do
    echo "$(date +%s.%N | cut -c1-14) $(grep VmRSS /proc/$pid/status 2>/dev/null | awk '{print $2}')" >> $o.rss.txt
    if [ $got_base = 0 ] && grep -q '^PHASE BASELINE' $o.probe.out; then sleep 2; histo $pid $o.base.txt; got_base=1; log "$name base hist"; fi
    if [ $got_s1 = 0 ] && grep -q '^PHASE STALLED' $o.probe.out; then ts=$(date +%s); got_s1=w; fi
    if [ "$got_s1" = w ] && [ $(( $(date +%s) - ts )) -ge 15 ]; then histo $pid $o.stall1.txt; got_s1=1; log "$name stall hist 1"; fi
    if [ $got_s1 = 1 ] && [ $got_s2 = 0 ] && [ $(( $(date +%s) - ts )) -ge 30 ]; then histo $pid $o.stall2.txt; got_s2=1; log "$name stall hist 2"; fi
    if [ $d1 = 0 ] && grep -q '^ROWS 100000 ' $o.probe.out; then histo $pid $o.drain1.txt; d1=1; log "$name drain hist 1"; fi
    if [ $d2 = 0 ] && grep -q '^ROWS 200000 ' $o.probe.out; then histo $pid $o.drain2.txt; d2=1; log "$name drain hist 2"; fi
    if [ $d3 = 0 ] && grep -q '^ROWS 300000 ' $o.probe.out; then histo $pid $o.drain3.txt; d3=1; log "$name drain hist 3"; fi
    if [ $got_end = 0 ] && grep -q '^PHASE END' $o.probe.out; then sleep 2; histo $pid $o.end.txt; got_end=1; log "$name end hist"; fi
    [ $(( $(date +%s) - t0 )) -gt 300 ] && { log "$name timeout, jstack + kill"; jstack $pid > $o.jstack.txt 2>&1; kill -9 $pid; }
    sleep 0.5
  done
  wait $pid; log "$name exit $?"
  kill $jpid 2>/dev/null; wait $jpid 2>/dev/null
  local bb=$(hist_b $o.base.txt) be=$(hist_b $o.end.txt) tb=$(hist_tot $o.base.txt) kb=$(hist_kv $o.base.txt)
  for h in stall1 stall2 drain1 drain2 drain3 end; do
    [ -f $o.$h.txt ] || continue
    local b=$(hist_b $o.$h.txt) tt=$(hist_tot $o.$h.txt) k=$(hist_kv $o.$h.txt)
    log "$name HIST $h dB=$(( ${b:-0} - ${bb:-0} )) dTotal=$(( ${tt:-0} - ${tb:-0} )) dKV=$(( ${k:-0} - ${kb:-0} ))"
  done
  DRIFT=$(( ${be:-0} - ${bb:-0} ))
  log "$name SUMMARY B_base=$bb B_end=$be drift=$DRIFT"
  grep -E '^(KEY|SCANNER|STALL1 |STALL46|THREADS|DONE|C_PER_ROW|EXIT)' $o.probe.out
  grep -E 'Exception|ERROR' $o.probe.out | head -3
}
RUNS="noscan:-1:true:false c16m-a:16777216:true:true c4m-a:4194304:true:true def-a:-1:true:true c64m-a:67108864:true:true sync64m:67108864:false:true uncapped:9223372036854775807:true:true c4m-b:4194304:true:true c64m-b:67108864:true:true def-b:-1:true:true c16m-b:16777216:true:true"
REPEAT=""
for spec in $RUNS; do
  IFS=: read name m async scan <<< "$spec"
  run_probe $name $m $async $scan
  if [ "$DRIFT" -lt -2097152 ]; then log "$name drift $DRIFT < -2 MiB: repeat at the end"; REPEAT="$REPEAT $spec"; fi
  ps -eo args | grep -q '[H]Master' || die "HMaster died"
done
for spec in $REPEAT; do
  IFS=: read name m async scan <<< "$spec"
  run_probe $name-r $m $async $scan
done
grep -hE 'ABORT|session expired|OutOfMemory|UnknownScanner|LeaseException' $R/logs/hbase/*.log | head -5
log "runs done"
teardown
log "done"
