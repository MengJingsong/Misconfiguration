#!/bin/bash
# OOM-exp hbase:C10 one run from a clean start (design §2.5 "Start (per run)" and "Timeline per run").
# Env: RUN (id)  HEAP (2g|8g|default)  BUILD (base|patched)  MODE (test|control)  KC (control bulk)  NMAX (test bulk cap)
#      HISTO (0|1: jmap -histo:live at H + 170 s)  ATO (attacker timeout, s)
# Fresh distribution copy + conf + data dir per run; ZooKeeper and HMaster at the shipped default heap; the RS with
# HBASE_HEAPSIZE per arm (unset = shipped default) in a user scope with MemorySwapMax=0 (no memory limit);
# instruments in HBASE_REGIONSERVER_OPTS only (HBASE_OPTS unset -> CMS stays the default).
set -u
B=/mydata/jingsong-oom-hbase/C10; R=$B/runs/$RUN; HS=$B/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
export JAVA_HOME=$J8 PATH=$J8/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS HBASE_ZOOKEEPER_OPTS SERVER_GC_OPTS HBASE_CLASSPATH
HISTO=${HISTO:-0}; ATO=${ATO:-1500}; KC=${KC:-0}; NMAX=${NMAX:-16}
FQDN=$(hostname -f)
if [ -e $R ]; then echo "run dir $R exists"; exit 2; fi
mkdir -p $R/logs $R/pids $R/s $R/out
ms() { date +%s%3N; }
note() { echo "$(ms) $(date -u +%T) $*" | tee -a $R/run.log; }
note "RUN=$RUN HEAP=$HEAP BUILD=$BUILD MODE=$MODE KC=$KC NMAX=$NMAX HISTO=$HISTO ATO=$ATO host=$FQDN"
# ---- clean-start check (no leftover daemons, no listeners)
if pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | grep -qE ':(2181|160[0-3][0-9]) '; then
  note "ABORT: HBase JVM or port already up"; pgrep -u $USER -af 'proc_' | cut -c1-200 | tee -a $R/run.log; exit 1; fi
SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7; [ "$BUILD" = patched ] && SRC=$B/hbase-patched
cp -a $SRC $R/hbase; H=$R/hbase
note "hbase-server jar sha256 $(sha256sum $H/lib/hbase-server-2.6.7.jar | cut -c1-16) (BUILD=$BUILD)"
cp -r $H/conf $R/conf
sed -i "s#<value>./tmp</value>#<value>$R/tmp</value>#" $R/conf/hbase-site.xml
sed -i '/<name>hbase.cluster.distributed<\/name>/{n;s#<value>false</value>#<value>true</value>#}' $R/conf/hbase-site.xml
diff -r /mydata/jingsong-s4-hbase/hbase-2.6.7/conf $R/conf > $R/out/conf-diff.txt
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
cd $R
# ---- daemons
$H/bin/hbase-daemon.sh start zookeeper > $R/s/start-zk.out 2>&1
sleep 3
$H/bin/hbase-daemon.sh start master > $R/s/start-master.out 2>&1
RSOPTS="-XX:NativeMemoryTracking=summary -Xloggc:$R/logs/rs-gc-%p.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/rs-vm-%p.log"
HSENV=(); [ "$HEAP" != default ] && HSENV=(HBASE_HEAPSIZE=$HEAP)
systemd-run --user --scope -q -p MemorySwapMax=0 --unit=c10-rs-$RUN-$$ \
  env "${HSENV[@]}" HBASE_REGIONSERVER_OPTS="$RSOPTS" $H/bin/hbase-daemon.sh start regionserver > $R/s/start-rs.out 2>&1
note "RS scope: $(systemctl --user show c10-rs-$RUN-$$.scope -p MemorySwapMax -p MemoryMax 2>/dev/null | tr '\n' ' ')"
sleep 2
RSPID=$(cat $R/pids/hbase-$USER-regionserver.pid); MPID=$(cat $R/pids/hbase-$USER-master.pid); ZPID=$(cat $R/pids/hbase-$USER-zookeeper.pid)
note "pids zk=$ZPID master=$MPID rs=$RSPID"
cat /proc/$RSPID/cgroup > $R/out/rs-cgroup.txt
CG=$(sed -n 's#^0::##p' /proc/$RSPID/cgroup); for f in memory.max memory.swap.max; do echo "$f=$(cat /sys/fs/cgroup$CG/$f 2>/dev/null)"; done >> $R/out/rs-cgroup.txt
for i in $(seq 180); do grep -q "Master has completed initialization" $R/logs/hbase-$USER-master-*.log 2>/dev/null && break; sleep 1; done
note "master initialized after ${i}s"
CP="$R/conf:$H/lib/*:$H/lib/client-facing-thirdparty/*:$HS/classes"
LOGP=-Dlog4j2.configurationFile=$HS/log4j2-quiet.properties
HADOOP_USER_NAME=victim java -Xmx512m -cp "$CP" $LOGP C10Control setup > $R/out/setup.log 2>&1
note "setup: $(grep -E 'READY|FAILED' $R/out/setup.log)"
grep -q READY $R/out/setup.log || { note "ABORT: setup failed"; }
# ---- resolved values (V6/V7) and pre-attack state
jcmd $RSPID VM.flags > $R/out/rs-vmflags.txt 2>&1
ps -o args= -p $RSPID > $R/out/rs-cmdline.txt
cp /proc/$RSPID/limits $R/out/rs-limits.txt
jcmd $MPID VM.flags > $R/out/master-vmflags.txt 2>&1; jcmd $ZPID VM.flags > $R/out/zk-vmflags.txt 2>&1
swapon --show > $R/out/swap.txt 2>&1; free -m >> $R/out/swap.txt
curl -s -m 10 "http://$FQDN:16030/conf" > $R/out/rs-conf.xml
note "FLAGS $(tr ' ' '\n' < $R/out/rs-vmflags.txt | grep -E 'UseConcMarkSweepGC|UseParNewGC|MaxHeapSize|MaxNewSize|NewSize|MaxDirectMemorySize|ParallelGCThreads|NativeMemory' | tr '\n' ' ')"
grep -q 'OnOutOfMemoryError=kill -9 %p' $R/out/rs-cmdline.txt && note "CMDLINE has OnOutOfMemoryError=kill -9 %p"
J1=$(curl -s -m 5 "http://$FQDN:16030/jmx?qry=java.lang:type=Memory")
D=$(echo "$J1" | python3 -c 'import json,sys; print(json.load(sys.stdin)["beans"][0]["HeapMemoryUsage"]["max"])')
J2=$(curl -s -m 5 "http://$FQDN:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC")
BN=$(echo "$J2" | python3 -c 'import json,sys; print(json.load(sys.stdin)["beans"][0]["nettyDirectMemoryUsage"])')
NOF=$(awk '/Max open files/{print $4}' /proc/$RSPID/limits); FD0=$(ls /proc/$RSPID/fd | wc -l)
CMAX=$(( 6 * (NOF - FD0) / 10 ))
E0=$(jstack $RSPID 2>/dev/null | grep -c '"RS-EventLoopGroup-1-'); E=$(( 2 * $(nproc) ))
python3 - $D $BN $E > $R/out/prediction.txt <<'PY'
import sys
D,B,E=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]); M=1<<20; F=256*M
for c in (0, 4*E*M):
    n=(D-B-c-508*M)//F+1
    print(f"D={D} ({D/M:.1f} MiB) B={B} ({B/M:.1f} MiB) c={c//M} MiB -> N_held={n}, first OOM on #{n+1}")
PY
note "D(HeapMemoryUsage.max)=$D B(nettyDirectMemoryUsage)=$BN nofile_soft=$NOF fds_at_start=$FD0 C_max=$CMAX E=2xnproc=$E (EventLoop threads now: $E0)"
note "PRED $(tr '\n' ';' < $R/out/prediction.txt)"
jcmd $RSPID VM.native_memory baseline > $R/out/nmt-baseline.txt 2>&1
# ---- samplers and control client
setsid python3 -I $HS/c10_sampler.py $R/s $RSPID $FQDN > $R/out/sampler.out 2>&1 < /dev/null &
SP=$!
HADOOP_USER_NAME=victim setsid java -Xmx512m -cp "$CP" $LOGP C10Control probe $R/out/control.csv $R/s/STOP-PROBE 7200 > $R/out/control.stdout 2>&1 < /dev/null &
PP=$!
T_B=$(ms); note "control client started; baseline window B (60 s) from T_B=$T_B"
sleep 60
# ---- attacker
T_A=$(ms); note "attacker start T_A=$T_A"
AM=test; [ "$MODE" = control ] && AM=control
timeout $ATO python3 -I -u $HS/c10_attacker.py --host $FQDN --port 16020 --mode $AM --nmax $NMAX --kc $KC --cmax $CMAX \
  --eloops $E --hold 180 --log $R/out/attacker.tsv > $R/out/attacker.stdout 2>&1 &
AP=$!
RS_EXIT=""; DIFF_BULK=0; T_H=""; DIFF_H90=0; HDONE=0
while kill -0 $AP 2>/dev/null; do
  if [ -z "$RS_EXIT" ] && ! kill -0 $RSPID 2>/dev/null; then RS_EXIT=$(ms); note "RS PROCESS GONE"; fi
  if [ $DIFF_BULK = 0 ] && grep -q $'^PHASE\tBULK-END' $R/out/attacker.tsv 2>/dev/null; then
    DIFF_BULK=1; note "bulk end: $(grep $'^PHASE\tBULK-END' $R/out/attacker.tsv | cut -f4)"
    jcmd $RSPID VM.native_memory summary.diff scale=MB > $R/out/nmt-diff-bulkend.txt 2>&1; fi
  if [ -z "$T_H" ] && grep -q $'^PHASE\tHOLD-START' $R/out/attacker.tsv 2>/dev/null; then
    T_H=$(grep $'^PHASE\tHOLD-START' $R/out/attacker.tsv | cut -f3); note "hold start T_H=$T_H ($(grep $'^PHASE\tHOLD-START' $R/out/attacker.tsv | cut -f4))"; fi
  if [ -n "$T_H" ]; then
    el=$(( $(ms) - T_H ))
    if [ $DIFF_H90 = 0 ] && [ $el -ge 90000 ]; then DIFF_H90=1; note "H+90 NMT diff"
      jcmd $RSPID VM.native_memory summary.diff scale=MB > $R/out/nmt-diff-h90.txt 2>&1; fi
    if [ "$HISTO" = 1 ] && [ $HDONE = 0 ] && [ $el -ge 170000 ]; then HDONE=1; T_HI=$(ms); note "H+170 jmap -histo:live start"
      jmap -histo:live $RSPID > $R/out/histo-h170.txt 2>&1; note "histo done ($(( $(ms) - T_HI )) ms) T_HISTO=$T_HI"; fi
  fi
  sleep 0.5
done
wait $AP; AEXIT=$?
T_C=$(ms); note "attacker ended (exit $AEXIT); closed all sockets; recovery window R (60 s) from T_C=$T_C"
for i in $(seq 120); do
  if [ -z "$RS_EXIT" ] && ! kill -0 $RSPID 2>/dev/null; then RS_EXIT=$(ms); note "RS PROCESS GONE"; fi
  sleep 0.5
done
jcmd $RSPID VM.native_memory summary.diff scale=MB > $R/out/nmt-diff-rend.txt 2>&1
kill -0 $RSPID 2>/dev/null && RSUP=1 || RSUP=0
note "R end; RS alive=$RSUP"
E1=$(jstack $RSPID 2>/dev/null | grep -c '"RS-EventLoopGroup-1-'); note "EventLoop threads at end: $E1"
curl -s -m 10 "http://$FQDN:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Server" > $R/out/master-server-end.json
touch $R/s/STOP-PROBE $R/s/STOP
sleep 4; kill $PP $SP 2>/dev/null
# ---- endpoint extraction
RSLOG=$(ls $R/logs/hbase-$USER-regionserver-*.log | head -1)
{
  echo "RUN=$RUN HEAP=$HEAP BUILD=$BUILD MODE=$MODE T_B=$T_B T_A=$T_A T_H=$T_H T_C=$T_C T_HISTO=${T_HI:-} RS_EXIT=${RS_EXIT:-none} RS_UP_AT_END=$RSUP D=$D BN=$BN CMAX=$CMAX E=$E"
  echo "--- OutOfDirectMemoryError lines: $(grep -c 'OutOfDirectMemoryError' $RSLOG)"
  echo "--- 'failed to allocate' lines: $(grep -c 'failed to allocate' $RSLOG)"
  echo "--- 'caught unexpected downstream exception' lines: $(grep -c 'caught unexpected downstream exception' $RSLOG)"
  echo "--- 'OutOfMemoryError: Direct buffer memory' lines: $(grep -c 'OutOfMemoryError: Direct buffer memory' $RSLOG)"
  echo "--- C10-PATCH lines: $(grep -c 'C10-PATCH' $RSLOG)"
  echo "--- first OutOfDirectMemoryError with context"; grep -n -m1 -B3 -A30 'OutOfDirectMemoryError' $RSLOG | cut -c1-400
  echo "--- threads of WARN lines (downstream exception)"; grep 'caught unexpected downstream exception' $RSLOG | sed -E 's/.*\[([^]]+)\].*/\1/' | sort | uniq -c | sort -rn | head -20
  echo "--- other exception classes after WARN"; grep -A1 'caught unexpected downstream exception' $RSLOG | grep -oE '^[a-z][a-zA-Z0-9_.$]*(Exception|Error)[^ ]*' | sort | uniq -c
  echo "--- FATAL / ABORTING / STOPPED"; grep -n -E 'FATAL|ABORTING|Run out of memory|STOPPED' $RSLOG | head -10
  echo "--- RS .out / vm log OOM lines"; grep -h -E 'OutOfMemoryError|kill -9|Killed' $R/logs/hbase-$USER-regionserver-*.out $R/logs/rs-vm-*.log 2>/dev/null | grep -v 'OnOutOfMemoryError=' | head -5
  echo "--- Too many open files"; grep -c -i 'Too many open files' $RSLOG
  echo "--- attacker phases"; grep -E '^(PHASE|SUMMARY)' $R/out/attacker.tsv
  echo "--- attacker conn states"; awk -F'\t' '$1=="CONN"{print $3, $8}' $R/out/attacker.tsv | sed -E 's/-[0-9]+ / /' | sort | uniq -c
} > $R/out/endpoint.txt 2>&1
python3 -I $HS/summarize.py $R > $R/out/summary.txt 2>&1
cat $R/out/summary.txt | tee -a $R/run.log
# ---- stop everything this run started
for p in $RSPID $MPID $ZPID; do kill -TERM $p 2>/dev/null; done
for i in $(seq 30); do kill -0 $RSPID 2>/dev/null || kill -0 $MPID 2>/dev/null || kill -0 $ZPID 2>/dev/null || break; sleep 1; done
for p in $RSPID $MPID $ZPID; do kill -9 $p 2>/dev/null; done
sleep 2
systemctl --user stop c10-rs-$RUN-$$.scope 2>/dev/null
pkill -f "c10_sampler.py $R/s" 2>/dev/null; pkill -f "C10Control probe $R/out" 2>/dev/null
sleep 3
LEFT=$(pgrep -u $USER -af 'Dproc_(zookeeper|master|regionserver)|C10Control|c10_attacker|c10_sampler'); [ -n "$LEFT" ] && note "WARNING: processes left: $LEFT"
ss -ltn | grep -E ':(2181|160[0-3][0-9]) ' && note "WARNING: ports left"
sudo -n dmesg -T 2>/dev/null | tail -100 | grep -i -E 'killed process|out of memory' > $R/out/dmesg-oom.txt
rm -rf $R/hbase $R/tmp
note "run done; folder $(du -sh $R | cut -f1)"
