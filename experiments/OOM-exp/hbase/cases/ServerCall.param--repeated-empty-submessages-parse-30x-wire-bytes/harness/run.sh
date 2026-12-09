#!/bin/bash
# One stage-2 run of hbase:B4 on the local node (pc85). Clean start: new run folder, fresh copy of the distribution,
# fresh hbase.rootdir / ZooKeeper data; the victim daemon runs in a transient systemd scope with MemorySwapMax=0.
# Usage: run.sh <run> <victim: rs|master> <heap: 2g|4g|8g|16g|default> <dist: base|I1|D2> <extra: none|dhist|histfgc|thru|crash|quiet|crashquiet>
#               <budget-s after the last frame byte> "<load steps; separated by ;>"
#   load step = b4client.py arguments without --port (e.g. "--n 64000000" or "--n 134000000 --conns 8");
#   steps run one after the other; the endpoint is watched during every step.
set -u
RUN=$1; VICTIM=$2; HEAP=$3; DIST=$4; EXTRA=$5; BUDGET=$6; LOAD=$7
B=/mydata/jingsong-oom-hbase/B4
HARN=$B/harness
R=$B/runs/$RUN
case $DIST in base) SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7 ;; I1) SRC=$B/hbase-I1 ;; D2) SRC=$B/hbase-D2 ;; *) exit 2 ;; esac
case $VICTIM in rs) PORT=16020; INFO=16030; OBSMODE=get ;; master) PORT=16000; INFO=16010; OBSMODE=list ;; *) exit 2 ;; esac
[ -e $R ] && { echo "run folder $R exists"; exit 2; }
# refuse to start on a dirty node (an earlier run's daemon or listener left up)
if pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | awk '{print $4}' | grep -qE ':(2181|160[0-3][0-9])$'; then
  echo "DIRTY NODE: HBase JVM or listener up; not starting $RUN"; exit 3
fi
mkdir -p $R/pids $R/logs $R/jst
exec > >(tee -a $R/run.log) 2>&1
ts() { date +%s%3N; }
echo "RUN $RUN victim=$VICTIM heap=$HEAP dist=$DIST extra=$EXTRA budget=$BUDGET load=[$LOAD] start=$(ts) $(date)"

export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HBASE_OPTS SERVER_GC_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HADOOP_HOME HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS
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
{ hostname; hostname -f; uname -r; nproc; free -g; swapon --show; java -version 2>&1; } > $R/env.txt 2>&1

# victim flags (design §2.4): budget, GC log, VM output mirror (per pid), per-arm extras; never HBASE_OPTS
VOPTS="-Xloggc:$R/logs/gc-$VICTIM-%p.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
VOPTS="$VOPTS -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/$VICTIM-vm-%p.log"
[ "$HEAP" != default ] && VOPTS="-Xmx$HEAP $VOPTS"
[ "$EXTRA" = histfgc ] && VOPTS="$VOPTS -XX:+PrintClassHistogramBeforeFullGC"
# A1 (2026-12-09 01:15): D2-crash names the first OOM thread in an hs_err file
case $EXTRA in crash|crashquiet) VOPTS="$VOPTS -XX:+CrashOnOutOfMemoryError -XX:ErrorFile=$R/logs/hs_err_pid%p.log" ;; esac
# A2 (2026-12-09 02:20): quiet runs start neither the /jmx sampler nor the jstack sampler
QUIET=0; case $EXTRA in quiet|crashquiet) QUIET=1 ;; esac
echo "VICTIM_OPTS $VOPTS"

$H/bin/hbase-daemon.sh start zookeeper
if [ $VICTIM = master ]; then
  ( export HBASE_MASTER_OPTS="$VOPTS"; systemd-run --user --scope -p MemorySwapMax=0 --unit=b4-m-$RUN-$$ $H/bin/hbase-daemon.sh start master )
  $H/bin/hbase-daemon.sh start regionserver
else
  $H/bin/hbase-daemon.sh start master
  ( export HBASE_REGIONSERVER_OPTS="$VOPTS"; systemd-run --user --scope -p MemorySwapMax=0 --unit=b4-rs-$RUN-$$ $H/bin/hbase-daemon.sh start regionserver )
fi
for i in $(seq 1 180); do
  grep -q "Master has completed initialization" $R/logs/hbase-*-master-*.log 2>/dev/null && break; sleep 1
done
VD=$VICTIM; [ $VICTIM = rs ] && VD=regionserver
VPID=$(cat $R/pids/hbase-*-$VD.pid)
echo "READY t=$(ts) after ${i}s VPID=$VPID"
jcmd $VPID VM.flags > $R/vmflags.txt 2>&1
ps -o args= -p $VPID > $R/victim-args.txt
for d in zookeeper master regionserver; do p=$(cat $R/pids/hbase-*-$d.pid 2>/dev/null) && echo "$d $p $(jcmd $p VM.flags 2>/dev/null | grep -oE -- '-XX:MaxHeapSize=[0-9]+')"; done > $R/daemons.txt
CG=$(sed -n 's/^0:://p' /proc/$VPID/cgroup)
{ echo "cgroup=$CG"; for f in memory.max memory.swap.max memory.high; do echo "$f=$(cat /sys/fs/cgroup$CG/$f 2>&1)"; done; } > $R/cgroup.txt
curl -s localhost:$INFO/conf > $R/victim-conf.xml
python3 $HARN/conf_extract.py $R/victim-conf.xml > $R/conf-extract.txt

STOPF=$R/STOP
# observer (user victim; creates b4obs, then 1-s get/list)
OBSV=10; [ "$EXTRA" = thru ] && OBSV=1024
HADOOP_USER_NAME=victim B4_OBS_VLEN=$OBSV B4_OBS_MODE=$OBSMODE B4_OBS_LOG=$R/observer.log B4_STOP=$STOPF \
  $H/bin/hbase shell -n $HARN/observer.rb > $R/observer.out 2>&1 &
OPID=$!
for i in $(seq 1 120); do grep -q SETUP_DONE $R/observer.log 2>/dev/null && break; sleep 1; done
echo "OBSERVER setup t=$(ts) $(grep SETUP_DONE $R/observer.log)"
sleep 30
jcmd $VPID GC.class_histogram > $R/histo-pre.txt 2>&1
echo "HISTO_PRE (B, after full GC) t=$(ts) $(tail -1 $R/histo-pre.txt)"

SPID=""; TPID=""
[ $QUIET = 0 ] && { python3 $HARN/sampler.py $VPID $VICTIM $STOPF > $R/sampler.jsonl 2>$R/sampler.err & SPID=$!; }
jstat -gc -t $VPID 250 > $R/jstat.txt 2>&1 &
JPID=$!
[ $QUIET = 0 ] && { python3 $HARN/jst.py $VPID $R/jst $STOPF 2>$R/jst.err & TPID=$!; }
echo "SAMPLERS quiet=$QUIET sampler=$SPID jst=$TPID jstat=$JPID"
DPID=""
if [ "$EXTRA" = dhist ]; then
  ( while [ ! -e $STOPF ] && kill -0 $VPID 2>/dev/null; do echo "# t=$(ts)"; timeout 60 jmap -histo $VPID | head -14; echo "# end t=$(ts)"; sleep 3; done ) > $R/dhist.txt 2>&1 &
  DPID=$!
fi
echo "BASELINE 30 s t=$(ts)"
sleep 30

IFS=';' read -ra STEPS <<< "$LOAD"
n=${#STEPS[@]}; idx=0; ENDT=""
for st in "${STEPS[@]}"; do
  idx=$((idx+1)); st=$(echo $st)
  echo "STEP $idx/$n [$st] t=$(ts)"
  python3 -I $HARN/b4client.py --host $(hostname -f) --port $PORT --wait $BUDGET $st >> $R/client.log 2>>$R/client.err &
  CPID=$!
  t0=$(date +%s)
  while kill -0 $CPID 2>/dev/null; do
    if ! kill -0 $VPID 2>/dev/null; then
      [ -z "$ENDT" ] && { ENDT=$(ts); echo "VICTIM_GONE t=$ENDT during step $idx"; }
      [ $(( $(ts) - ENDT )) -gt 30000 ] && { kill $CPID; break; }
    fi
    if [ $(( $(date +%s) - t0 )) -gt $(( BUDGET + 600 )) ]; then echo "STEP_TIMEOUT t=$(ts)"; kill $CPID; break; fi
    sleep 0.25
  done
  wait $CPID 2>/dev/null
  echo "STEP_END $idx t=$(ts)"
  kill -0 $VPID 2>/dev/null || { [ -z "$ENDT" ] && { ENDT=$(ts); echo "VICTIM_GONE t=$ENDT after step $idx"; }; break; }
done
grep -vE " (CONNECT) " $R/client.log | tail -40
echo "OBSERVE start t=$(ts) (60 s)"
sleep 60
if kill -0 $VPID 2>/dev/null; then
  # H2 (2026-12-09 01:49): no post-run histogram on a victim whose attacking calls were not all answered (it is still
  # inside the parse; T-8G's GC.class_histogram at +1,280 s raised the OOM itself, after the stopping budget)
  if tail -1 $R/client.log | grep -qE "answered=([0-9]+)/\1$"; then
    jcmd $VPID GC.class_histogram > $R/histo-post.txt 2>&1
    echo "HISTO_POST t=$(ts) $(tail -1 $R/histo-post.txt)"
  else
    echo "HISTO_POST skipped t=$(ts) (victim stalled: $(tail -1 $R/client.log | grep -oE 'answered=[0-9/]+'))"
  fi
  echo "VICTIM alive at end"
else
  echo "VICTIM dead at end (gone t=$ENDT)"
fi
touch $STOPF
sleep 3
kill $JPID $SPID $TPID $DPID 2>/dev/null; sleep 5; kill -9 $JPID $SPID $TPID $DPID $OPID 2>/dev/null

# stop daemons (data is discarded: TERM, then KILL after 30 s)
for d in regionserver master zookeeper; do
  f=$(ls $R/pids/hbase-*-$d.pid 2>/dev/null) || continue
  p=$(cat $f); kill $p 2>/dev/null
  for i in $(seq 1 30); do kill -0 $p 2>/dev/null || break; sleep 1; done
  kill -9 $p 2>/dev/null && echo "killed -9 $d $p"
done
pkill -9 -u $USER -f "$R/hbase" 2>/dev/null
sleep 2
echo "LEFT java: $(pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' | tr '\n' ' ')"
echo "LEFT listeners: $(ss -ltn | awk '{print $4}' | grep -E ':(2181|160[0-3][0-9])$' | tr '\n' ' ')"

# endpoint extraction
OUT=$(ls $R/logs/hbase-*-$VD-*.out)
LOG=$(ls $R/logs/hbase-*-$VD-*.log)
{ echo "== victim .out (OOM / kill lines)"; grep -nE "OutOfMemoryError|OnOutOfMemoryError|kill -9|Killed" $OUT
  echo "== victim VM tty log"; grep -hnE "OutOfMemoryError|OnOutOfMemoryError|Executing" $R/logs/$VICTIM-vm-*.log 2>/dev/null | grep -v "^[0-9]*:-X" | sed 's/&quot;/"/g'
  echo "== victim log: unable to read call parameter / OOM / abort"; grep -nE "unable to read call parameter|OutOfMemory|ABORTING|exitIfOOME|Run out of memory" $LOG | grep -v vmInputArguments | head -20 | cut -c1-400
  echo "== victim log: OOM stack (first)"; grep -n -A25 -m1 "java.lang.OutOfMemoryError" $LOG | cut -c1-300
  echo "== victim log tail"; tail -5 $LOG | cut -c1-400
  echo "== GC log tail"; tail -12 $R/logs/gc-$VICTIM-pid$VPID.log | cut -c1-300
  echo "== hs_err (A1)"; for e in $R/logs/hs_err_pid*.log; do [ -f "$e" ] && { echo "$e"; grep -m3 -E "^# (java|Internal|Out|Java)|OutOfMemory" $e; grep -A45 -m1 "^Current thread" $e; }; done
  echo "== dmesg"; sudo dmesg -T | tail -5 | grep -iE "oom|killed process" || echo "(no kernel OOM line)"
} > $R/endpoint.txt 2>&1
cat $R/endpoint.txt
# trim: drop the distribution copy and table data; keep logs, gc logs, histograms, sampler/client logs
rm -rf $R/hbase $R/tmp
echo "END $RUN t=$(ts) $(date) size=$(du -sh $R | cut -f1)"
