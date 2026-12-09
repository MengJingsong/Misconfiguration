#!/bin/bash
# hbase:B11 stage 3-b confirm run (owner-approved 2026-12-09; arms (a) and (b) of stage3b-client-trigger/B11.md).
# Derived from stage 2's run.sh (same distribution copy, bring-up, RS scope, instruments, probe, endpoint extraction,
# stop and trim); differences: (1) hbase-site.xml adds AccessController + hbase.security.authorization=true under the
# shipped `simple` authentication (ACLXML below; recorded in conf-diff.txt); (2) users by claimed name
# (HADOOP_USER_NAME): the daemon user (superuser) grants `owner` CREATE on namespace default; `owner` creates t96 and
# victim (1 region each, as stage 2), writes the victim row, grants `writer` W on t96 and `victim` R on victim;
# `nogrant` has no grant; (3) ACL checks every run (try put/get as each user) and a PREMISE FAIL skips the loads;
# (4) loads: seqw = B11Put seq on t96 as `writer` (T-2G's client and load), deny = B11Acl deny on t96 as `nogrant`;
# (5) no stack, no JFR; HPROF=1 adds -XX:+HeapDumpOnOutOfMemoryError (to name the OOM thread; the dump is analysed and
# deleted). Env: RUN HEAP HPROF(0|1) LOADS="L ..."  L = seqw:<n>:<content>:<count>:<gap_s> | deny:<threads>:<n>:<content>:<seconds>
set -u
B=/mydata/jingsong-oom-hbase/B11; R=$B/runs/$RUN; HS=$B/harness
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
J8=/usr/lib/jvm/java-8-openjdk-amd64
export JAVA_HOME=$J8 PATH=$J8/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS HBASE_ZOOKEEPER_OPTS SERVER_GC_OPTS HADOOP_USER_NAME
HPROF=${HPROF:-0}
now() { date +%s%3N; }
note() { echo "$(date '+%F %T.%3N') $*" | tee -a $R/run.log; }
grep -q 'jingsong-hbase-oom B11 ' /mydata/s4/NODE-LOCK/owner 2>/dev/null || { echo "NODE LOCK NOT OURS"; exit 3; }
rm -rf $R; mkdir -p $R/logs $R/pids $R/s
note "RUN=$RUN ARM=confirm HEAP=$HEAP BUILD=base JFR=0 HPROF=$HPROF STACK=0 LOADS='$LOADS'"
if ps -u $USER -o args= | grep -qE '[p]roc_(zookeeper|master|regionserver)' || ss -ltn | grep -qE ':(2181|160[0-3][0-9]) '; then
  note "ABORT: HBase JVM or port already up (leftover daemons)"; exit 1; fi
free -b > $R/free-before.txt; swapon --show > $R/swap.txt
SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7
cp -a $SRC $R/hbase; H=$R/hbase
sha256sum $H/lib/hbase-server-2.6.7.jar > $R/server-jar.sha
cp -r $H/conf $R/conf
python3 - "$R" <<'PY'
import sys, re
R = sys.argv[1]; p = R + '/conf/hbase-site.xml'; s = open(p).read()
s = s.replace('<value>./tmp</value>', '<value>%s/tmp</value>' % R)
s = re.sub(r'(<name>hbase.cluster.distributed</name>\s*<value>)false(</value>)', r'\1true\2', s)
add = ('  <property>\n    <name>hbase.rootdir</name>\n    <value>file://%s/root</value>\n  </property>\n'
       '  <property>\n    <name>hbase.zookeeper.property.dataDir</name>\n    <value>%s/zk</value>\n  </property>\n' % (R, R))
AC = 'org.apache.hadoop.hbase.security.access.AccessController'
for k, v in (('hbase.security.authorization', 'true'), ('hbase.coprocessor.master.classes', AC),
             ('hbase.coprocessor.region.classes', AC), ('hbase.coprocessor.regionserver.classes', AC)):
    add += '  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n' % (k, v)
s = s.replace('</configuration>', add + '</configuration>')
open(p, 'w').write(s)
PY
diff -r /mydata/jingsong-s4-hbase/hbase-2.6.7/conf $R/conf > $R/conf-diff.txt
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
cd $R
GCO="-XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCTimeStamps -XX:+PrintGCApplicationStoppedTime"
$H/bin/hbase-daemon.sh start zookeeper > $R/s/start-zk.out 2>&1
sleep 3
HBASE_MASTER_OPTS="-Xloggc:$R/logs/gc-master-%p.log $GCO -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/master-vm-%p.log" \
  $H/bin/hbase-daemon.sh start master > $R/s/start-master.out 2>&1
sleep 2
ROPTS="-Xloggc:$R/logs/gc-rs-%p.log $GCO -XX:NativeMemoryTracking=summary -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/rs-vm-%p.log"
[ "$HPROF" = 1 ] && ROPTS="$ROPTS -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/rs.hprof"
HSENV=(); [ "$HEAP" != default ] && HSENV=(HBASE_HEAPSIZE=$HEAP)
systemd-run --user --scope -q -p MemorySwapMax=0 --unit=b11-rs-$RUN-$(now) \
  env "${HSENV[@]}" HBASE_REGIONSERVER_OPTS="$ROPTS" $H/bin/hbase-daemon.sh start regionserver > $R/s/start-rs.out 2>&1
sleep 2
MPID=$(cat $R/pids/hbase-$USER-master.pid); RSPID=$(cat $R/pids/hbase-$USER-regionserver.pid); ZPID=$(cat $R/pids/hbase-$USER-zookeeper.pid)
note "pids zk=$ZPID master=$MPID rs=$RSPID; rs cgroup $(cat /proc/$RSPID/cgroup | tr '\n' ' ')"
cat /sys/fs/cgroup$(cut -d: -f3 /proc/$RSPID/cgroup)/memory.swap.max > $R/rs-swapmax.txt 2>&1
python3 $LIB/jvm.py ready hbase master --timeout 240 > $R/ready-master.json 2>&1
CP="$R/conf:$H/lib/*:$H/lib/client-facing-thirdparty/*:$HS/classes"
java -Xmx256m -cp "$CP" MetaReady 300 > $R/metaready.log 2>&1
note "ready: $(tail -1 $R/metaready.log)"
for p in $RSPID $MPID $ZPID; do jcmd $p VM.flags > $R/vmflags-$p.txt 2>&1; done
cp $R/vmflags-$RSPID.txt $R/rs-vmflags.txt
ps -o args= -p $RSPID > $R/rs-cmdline.txt
note "RS flags: $(tr ' ' '\n' < $R/rs-vmflags.txt | grep -E 'MaxHeapSize|MaxNewSize|MaxDirectMemorySize|UseConcMarkSweepGC|OnOutOfMemory|HeapDump' | tr '\n' ' ')"
curl -s -m 10 http://localhost:16030/conf > $R/rs-conf.xml   # /conf only (never /rs-status or /dump: they render params)
python3 - $R/rs-conf.xml > $R/rs-conf-acl.txt <<'PY'
import sys, xml.etree.ElementTree as ET
keys = ('hbase.security.authorization', 'hbase.security.authentication', 'hadoop.security.authorization',
        'hbase.coprocessor.master.classes', 'hbase.coprocessor.region.classes', 'hbase.coprocessor.regionserver.classes',
        'hbase.security.access.early_out', 'hbase.superuser', 'hfile.format.version', 'hbase.regionserver.msginterval')
d = {}
for p in ET.parse(sys.argv[1]).getroot().iter('property'):
    d[p.findtext('name')] = (p.findtext('value'), p.findtext('source'))
for k in keys: print(k, '=', d.get(k, ('(unset)', ''))[0], ' source:', d.get(k, ('', ''))[1])
PY
note "RS /conf: $(tr '\n' ';' < $R/rs-conf-acl.txt | cut -c1-600)"
CL() { java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$CP" B11Put "$@"; }
AC() { java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$CP" B11Acl "$@"; }
SU() { "$@"; }                                   # daemon OS user = HBase superuser (Superusers: the process user)
AS() { local u=$1; shift; HADOOP_USER_NAME=$u "$@"; }
# ACL setup (log in s/acl.log)
A=$R/s/acl.log
SU AC aclwait 240 > $A 2>&1
SU AC grant owner @default C >> $A 2>&1
AS owner CL create t96 1 >> $A 2>&1; AS owner CL create victim 1 >> $A 2>&1
AS owner CL small victim v >> $A 2>&1
AS owner AC grant writer t96 W >> $A 2>&1
AS owner AC grant victim victim R >> $A 2>&1
AS owner AC perms t96 >> $A 2>&1; AS owner AC perms victim >> $A 2>&1
# ACL checks (premise): expected outcome per line
CHK=$R/acl-checks.txt; : > $CHK
chk() { local exp=$1 u=$2 op=$3 t=$4; local line; line=$(AS $u AC try $op $t chk-$u 2>&1 | grep -E '^[0-9]+ TRY' | tail -1)
  local got=$(echo "$line" | awk '{print $6}'); echo "expect=$exp got=${got:-NONE} | $line" | cut -c1-400 >> $CHK; [ "$got" = "$exp" ]; }
PREM=1
chk DENIED nogrant put t96 || PREM=0
chk DENIED nogrant get t96 || PREM=0
chk OK writer put t96 || PREM=0
chk DENIED writer get t96 || PREM=0
chk DENIED writer put victim || PREM=0
chk OK victim get victim || PREM=0
chk DENIED victim put t96 || PREM=0
chk OK owner put t96 || PREM=0
note "tables: $(grep -c CREATED $A) created; grants: $(grep -c GRANTED $A); ACL checks $(grep -c '^expect=\(\S*\) got=\1 ' $CHK 2>/dev/null)/$(wc -l < $CHK) as expected; PREM=$PREM"
grep -E 'PERM|GRANTED|FATAL|Exception' $A | cut -c1-300 >> $R/run.log
cat $CHK >> $R/run.log
grep -h 'Instantiating WALProvider' $R/logs/hbase-*-regionserver-*.log | head -2 | cut -c1-250 > $R/wal-provider.txt
grep -h -E 'Loaded coprocessor|AccessController' $R/logs/hbase-*-regionserver-*.log $R/logs/hbase-*-master-*.log | head -8 | cut -c1-300 > $R/coproc-lines.txt
# instruments
jstat -gc -t $RSPID 100 > $R/jstat.log 2>&1 & SP1=$!
jstat -gc -t $MPID 1000 > $R/jstat-master.log 2>&1 & SP2=$!
SRV='Hadoop:service=HBase,name=RegionServer,sub=Server'
python3 $HS/kpoll.py $RSPID 1000 $R/s/stop-instr > $R/k-poll.tsv 2> $R/k-poll.err & SP3=$!
( while kill -0 $RSPID 2>/dev/null; do sleep 0.2; done; echo "RS_GONE $(now)" ) > $R/s/rs-exit.txt 2>&1 & SP4=$!
srvjmx() { curl -s -m 30 "http://localhost:16030/jmx?qry=$SRV" | python3 -c 'import json,sys
b=json.load(sys.stdin)["beans"][0]; print("memStoreHeapSize=%d memStoreSize=%d blockCacheSize=%d" % (b["memStoreHeapSize"], b["memStoreSize"], b["blockCacheSize"]))' 2>&1; }
HADOOP_USER_NAME=victim java -Xmx256m -cp "$CP" B11Put probe victim v $R/s/probe-stop > $R/probe.log 2>&1 & PP=$!
sleep 30   # baseline
note "baseline: $(srvjmx)"
T_GO=$(now); note "GO T_GO=$T_GO"
i=0
[ $PREM = 1 ] || { note "PREMISE FAIL: ACL checks not as expected; loads skipped"; LOADS=""; }
for L in $LOADS; do
  i=$((i+1))
  if ! kill -0 $RSPID 2>/dev/null; then note "RS gone before load $i; skipped"; break; fi
  IFS=: read typ a1 a2 a3 a4 a5 <<< "$L"
  rm -f $R/s/stop-$i
  if [ "$typ" = seqw ]; then WALL=$(python3 -c "print(int($a3*($a4+30))+120)")
    AS writer CL seq t96 $a1 $a2 $a3 $a4 $R/s/stop-$i > $R/client-$i.log 2>&1 & AP=$!
  else WALL=$((a4 + 180))
    AS nogrant AC deny t96 $a1 $a2 $a3 $a4 $R/s/stop-$i > $R/client-$i.log 2>&1 & AP=$!
  fi
  note "load $i ($L) client pid $AP, wall budget $WALL s"
  TS=$(date +%s); GONE=""
  while kill -0 $AP 2>/dev/null; do
    if [ -z "$GONE" ] && ! kill -0 $RSPID 2>/dev/null; then GONE=$(date +%s); note "RS GONE during load $i: $(cat $R/s/rs-exit.txt)"; touch $R/s/stop-$i; fi
    if [ -n "$GONE" ] && [ $(( $(date +%s) - GONE )) -ge 15 ]; then note "client killed 15 s after RS exit"; kill $AP; break; fi
    if [ $(( $(date +%s) - TS )) -ge $WALL ]; then note "wall budget reached: client killed"; touch $R/s/stop-$i; sleep 5; kill $AP 2>/dev/null; break; fi
    sleep 0.5
  done
  wait $AP 2>/dev/null
  note "load $i end: $(grep -E 'DONE|FATAL' $R/client-$i.log | tail -2 | tr '\n' ' ' | cut -c1-300)"
  [ $i -lt $(echo $LOADS | wc -w) ] && kill -0 $RSPID 2>/dev/null && sleep 5
done
T_LAST=$(now)
for k in $(seq 60); do kill -0 $RSPID 2>/dev/null || break; sleep 0.5; done   # 30 s hold
if kill -0 $RSPID 2>/dev/null; then
  RSUP=1; note "RS ALIVE at hold end: $(srvjmx)"
  timeout 300 jcmd $RSPID GC.class_histogram > $R/histo-end.txt 2>&1
else RSUP=0; note "RS GONE: $(cat $R/s/rs-exit.txt)"; fi
touch $R/s/probe-stop $R/s/stop-instr; sleep 2; kill $PP $SP1 $SP2 $SP3 $SP4 2>/dev/null
# endpoint extraction
RLOG=$(ls $R/logs/hbase-$USER-regionserver-*.log | head -1); ROUT=$(ls $R/logs/hbase-$USER-regionserver-*.out | head -1)
MLOG=$(ls $R/logs/hbase-$USER-master-*.log | head -1)
RSX=$(awk '{print $2}' $R/s/rs-exit.txt 2>/dev/null)
{
  echo "RUN=$RUN ARM=confirm HEAP=$HEAP T_GO=$T_GO T_LAST=$T_LAST RS_EXIT=$RSX RS_UP_AT_END=$RSUP PREM=$PREM"
  echo "--- RS flags"; tr ' ' '\n' < $R/rs-vmflags.txt | grep -E 'MaxHeapSize|MaxNewSize|MaxDirectMemorySize|UseConcMarkSweepGC|OnOutOfMemory|HeapDump'
  echo "--- RS /conf (ACL keys)"; cat $R/rs-conf-acl.txt
  echo "--- coprocessor lines"; cat $R/coproc-lines.txt
  echo "--- ACL checks"; cat $CHK
  echo "--- RS VM log (LogVMOutput; hbase-daemon.sh overwrites the .out)"; grep -n -E 'OutOfMemoryError|Executing|Dumping heap|Heap dump' $R/logs/rs-vm-pid$RSPID.log | grep -v -- '-XX:LogFile' | head -12
  echo "--- RS .out"; grep -n -E 'OutOfMemoryError|kill -9|Killed|Dumping heap|Exception in thread' $ROUT | head -10
  echo "--- RS .log first java.lang.OutOfMemoryError"; grep -n -m1 -B2 -A30 'java.lang.OutOfMemoryError' $RLOG | cut -c1-300
  echo "--- RS .log abort / FATAL"; grep -n -E 'FATAL|Run out of memory|ABORTING|abort itself' $RLOG | head -8 | cut -c1-300
  echo "--- RS .log AccessDenied / CallQueueTooBig / RegionTooBusy / blocking"; grep -c 'AccessDenied' $RLOG; grep -c -E 'CallQueueTooBig' $RLOG; grep -c 'RegionTooBusy' $RLOG; grep -n -E 'Blocking updates|is too busy' $RLOG | head -3 | cut -c1-250
  echo "--- master: RS expired / dead"; grep -n -E 'expired|Processing expiration|ServerCrashProcedure.*start' $MLOG | head -4 | cut -c1-250
  for f in $R/client-*.log; do echo "--- $f"; grep -E 'WARMUP|DONE|FATAL|DENY start' $f | tail -4
    grep -E 'PUT .* (OK|ERR|DENIED)' $f | head -12 | cut -c1-300
    echo "outcomes: $(grep -oE 'PUT [0-9]+ (OK|ERR|DENIED)' $f | awk '{print $3}' | sort | uniq -c | tr '\n' ' ')"
    [ -n "$RSX" ] && echo "puts started before RS exit: $(grep -oE '(OK|ERR|DENIED) start=[0-9]+' $f | awk -v x=$RSX -F'start=' '$2<x {print $1}' | sort | uniq -c | tr '\n' ' ')"
  done
  echo "--- probe"; awk -v t=$T_GO '$2=="OK"{ if ($1<t) okb++; else oka++ } $2=="ERR"{ if ($1<t) eb++; else ea++ } END {print "before go OK=" okb+0 " ERR=" eb+0 "; after go OK=" oka+0 " ERR=" ea+0}' $R/probe.log
  echo "--- RS jstat max used and max OU (MB)"; awk 'NR>1 && $1 ~ /^[0-9.]+$/ {u=$4+$5+$7+$9; if (u>m) {m=u; l=$0}; if ($9>mo) mo=$9} END {printf "max used %.1f MB, max OU %.1f MB; at: %s\n", m/1024, mo/1024, l}' $R/jstat.log
  echo "--- master jstat max used / max OU (MB)"; awk 'NR>1 && $1 ~ /^[0-9.]+$/ {u=$4+$5+$7+$9; if (u>m) m=u; if ($9>mo) mo=$9} END {printf "max used %.1f MB, max OU %.1f MB\n", m/1024, mo/1024}' $R/jstat-master.log
} > $R/endpoint.txt 2>&1
# stop everything this run started
for d in regionserver master zookeeper; do timeout 90 $H/bin/hbase-daemon.sh stop $d > $R/s/stop-$d.out 2>&1; done
for p in $RSPID $MPID $ZPID; do python3 $LIB/jvm.py wait-exit $p --timeout 30 > /dev/null 2>&1 || kill -9 $p 2>/dev/null; done
pkill -u $USER -f 'B11Put|B11Acl|MetaReady' 2>/dev/null
sleep 2
systemctl --user list-units --type=scope 2>/dev/null | grep -oE "b11-rs-$RUN-[0-9]+\.scope" | xargs -r systemctl --user stop 2>/dev/null
python3 $LIB/jvm.py leftovers --ports 2181,16000,16010,16020,16030 --ignore 'confirm-batch.sh' > $R/leftovers.json 2>&1 || note "WARNING: leftovers: $(tr -d '\n' < $R/leftovers.json | cut -c1-400)"
if [ -f $R/rs.hprof ]; then
  note "hprof $(stat -c %s $R/rs.hprof) B; analysing"
  python3 $HS/hprof_big.py $R/rs.hprof --threads 'MonitoredRPCHandlerImpl|TextFormat|AbstractStringBuilder|ProtobufUtil|HRegionServer|AccessController|ByteBuff|NettyRpc|SimpleServerRpcConnection|ServerRpcConnection' > $R/hprof-analysis.txt 2>&1
  echo "rs.hprof size=$(stat -c %s $R/rs.hprof) sha256=$(sha256sum $R/rs.hprof | cut -c1-16)" > $R/hprof-deleted.txt
  rm -f $R/rs.hprof
fi
python3 $HS/summarize.py $R > $R/summary.json 2>&1
rm -rf $R/hbase $R/tmp $R/root $R/zk
note "run done; folder $(du -sh $R | cut -f1)"
