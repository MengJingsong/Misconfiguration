#!/bin/bash
# One stage-2 run of hbase:S8 on the local node (pc72), design §2.5 "Order inside a run". Clean start: new run folder,
# fresh copy of the distribution, fresh hbase.rootdir and ZooKeeper data dir; the RS runs in a transient systemd user
# scope with MemorySwapMax=0 (node has an 8 GiB swap partition), started with `hbase-daemon.sh foreground_start` and
# HBASE_NO_REDIRECT_LOG=1 so that its stdout/stderr are appended by this runner to logs/rs.stdout (stage-4 order 64 lesson).
# Usage: run.sh <run> <heap: 2g|4g|8g|16g|default> <dist: base|patched> <mslab: on|off> <R> <F> <mode: spread|concentrated|step>
#               <n_regions> <dump: 0|1> <wait-s after the last batch>
set -u
RUN=$1; HEAP=$2; DIST=$3; MSLAB=$4; RR=$5; FF=$6; MODE=$7; NW=$8; DUMP=$9; WAIT=${10}
B=/mydata/jingsong-oom-hbase/S8
HARN=$B/harness
R=$B/runs/$RUN
case $DIST in base) SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7 ;; patched) SRC=$B/dist-patched ;; *) exit 2 ;; esac
[ -e $R ] && { echo "run folder $R exists"; exit 2; }
if pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | awk '{print $4}' | grep -qE ':(2181|160[0-3][0-9])$'; then
  echo "DIRTY NODE: HBase JVM or listener up; not starting $RUN"; exit 3
fi
mkdir -p $R/dump $R/pids $R/logs $R/read $R/step
exec > >(tee -a $R/run.log) 2>&1
ts() { date +%s%3N; }
echo "RUN $RUN heap=$HEAP dist=$DIST mslab=$MSLAB R=$RR F=$FF mode=$MODE n=$NW dump=$DUMP wait=$WAIT start=$(ts) $(date)"

export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HADOOP_HOME HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS SERVER_GC_OPTS HBASE_NO_REDIRECT_LOG
cp -a $SRC $R/hbase; H=$R/hbase
cp -r $H/conf $R/conf
python3 - $R/conf/hbase-site.xml $R $MSLAB <<'EOF'
import sys, re
p, run, mslab = sys.argv[1], sys.argv[2], sys.argv[3]
s = open(p).read()
s = s.replace("<value>./tmp</value>", f"<value>{run}/tmp</value>")
s = re.sub(r"(<name>hbase.cluster.distributed</name>\s*<value>)false(</value>)", r"\1true\2", s)
add = (f"  <property>\n    <name>hbase.rootdir</name>\n    <value>file://{run}/root</value>\n  </property>\n"
       f"  <property>\n    <name>hbase.zookeeper.property.dataDir</name>\n    <value>{run}/zk</value>\n  </property>\n")
if mslab == "off":  # arm I1 only (intervention-arm constraint change, V6 exception)
    add += "  <property>\n    <name>hbase.hregion.memstore.mslab.enabled</name>\n    <value>false</value>\n  </property>\n"
s = s.replace("</configuration>", add + "</configuration>")
open(p, "w").write(s)
EOF
diff $H/conf/hbase-site.xml $R/conf/hbase-site.xml > $R/conf-diff.txt
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
{ date; hostname; hostname -f; uname -r; nproc; free -g; swapon --show; java -version 2>&1; df -h /mydata | tail -1; } > $R/env.txt 2>&1

$H/bin/hbase-daemon.sh start zookeeper
$H/bin/hbase-daemon.sh start master
(
  [ "$HEAP" != default ] && export HBASE_HEAPSIZE=$HEAP
  export HBASE_NO_REDIRECT_LOG=1
  export HBASE_REGIONSERVER_OPTS="-verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -XX:+PrintClassHistogramBeforeFullGC -Xloggc:$R/logs/gc-rs-%p.log -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/rs-vm-%p.log"
  [ "$DUMP" = 1 ] && export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/dump/"
  nohup setsid systemd-run --user --scope -p MemorySwapMax=0 --unit=s8-rs-$RUN-$$ \
    $H/bin/hbase-daemon.sh foreground_start regionserver < /dev/null >> $R/logs/rs.stdout 2>&1 &
)
for i in $(seq 1 240); do
  grep -q "Master has completed initialization" $R/logs/hbase-*-master-*.log 2>/dev/null && [ -s $R/pids/hbase-$USER-regionserver.pid ] && break; sleep 1
done
RSPID=$(cat $R/pids/hbase-$USER-regionserver.pid)
echo $RSPID > $R/RSPID
echo "READY t=$(ts) after ${i}s RSPID=$RSPID"
for i in $(seq 1 30); do [ -e "$(ls $R/logs/hbase-*-regionserver-*.log 2>/dev/null | head -1)" ] && break; sleep 1; done   # defect R1
jcmd $RSPID VM.flags > $R/vmflags.txt 2>&1
ps -o args= -p $RSPID > $R/rs-args.txt
CG=$(sed -n 's/^0:://p' /proc/$RSPID/cgroup)
{ echo "cgroup=$CG"; for f in memory.max memory.swap.max memory.high; do echo "$f=$(cat /sys/fs/cgroup$CG/$f 2>&1)"; done; } > $R/cgroup.txt
curl -s localhost:16030/conf > $R/rs-conf.xml
python3 $HARN/conf_extract.py $R/rs-conf.xml > $R/conf-extract.txt
CP=$($H/bin/hbase classpath)
JC="java -Xmx1g -cp $HARN/classes:$CP"

STOPF=$R/STOP
python3 $HARN/sampler.py $RSPID $STOPF > $R/sampler.jsonl 2>$R/sampler.err &
SPID=$!
jstat -gc -t $RSPID 1000 > $R/jstat.txt 2>&1 &
JPID=$!

HADOOP_USER_NAME=victim $JC S8Setup victim > $R/setup.log 2>$R/setup.err
TS0=$(ts)
HADOOP_USER_NAME=tenant $JC S8Setup trickle $RR $FF >> $R/setup.log 2>>$R/setup.err; rc=$?
echo "SETUP rc=$rc t=$(ts) $(grep -E 'SETUP_(DONE|TIMEOUT)' $R/setup.log)"
if [ $rc != 0 ] || ! kill -0 $RSPID 2>/dev/null; then echo "INVALID: setup failed (rc=$rc, RS alive=$(kill -0 $RSPID 2>/dev/null && echo 1 || echo 0))"; SETUPFAIL=1; else SETUPFAIL=0; fi
OPENED=$(ts); echo "REGIONS_OPEN t=$OPENED"

ENDT=""
if [ $SETUPFAIL = 0 ]; then
  sleep 60
  echo "BASE $(bash $HARN/readings.sh $RSPID $R/read/base)"
  HADOOP_USER_NAME=victim $JC S8Victim $STOPF > $R/victim.log 2>$R/victim.err &
  VPID=$!
  sleep 30
  if [ $MODE = step ]; then WARGS="spread $NW 25 $FF $R/step"; else WARGS="$MODE $NW 100 $FF"; fi
  echo "WRITE_START t=$(ts) S8Write $WARGS"
  HADOOP_USER_NAME=tenant $JC S8Write $WARGS > $R/write.log 2>$R/write.err &
  WPID=$!
  t0=$(date +%s); j=1
  while kill -0 $WPID 2>/dev/null; do
    if [ $MODE = step ] && [ -e $R/step/acked-$j ]; then
      echo "STEP $j $(bash $HARN/readings.sh $RSPID $R/read/step-$j)"; touch $R/step/go-$j; j=$((j+1))
    fi
    if ! kill -0 $RSPID 2>/dev/null; then
      [ -z "$ENDT" ] && { ENDT=$(ts); echo "RS_GONE t=$ENDT during write"; }
      [ $(( $(ts) - ENDT )) -gt 60000 ] && { kill $WPID; echo "writer killed 60 s after RS gone"; break; }
    fi
    if [ $(( $(date +%s) - t0 )) -gt 600 ]; then echo "WRITE_TIMEOUT t=$(ts) (10 min budget)"; kill $WPID; break; fi
    sleep 0.2
  done
  wait $WPID 2>/dev/null
  WEND=$(ts); echo "WRITE_END t=$WEND $(grep -E 'ACK|ERR|WRITE_DONE' $R/write.log | tail -2 | tr '\n' ' ')"
  if kill -0 $RSPID 2>/dev/null; then
    sleep 5; kill -0 $RSPID 2>/dev/null && echo "POSTWRITE $(bash $HARN/readings.sh $RSPID $R/read/postwrite)"
    while kill -0 $RSPID 2>/dev/null && [ $(( $(ts) - WEND )) -lt $((WAIT*1000)) ]; do sleep 1; done
    if kill -0 $RSPID 2>/dev/null; then echo "FINAL $(bash $HARN/readings.sh $RSPID $R/read/final)"; echo "RS alive at end (t=$(ts), $(( ($(ts)-WEND)/1000 )) s after write end, $(( ($(ts)-OPENED)/1000 )) s after regions open)";
    else ENDT=$(ts); echo "RS_GONE t=$ENDT after write"; fi
  fi
  [ -n "$ENDT" ] && { echo "RS dead at end (gone t=$ENDT)"; sleep 20; }
fi
touch $STOPF
sleep 3
kill $JPID 2>/dev/null; kill ${VPID:-} $SPID 2>/dev/null; sleep 2; kill -9 ${VPID:-} $SPID 2>/dev/null
pkill -u $USER -f "S8(Write|Victim|Setup)" 2>/dev/null

# stop daemons (data is discarded): RS first; TERM, then KILL after 120 s
for d in regionserver master zookeeper; do
  if [ $d = regionserver ]; then p=$RSPID; else f=$(ls $R/pids/hbase-*-$d.pid 2>/dev/null) || continue; p=$(cat $f); fi
  kill -0 $p 2>/dev/null || continue
  kill $p 2>/dev/null
  for i in $(seq 1 120); do kill -0 $p 2>/dev/null || break; sleep 1; done
  kill -9 $p 2>/dev/null && echo "killed -9 $d $p"
done
sleep 3
pkill -9 -u $USER -f "proc_(zookeeper|master|regionserver)" 2>/dev/null && echo "killed leftover hbase JVMs"
pkill -u $USER -f "hbase-daemon.sh.*$R" 2>/dev/null
sleep 1
echo "LEFT java: $(pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' | tr '\n' ' ')"
echo "LEFT listeners: $(ss -ltn | awk '{print $4}' | grep -E ':(2181|160[0-3][0-9])$' | tr '\n' ' ')"

# endpoint and controls extraction
RSLOG=$(ls $R/logs/hbase-*-regionserver-*.log | head -1)
{ echo "== rs.stdout (OOM / kill lines)"; grep -nE "OutOfMemoryError|OnOutOfMemoryError|kill -9|Killed|Dumping heap|Heap dump file created" $R/logs/rs.stdout
  echo "== RS VM tty log"; grep -hnE "OutOfMemoryError|OnOutOfMemoryError|Executing|Dumping heap|Heap dump file created" $R/logs/rs-vm-*.log 2>/dev/null | grep -v -- "-XX:" | sed 's/&quot;/"/g' | head
  echo "== RS log tail"; tail -5 $RSLOG | cut -c1-400
  echo "== RS log OOM/abort"; grep -nE "OutOfMemory|Run out of memory|ABORTING" $RSLOG | grep -v vmInputArguments | head -20 | cut -c1-400
  echo "== C lines"; grep -hoE "globalMemStoreLimit=[^,]*, globalMemStoreLimitLowMark=[^,]*|Allocating data MemStoreChunkPool.*|WAL configuration: .*" $RSLOG | sort | uniq -c | head
  echo "== flush/pressure lines (trickle and all)"
  for pat in "Flushing " "Finished flush" "equesting flush" "due to global heap pressure" "Blocking updates" "Too many WALs" "Memstore is above high water mark"; do
    echo "  '$pat': all=$(grep -c "$pat" $RSLOG) trickle=$(grep "$pat" $RSLOG | grep -c trickle)"; done
  echo "== flushes by table (flushes.py; harness fix 2026-12-09 02:3x: the trickle= counts above are always 0)"; python3 $HARN/flushes.py $RSLOG
  echo "== master: RS expiry"; grep -nE "expired|ServerCrashProcedure|processing expiration" $R/logs/hbase-*-master-*.log | head -5 | cut -c1-300
  echo "== dmesg"; sudo dmesg -T | tail -20 | grep -iE "oom|killed process" || echo "(no kernel OOM line)"
} > $R/endpoint.txt 2>&1
cat $R/endpoint.txt
python3 $HARN/summarize.py $R > $R/summary.txt 2>&1; cat $R/summary.txt

[ "$RUN" = T-2G-1 ] && KEEPDUMP=1   # design §2.5: keep one 2 GiB dump until the case is analysed
for d in $R/dump/*.hprof; do
  [ -f "$d" ] || continue
  sz=$(stat -c %s $d); sh=$(sha256sum $d | cut -c1-16)
  echo "DUMP $d size=$sz sha256=$sh" | tee $R/dump-info.txt
  python3 $HARN/hprof_scan.py $d > $R/dump-scan.txt 2>&1
  head -40 $R/dump-scan.txt
  if grep -q "^byte\[2,097,152\]" $R/dump-scan.txt && [ "${KEEPDUMP:-0}" != 1 ]; then rm -f $d && echo "DUMP deleted" | tee -a $R/dump-info.txt
  else echo "DUMP kept" | tee -a $R/dump-info.txt; fi
done
rm -rf $R/hbase $R/tmp $R/root $R/zk
echo "END $RUN t=$(ts) $(date) size=$(du -sh $R | cut -f1)"
