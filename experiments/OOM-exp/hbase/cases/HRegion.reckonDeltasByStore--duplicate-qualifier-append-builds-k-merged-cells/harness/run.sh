#!/bin/bash
# One stage-2 run of hbase:B1 on the local node (pc75). Clean start: new run folder, fresh copy of the distribution,
# fresh hbase.rootdir / ZooKeeper data; the RS runs in a transient systemd scope with MemorySwapMax=0.
# Usage: run.sh <run> <heap: 2g|4g|8g|16g|default> <dist: base|patched> <dump: 0|1> <wait-s> "<load steps; separated>"
#   load step = arguments of B1Client (e.g. "append r 400"); the last step is watched for the endpoint.
set -u
RUN=$1; HEAP=$2; DIST=$3; DUMP=$4; WAIT=$5; LOAD=$6
B=/mydata/jingsong-oom-hbase/B1
HARN=$B/harness
R=$B/runs/$RUN
case $DIST in base) SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7 ;; patched) SRC=$B/dist-patched ;; *) exit 2 ;; esac
[ -e $R ] && { echo "run folder $R exists"; exit 2; }
# H2: refuse to start on a dirty node (an earlier run's daemon or listener left up)
if pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | awk '{print $4}' | grep -qE ':(2181|160[0-3][0-9])$'; then
  echo "DIRTY NODE: HBase JVM or listener up; not starting $RUN"; exit 3
fi
mkdir -p $R/dump $R/pids $R/logs
exec > >(tee -a $R/run.log) 2>&1
ts() { date +%s%3N; }
echo "RUN $RUN heap=$HEAP dist=$DIST dump=$DUMP wait=$WAIT load=[$LOAD] start=$(ts) $(date)"

export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HADOOP_HOME HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS
cp -a $SRC $R/hbase; H=$R/hbase
cp -r $H/conf $R/conf
sed -i "s#<value>./tmp</value>#<value>$R/tmp</value>#" $R/conf/hbase-site.xml
python3 - $R/conf/hbase-site.xml <<'EOF'
import sys,re
p=sys.argv[1]; s=open(p).read()
s=re.sub(r"(<name>hbase.cluster.distributed</name>\s*<value>)false(</value>)", r"\1true\2", s)
open(p,"w").write(s)
EOF
diff $H/conf/hbase-site.xml $R/conf/hbase-site.xml > $R/conf-diff.txt
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
export SERVER_GC_OPTS="-verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -Xloggc:<FILE-PATH>"

# environment record
{ hostname; hostname -f; uname -r; nproc; free -g; swapon --show; java -version 2>&1; } > $R/env.txt 2>&1

$H/bin/hbase-daemon.sh start zookeeper
$H/bin/hbase-daemon.sh start master
(
  [ "$HEAP" != default ] && export HBASE_HEAPSIZE=$HEAP
  # H1 (2026-12-08 22:30): mirror the VM's tty output (first OOM message, OnOutOfMemoryError lines) to a file, because
  # hbase-daemon.sh's outer '> .out' descriptor overwrites the JVM's lines at offset 0 when it logs 'Killed'.
  export HBASE_REGIONSERVER_OPTS="-XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/rs-vm-%p.log"
  [ "$DUMP" = 1 ] && export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/dump/"
  systemd-run --user --scope -p MemorySwapMax=0 --unit=b1-rs-$RUN-$$ $H/bin/hbase-daemon.sh start regionserver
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
python3 $HARN/conf_extract.py $R/rs-conf.xml > $R/conf-extract.txt
CP=$($H/bin/hbase classpath)
CLI="java -cp $HARN/classes:$CP B1Client"

: > $R/STOP.no
STOPF=$R/STOP
python3 $HARN/sampler.py $RSPID $STOPF > $R/sampler.jsonl 2>$R/sampler.err &
SPID=$!
jstat -gc -t $RSPID 1000 > $R/jstat.txt 2>&1 &
JPID=$!
HADOOP_USER_NAME=victim $CLI victim $STOPF > $R/victim.log 2>$R/victim.err &
VPID=$!
HADOOP_USER_NAME=attacker $CLI setup > $R/setup.log 2>$R/setup.err; rc=$?
echo "SETUP done t=$(ts) rc=$rc"; cat $R/setup.log
sleep 10
jcmd $RSPID GC.class_histogram > $R/histo-pre.txt 2>&1
echo "HISTO_PRE t=$(ts) $(tail -1 $R/histo-pre.txt)"

IFS=';' read -ra STEPS <<< "$LOAD"
n=${#STEPS[@]}; idx=0; ENDT=""
for st in "${STEPS[@]}"; do
  idx=$((idx+1)); st=$(echo $st)
  echo "STEP $idx/$n [$st] t=$(ts)"
  HADOOP_USER_NAME=attacker $CLI $st >> $R/client.log 2>>$R/client.err &
  CPID=$!
  t0=$(date +%s)
  while kill -0 $CPID 2>/dev/null; do
    if ! kill -0 $RSPID 2>/dev/null; then
      [ -z "$ENDT" ] && { ENDT=$(ts); echo "RS_GONE t=$ENDT during step $idx"; }
      [ $(( $(date +%s) - t0 )) -gt 60 ] && [ $(( $(ts) - ENDT )) -gt 60000 ] && { kill $CPID; break; }
    fi
    if [ $(( $(date +%s) - t0 )) -gt $WAIT ]; then echo "STEP_TIMEOUT t=$(ts)"; kill $CPID; break; fi
    sleep 0.5
  done
  wait $CPID 2>/dev/null
  echo "STEP_END $idx t=$(ts)"
  kill -0 $RSPID 2>/dev/null || { [ -z "$ENDT" ] && { ENDT=$(ts); echo "RS_GONE t=$ENDT after step $idx"; }; break; }
done
cat $R/client.log
echo "OBSERVE start t=$(ts) (120 s)"
sleep 120
if kill -0 $RSPID 2>/dev/null; then
  jcmd $RSPID GC.class_histogram > $R/histo-post.txt 2>&1
  echo "HISTO_POST t=$(ts) $(tail -1 $R/histo-post.txt)"
  echo "RS alive at end"
else
  echo "RS dead at end (gone t=$ENDT)"
fi
touch $STOPF
sleep 3
kill $JPID 2>/dev/null; kill $VPID $SPID 2>/dev/null; sleep 2; kill -9 $VPID $SPID 2>/dev/null

# stop daemons (data is discarded: TERM, then KILL after 30 s)
for d in regionserver master zookeeper; do
  f=$(ls $R/pids/hbase-*-$d.pid 2>/dev/null) || continue
  p=$(cat $f); kill $p 2>/dev/null
  for i in $(seq 1 30); do kill -0 $p 2>/dev/null || break; sleep 1; done
  kill -9 $p 2>/dev/null && echo "killed -9 $d $p"
done
sleep 2
echo "LEFT java: $(pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' | tr '\n' ' ')"
echo "LEFT listeners: $(ss -ltn | awk '{print $4}' | grep -E ':(2181|160[0-3][0-9])$' | tr '\n' ' ')"

# endpoint extraction
OUT=$(ls $R/logs/hbase-*-regionserver-*.out)
{ echo "== RS .out (OOM / kill lines)"; grep -nE "OutOfMemoryError|OnOutOfMemoryError|kill -9|Killed|Dumping heap|Heap dump file created" $OUT
  echo "== RS VM tty log (H1)"; grep -hnE "OutOfMemoryError|OnOutOfMemoryError|Executing|Dumping heap|Heap dump file created" $R/logs/rs-vm-*.log 2>/dev/null | grep -v "^[0-9]*:-X" | sed 's/&quot;/"/g' 
  echo "== RS log tail"; tail -5 $R/logs/hbase-*-regionserver-*.log | cut -c1-400
  echo "== RS log OOM/abort"; grep -nE "OutOfMemory|Run out of memory|ABORTING|abort" $R/logs/hbase-*-regionserver-*.log | grep -v vmInputArguments | head -20 | cut -c1-400
  echo "== master: RS expiry"; grep -nE "expired|ServerCrashProcedure|processing expiration" $R/logs/hbase-*-master-*.log | head -5 | cut -c1-300
  echo "== dmesg"; sudo dmesg -T | tail -5 | grep -iE "oom|killed process" || echo "(no kernel OOM line)"
} > $R/endpoint.txt 2>&1
cat $R/endpoint.txt

# dump analysis, then delete the dump (keep size, sha256 prefix, scan output)
for d in $R/dump/*.hprof; do
  [ -f "$d" ] || continue
  sz=$(stat -c %s $d); sh=$(sha256sum $d | cut -c1-16)
  echo "DUMP $d size=$sz sha256=$sh" | tee $R/dump-info.txt
  python3 $HARN/hprof_scan.py $d > $R/dump-scan.txt 2>&1
  head -60 $R/dump-scan.txt
  if grep -q "^byte\[10,485,701\]" $R/dump-scan.txt; then rm -f $d && echo "DUMP deleted" | tee -a $R/dump-info.txt
  else echo "DUMP kept (scan failed)" | tee -a $R/dump-info.txt; fi
done
# trim: drop the distribution copy and table data; keep logs, gc logs, histograms, sampler/client logs
rm -rf $R/hbase $R/tmp $R/STOP.no
echo "END $RUN t=$(ts) $(date) size=$(du -sh $R | cut -f1)"
