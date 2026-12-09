#!/bin/bash
# One stage 3-b confirm run of hbase:B1 on pc75 (2026-12-09). Derived from stage 2's harness/run.sh: same clean start,
# distribution, defaults, 2 GiB RS in a systemd scope with MemorySwapMax=0, victim, endpoint extraction and trim. Added:
# AccessController + hbase.security.authorization=true under `simple` auth (security settings only), three users
# (owner creates t and Puts the 10,485,700-B cell; attacker gets only <perm> on t; victim probes its own table), a
# per-run ACL probe by the attacker before the Append, GC log and VM log per pid (owner standard harness 2026-12-09).
# Usage: run-confirm.sh <run> <perm: W|R|premise> <dump: 0|1> <sampler: 0|1> <k>
set -u
RUN=$1; PERM=$2; DUMP=$3; SAMP=$4; K=$5
B=/mydata/jingsong-oom-hbase/B1
HARN=$B/harness-confirm
R=$B/runs/$RUN
SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7
[ -e $R ] && { echo "run folder $R exists"; exit 2; }
if pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | awk '{print $4}' | grep -qE ':(2181|160[0-3][0-9])$'; then
  echo "DIRTY NODE: HBase JVM or listener up; not starting $RUN"; exit 3
fi
mkdir -p $R/dump $R/pids $R/logs
exec > >(tee -a $R/run.log) 2>&1
ts() { date +%s%3N; }
echo "RUN $RUN perm=$PERM dump=$DUMP sampler=$SAMP k=$K heap=2g start=$(ts) $(date)"

export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HADOOP_HOME HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS HADOOP_USER_NAME
cp -a $SRC $R/hbase; H=$R/hbase
cp -r $H/conf $R/conf
sed -i "s#<value>./tmp</value>#<value>$R/tmp</value>#" $R/conf/hbase-site.xml
python3 - $R/conf/hbase-site.xml <<'EOF'
import sys,re
p=sys.argv[1]; s=open(p).read()
s=re.sub(r"(<name>hbase.cluster.distributed</name>\s*<value>)false(</value>)", r"\1true\2", s)
AC="org.apache.hadoop.hbase.security.access.AccessController"
sec = "".join(f"  <property>\n    <name>{k}</name>\n    <value>{v}</value>\n  </property>\n" for k, v in [
  ("hbase.security.authentication", "simple"),
  ("hbase.security.authorization", "true"),
  ("hbase.coprocessor.master.classes", AC),
  ("hbase.coprocessor.region.classes", AC),
  ("hbase.coprocessor.regionserver.classes", AC)])
s=s.replace("</configuration>", "  <!-- 3-b confirm: AccessController under simple auth (security settings only) -->\n" + sec + "</configuration>")
open(p,"w").write(s)
EOF
diff $H/conf/hbase-site.xml $R/conf/hbase-site.xml > $R/conf-diff.txt
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
GCO="-verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
{ hostname; hostname -f; uname -r; nproc; free -g; swapon --show; java -version 2>&1; } > $R/env.txt 2>&1

( export SERVER_GC_OPTS="$GCO -Xloggc:$R/logs/gc-zookeeper-%p.log"; $H/bin/hbase-daemon.sh start zookeeper )
( export SERVER_GC_OPTS="$GCO -Xloggc:$R/logs/gc-master-%p.log"; $H/bin/hbase-daemon.sh start master )
(
  export SERVER_GC_OPTS="$GCO -Xloggc:$R/logs/gc-regionserver-%p.log"
  export HBASE_HEAPSIZE=2g
  export HBASE_REGIONSERVER_OPTS="-XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/rs-vm-%p.log"
  [ "$DUMP" = 1 ] && export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/dump/"
  systemd-run --user --scope -p MemorySwapMax=0 --unit=b1c-rs-$RUN-$$ $H/bin/hbase-daemon.sh start regionserver
)
for i in $(seq 1 180); do
  grep -q "Master has completed initialization" $R/logs/hbase-*-master-*.log 2>/dev/null && break; sleep 1
done
RSPID=$(cat $R/pids/hbase-*-regionserver.pid)
echo "READY t=$(ts) after ${i}s RSPID=$RSPID"
jcmd $RSPID VM.flags > $R/vmflags.txt 2>&1
ps -o args= -p $RSPID > $R/rs-args.txt
CG=$(sed -n 's/^0:://p' /proc/$RSPID/cgroup)
{ echo "cgroup=$CG"; for f in memory.max memory.swap.max memory.high; do echo "$f=$(cat /sys/fs/cgroup$CG/$f 2>&1)"; done; } > $R/cgroup.txt
curl -s localhost:16030/conf > $R/rs-conf.xml
python3 $B/harness/conf_extract.py $R/rs-conf.xml > $R/conf-extract.txt
grep -oE '<name>(hbase.security[^<]*|hbase.coprocessor[^<]*|hbase.superuser|hadoop.security.authorization)</name><value>[^<]*</value>' $R/rs-conf.xml > $R/conf-security.txt
CP=$($H/bin/hbase classpath)
CLI="java -cp $HARN/classes:$CP B1Confirm"

# superuser (the process user; HADOOP_USER_NAME unset): grant CREATE on namespace default to owner and victim.
# Retry until hbase:acl is online.
for i in $(seq 1 60); do
  $CLI nsgrant owner C >> $R/admin.log 2>>$R/admin.err && break; sleep 2
done
$CLI nsgrant victim C >> $R/admin.log 2>>$R/admin.err
echo "ADMIN t=$(ts) tries=$i"; cat $R/admin.log

: > $R/STOP.no
STOPF=$R/STOP
SPID=""
[ "$SAMP" = 1 ] && { python3 $B/harness/sampler.py $RSPID $STOPF > $R/sampler.jsonl 2>$R/sampler.err & SPID=$!; }
jstat -gc -t $RSPID 1000 > $R/jstat.txt 2>&1 &
JPID=$!
HADOOP_USER_NAME=victim $CLI victim $STOPF > $R/victim.log 2>$R/victim.err &
VPID=$!
HADOOP_USER_NAME=owner $CLI setup > $R/setup.log 2>$R/setup.err
echo "SETUP done t=$(ts) rc=$?"; cat $R/setup.log

if [ "$PERM" = premise ]; then
  sleep 3
  HADOOP_USER_NAME=attacker $CLI probe nogrant >> $R/probe.log 2>>$R/probe.err
  HADOOP_USER_NAME=owner $CLI grant attacker W >> $R/grants.log 2>>$R/grants.err; sleep 3
  HADOOP_USER_NAME=attacker $CLI probe W >> $R/probe.log 2>>$R/probe.err
  HADOOP_USER_NAME=owner $CLI revoke attacker W >> $R/grants.log 2>>$R/grants.err
  HADOOP_USER_NAME=owner $CLI grant attacker R >> $R/grants.log 2>>$R/grants.err; sleep 3
  HADOOP_USER_NAME=attacker $CLI probe R >> $R/probe.log 2>>$R/probe.err
  HADOOP_USER_NAME=owner $CLI perms >> $R/grants.log 2>>$R/grants.err
  HADOOP_USER_NAME=nobody $CLI probe nobody >> $R/probe.log 2>>$R/probe.err
  cat $R/grants.log $R/probe.log
  ENDT=""
else
  HADOOP_USER_NAME=owner $CLI grant attacker $PERM >> $R/grants.log 2>>$R/grants.err
  HADOOP_USER_NAME=owner $CLI perms >> $R/grants.log 2>>$R/grants.err
  sleep 3
  HADOOP_USER_NAME=attacker $CLI probe $PERM >> $R/probe.log 2>>$R/probe.err
  cat $R/grants.log $R/probe.log
  sleep 10
  jcmd $RSPID GC.class_histogram > $R/histo-pre.txt 2>&1
  echo "HISTO_PRE t=$(ts) $(tail -1 $R/histo-pre.txt)"
  echo "STEP append r $K t=$(ts)"
  HADOOP_USER_NAME=attacker $CLI append r $K >> $R/client.log 2>>$R/client.err &
  CPID=$!
  t0=$(date +%s); ENDT=""
  while kill -0 $CPID 2>/dev/null; do
    if ! kill -0 $RSPID 2>/dev/null; then
      [ -z "$ENDT" ] && { ENDT=$(ts); echo "RS_GONE t=$ENDT during append"; }
      [ $(( $(date +%s) - t0 )) -gt 60 ] && [ $(( $(ts) - ENDT )) -gt 60000 ] && { kill $CPID; break; }
    fi
    if [ $(( $(date +%s) - t0 )) -gt 900 ]; then echo "STEP_TIMEOUT t=$(ts)"; kill $CPID; break; fi
    sleep 0.5
  done
  wait $CPID 2>/dev/null
  echo "STEP_END t=$(ts)"
  kill -0 $RSPID 2>/dev/null || { [ -z "$ENDT" ] && { ENDT=$(ts); echo "RS_GONE t=$ENDT after append"; }; }
  cat $R/client.log
  echo "OBSERVE start t=$(ts) (120 s)"
  sleep 120
fi
if kill -0 $RSPID 2>/dev/null; then
  jcmd $RSPID GC.class_histogram > $R/histo-post.txt 2>&1
  echo "HISTO_POST t=$(ts) $(tail -1 $R/histo-post.txt)"
  echo "RS alive at end"
  [ "$PERM" != premise ] && { HADOOP_USER_NAME=owner $CLI perms > /dev/null 2>&1; HADOOP_USER_NAME=attacker $CLI probe post >> $R/probe.log 2>>$R/probe.err; tail -4 $R/probe.log; }
else
  echo "RS dead at end (gone t=$ENDT)"
fi
touch $STOPF
sleep 3
kill $JPID 2>/dev/null; kill $VPID $SPID 2>/dev/null; sleep 2; kill -9 $VPID $SPID 2>/dev/null

for d in regionserver master zookeeper; do
  f=$(ls $R/pids/hbase-*-$d.pid 2>/dev/null) || continue
  p=$(cat $f); kill $p 2>/dev/null
  for i in $(seq 1 30); do kill -0 $p 2>/dev/null || break; sleep 1; done
  kill -9 $p 2>/dev/null && echo "killed -9 $d $p"
done
sleep 2
echo "LEFT java: $(pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' | tr '\n' ' ')"
echo "LEFT listeners: $(ss -ltn | awk '{print $4}' | grep -E ':(2181|160[0-3][0-9])$' | tr '\n' ' ')"

OUT=$(ls $R/logs/hbase-*-regionserver-*.out)
{ echo "== RS .out (OOM / kill lines)"; grep -nE "OutOfMemoryError|OnOutOfMemoryError|kill -9|Killed|Dumping heap|Heap dump file created" $OUT
  echo "== RS VM tty log (per pid)"; grep -HnE "OutOfMemoryError|OnOutOfMemoryError|Executing|Dumping heap|Heap dump file created" $R/logs/rs-vm-*.log 2>/dev/null | grep -v ":-X" | sed 's/&quot;/"/g'
  echo "== RS log: AccessController / denials"; grep -nE "AccessController|AccessDenied|Insufficient permissions" $R/logs/hbase-*-regionserver-*.log | grep -v vmInputArguments | head -12 | cut -c1-400
  echo "== RS log OOM/abort"; grep -nE "OutOfMemory|Run out of memory|ABORTING|abort" $R/logs/hbase-*-regionserver-*.log | grep -v vmInputArguments | head -20 | cut -c1-400
  echo "== master: RS expiry"; grep -nE "expired|ServerCrashProcedure|processing expiration" $R/logs/hbase-*-master-*.log | head -5 | cut -c1-300
  echo "== dmesg"; sudo dmesg -T | tail -5 | grep -iE "oom|killed process" || echo "(no kernel OOM line)"
} > $R/endpoint.txt 2>&1
cat $R/endpoint.txt

for d in $R/dump/*.hprof; do
  [ -f "$d" ] || continue
  sz=$(stat -c %s $d); sh=$(sha256sum $d | cut -c1-16)
  echo "DUMP $d size=$sz sha256=$sh" | tee $R/dump-info.txt
  python3 $B/harness/hprof_scan.py $d > $R/dump-scan.txt 2>&1
  head -60 $R/dump-scan.txt
  if grep -q "^byte\[10,485,701\]" $R/dump-scan.txt; then rm -f $d && echo "DUMP deleted" | tee -a $R/dump-info.txt
  else echo "DUMP kept (scan failed)" | tee -a $R/dump-info.txt; fi
done
rm -rf $R/hbase $R/tmp $R/STOP.no
echo "END $RUN t=$(ts) $(date) size=$(du -sh $R | cut -f1)"
