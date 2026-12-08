#!/bin/bash
# B30 one run on pc89 (B30 design §2.5-§2.8; S1's run.sh adapted, changes listed in amendments.md N2). Env:
#   RUN ARM HEAP(2g|4g|8g|12g|16g|def) [RUNMODE(normal|stock|i1rd|r0) TPATH(/user/attacker/d/f00) PATHS(file of paths: sent
#   instead of TPATH x M) C(10) M(100) DUR(attack cap s, 600) HOLD(s after the endpoint, 120) RECOV(120) DUMP(0|1)
#   DUMPW0(1: heap dump on OOM only until wave 0 is answered, then switched off with jinfo; T-16G) DIST(base|i1)
#   JST2(1: thread-dump summary every 2 s) ENDHISTO(1: class histogram at the endpoint)]
# Clean start: fresh distribution copy, the golden name directory restored (copied), fresh NameNode JVM; the DataNode
# reuses <GOLD>/data (the workload writes no blocks; BlocksTotal/MissingBlocks checked at start and end).
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; RUNMODE=${RUNMODE:-normal}; TPATH=${TPATH:-/user/attacker/d/f00}; C=${C:-10}; M=${M:-100}
PATHS=${PATHS:-}; DUMPW0=${DUMPW0:-0}
DUR=${DUR:-600}; HOLD=${HOLD:-120}; RECOV=${RECOV:-120}; DUMP=${DUMP:-0}; DIST=${DIST:-base}; GOLD=${GOLD:-golden}
JST2=${JST2:-1}; ENDHISTO=${ENDHISTO:-1}; export EXTRA_HDFS=${EXTRA_HDFS:-}
BASE=/mydata/jingsong-oom/B30; HN=$BASE/harness; G=$BASE/$GOLD
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,tsamples}
cp -a $BASE/dist-$DIST $R/hadoop
cp -a $G/name $R/name
HD=$R/hadoop
cp -r $HD/etc/hadoop/. $R/conf/
bash $HN/mkconf.sh $R/conf $H $R/name $G/data $R/tmp
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
unset HADOOP_HEAPSIZE_MAX HADOOP_HEAPSIZE HADOOP_OPTS HDFS_NAMENODE_OPTS
ulimit -n 65536
log() { echo "$(date +%s.%N | cut -c1-14) $*" | tee -a $R/run.log; }
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP RUNMODE=$RUNMODE TPATH=$TPATH PATHS=$PATHS DUMPW0=$DUMPW0 C=$C M=$M DUR=$DUR HOLD=$HOLD RECOV=$RECOV DUMP=$DUMP DIST=$DIST GOLD=$GOLD EXTRA_HDFS=$EXTRA_HDFS"
sha256sum $HD/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar | cut -c1-16 > $R/hdfs-jar.sha

INSTR="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
# amendment A2: on the first OutOfMemoryError the JVM runs onoom.sh (time and thread of the first OOM -> oom-first.txt)
INSTR="$INSTR -XX:OnOutOfMemoryError=$HN/onoom.sh"
{ [ "$DUMP" = 1 ] || [ "$DUMPW0" = 1 ]; } && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
# measured JVM in a transient scope with swap 0 and no memory limit (as C1/U2/U6/B9)
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"
T00=$(date +%s)
$SCOPE HDFS_NAMENODE_OPTS="$INSTR" $HD/bin/hdfs --daemon start namenode
sleep 3; PID=$(cat $R/pids/hadoop-*-namenode.pid)
HADOOP_HEAPSIZE_MAX=4g hdfs --daemon start datanode
# note N3 (B30): poll until the NameNode answers and safe mode is OFF (a single "-safemode wait" fails with
# "Connection refused" while the 1.01M-block image is still loading), max 900 s
while [ $(( $(date +%s) - T00 )) -lt 900 ]; do
  hdfs dfsadmin -safemode get > $R/safemode.log 2>&1
  grep -q "Safe mode is OFF" $R/safemode.log && break
  sleep 3; done
log "victim pid $PID; safe mode: $(tail -1 $R/safemode.log) after $(( $(date +%s) - T00 )) s"
echo $PID > $R/victim.pid
NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log); NNOUT=${NNLOG%.log}.out
fsn() { curl -s -m 10 "http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystem" | grep -E '"(BlocksTotal|MissingBlocks|FilesTotal|CorruptBlocks)"' | tr -s ' \n' ' '; }
log "start check: $(fsn)"
sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxHeapSize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
grep "open files" /proc/$PID/limits >> $R/vmflags.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  swapon --show; free -m; uname -r; java -version 2>&1; nproc; df -h /mydata; df -i /mydata; } > $R/env.txt 2>&1
for k in dfs.batched.ls.limit dfs.ls.limit dfs.namenode.fs-limits.max-blocks-per-file dfs.namenode.handler.count \
  dfs.namenode.fs-limits.min-block-size ipc.server.handler.queue.size ipc.server.max.response.size ipc.maximum.data.length \
  ipc.maximum.response.length ipc.server.max.connections dfs.namenode.max.op.size dfs.namenode.max.objects dfs.blocksize \
  dfs.namenode.fslock.fair dfs.namenode.read-lock-reporting-threshold-ms dfs.namenode.accesstime.precision \
  dfs.block.access.token.enable dfs.namenode.caching.enabled dfs.namenode.safemode.threshold-pct dfs.namenode.safemode.extension \
  dfs.blockreport.split.threshold dfs.blockreport.incremental.intervalMsec dfs.namenode.file.close.num-committed-allowed \
  dfs.namenode.service.rpc-address hadoop.security.authentication dfs.permissions.enabled dfs.replication; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt
grep -E "Computing capacity for map|capacity +=|VM type|Max memory" $NNLOG | cut -c1-200 > $R/maps.txt
# sampler (1 s): epoch_ms VmRSS_kB SentBytes RpcProcessingTimeNumOps CallQueueLength NumOpenConnections GetListingOps FilesInGetListingOps
J1="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020"
J2="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=NameNodeActivity"
( while [ -e /proc/$PID ]; do
    j=$(curl -s -m 1 "$J1"); k=$(curl -s -m 1 "$J2")
    g() { echo "$1" | grep -o "\"$2\" : [0-9.E-]*" | head -1 | awk '{print $3}'; }
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} $(g "$j" SentBytes) $(g "$j" RpcProcessingTimeNumOps) $(g "$j" CallQueueLength) $(g "$j" NumOpenConnections) $(g "$k" GetListingOps) $(g "$k" FilesInGetListingOps)"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
JS2=""
if [ "$JST2" = 1 ]; then
  ( i=0; while [ -e /proc/$PID ] && [ ! -e $R/STOP-JS ]; do
      t=$(date +%s%3N); timeout 20 jcmd $PID Thread.print > $R/tsamples/cur.txt 2>/dev/null
      python3 -I $HN/jsum.py $t < $R/tsamples/cur.txt
      [ $((i % 15)) = 0 ] && cp $R/tsamples/cur.txt $R/tsamples/t-$t.txt
      i=$((i+1)); sleep 2; done ) > $R/overlap.log 2>&1 &
  JS2=$!
fi
CP=$HN:$(hadoop classpath)
HADOOP_USER_NAME=victim java -Xmx256m -cp $CP NnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP jstat $JST jsum $JS2 probe $PROBE; baseline 30 s"
sleep 30
histo() { timeout 600 jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1; log "histo-$1 total $(tail -1 $R/histo-$1.txt)"; }
oom_seen() { [ -e $R/oom-first.txt ] || grep -q OutOfMemoryError $NNLOG $NNOUT 2>/dev/null || [ ! -e /proc/$PID ]; }
PSEL="--path $TPATH --m $M"; SPATH=$TPATH; [ -n "$PATHS" ] && { PSEL="--paths $PATHS"; SPATH="@$PATHS"; }
DPATHS=$G/paths-d.txt
atk() { # $1 tag, rest BatchFlood args; background, sets APID
  local tag=$1; shift
  java -Xmx2g -cp $CP BatchFlood --host $H --port 8020 --close-file $R/CLOSE-$tag "$@" > $R/attack-$tag.jsonl 2> $R/attack-$tag.err &
  APID=$!
}
histo base
if [ $RUNMODE = r0 ]; then
  r0show() { log "R0 ($1): $(grep -E '"decoded"|"call"|conn_error' $R/attack-$1.jsonl | cut -c1-420 | tr '\n' ' ')"; }
  log "R0 (a) c=1 m=1 d/f00 calls=3"; atk a --path /user/attacker/d/f00 --c 1 --m 1 --calls 3; wait $APID; r0show a
  sleep 3; histo a
  log "R0 (b) c=1 m=100 d/f00 (repeated) calls=3 with a ~1 s histogram loop (e)"; atk b --path /user/attacker/d/f00 --c 1 --m 100 --calls 3
  i=0; while kill -0 $APID 2>/dev/null && [ $i -lt 600 ]; do
    timeout 120 jcmd $PID GC.class_histogram > $R/histo-b-$i.txt 2>&1; i=$((i+1)); sleep 1; done
  wait $APID; r0show b
  for f in $(ls $R/histo-b-*.txt | sort -t- -k3 -n); do echo "$(basename $f) LB $(awk '$4=="org.apache.hadoop.hdfs.protocol.LocatedBlock"{print $2, $3}' $f) DIWS $(awk '$4=="org.apache.hadoop.hdfs.protocol.DatanodeInfoWithStorage"{print $2, $3}' $f) LBP $(awk '$4 ~ /HdfsProtos\$LocatedBlockProto$/{print $2, $3}' $f) total $(tail -1 $f)"; done > $R/r0b-scan.txt
  log "R0 (b) done, $i histograms; max LocatedBlock: $(sort -k3 -n $R/r0b-scan.txt | tail -1)"
  sleep 3; histo b-end
  log "R0 (c) c=1 distinct d/f00..f99 calls=3"; atk c --paths $DPATHS --c 1 --calls 3; wait $APID; r0show c
  sleep 3; histo c
  log "R0 (d) c=1 m=100 w/wide calls=2"; atk d --path /user/attacker/w/wide --c 1 --m 100 --calls 2; wait $APID; r0show d
  sleep 3; histo d
  log "R0 done"
else
  log "attacker start ($RUNMODE)"; TS=$(date +%s)
  case $RUNMODE in
    normal) atk main $PSEL --c $C;;
    stock)  HADOOP_USER_NAME=attacker java -Xmx4g -cp $CP StockBatch hdfs://$H:8020 $SPATH $M $C $R/CLOSE-main 0 > $R/attack-main.jsonl 2> $R/attack-main.err & APID=$!;;
    i1rd)   HADOOP_USER_NAME=attacker java -Xmx4g -cp $CP StockBatch hdfs://$H:8020 $SPATH $M 1 $R/CLOSE-main 1 > $R/attack-main.jsonl 2> $R/attack-main.err & APID=$!;;
  esac
  TE=""; W0OFF=""
  while true; do
    NOW=$(date +%s)
    if [ "$DUMPW0" = 1 ] && [ -z "$W0OFF" ] && [ -z "$TE" ] && [ "$(grep -c '"ev":"call","conn":[0-9]*,"wave":0,' $R/attack-main.jsonl 2>/dev/null)" -ge "$C" ]; then
      W0OFF=$NOW; jinfo -flag -HeapDumpOnOutOfMemoryError $PID >> $R/vmflags.txt 2>&1
      log "wave 0 answered ($C calls): heap dump on OOM switched off (DUMPW0); $(jinfo -flag HeapDumpOnOutOfMemoryError $PID 2>&1)"
    fi
    if [ -z "$TE" ] && oom_seen; then
      TE=$NOW; log "endpoint seen (OOM in NN log/.out or NN exited) after $(( TE - TS )) s"
      [ -e /proc/$PID ] && timeout 60 jcmd $PID Thread.print > $R/threads-endpoint.txt 2>&1
      [ "$ENDHISTO" = 1 ] && [ -e /proc/$PID ] && histo endpoint
    fi
    [ -n "$TE" ] && [ $NOW -ge $(( TE + HOLD )) ] && break
    [ -z "$TE" ] && [ $NOW -ge $(( TS + DUR )) ] && { log "attack cap $DUR s reached without endpoint"; break; }
    ! kill -0 $APID 2>/dev/null && { log "attacker exited"; break; }
    sleep 1
  done
  if [ -e /proc/$PID ]; then
    timeout 60 jcmd $PID Thread.print > $R/threads-attackend.txt 2>&1
    log "live handlers at attack end: $(grep -c '^"IPC Server handler' $R/threads-attackend.txt)"
  fi
  touch $R/CLOSE-main; sleep 3; kill $APID 2>/dev/null; wait $APID 2>/dev/null
  log "attacker stopped: $(tail -2 $R/attack-main.jsonl | cut -c1-200 | tr '\n' ' ')"
  T0=$(date +%s)
  while [ $(( $(date +%s) - T0 )) -lt $RECOV ] && [ -e /proc/$PID ]; do sleep 2; done
  log "recovery window end"
fi
touch $R/STOP-JS
if [ -e /proc/$PID ]; then
  VICTIM=alive
  timeout 60 jcmd $PID Thread.print > $R/threads-end.txt 2>&1
  log "live handlers at end: $(grep -c '^"IPC Server handler' $R/threads-end.txt)"
  histo end
  jstat -gc $PID > $R/jstat-end.txt 2>&1
  log "end check: $(fsn)"
else VICTIM=exited; fi
log "victim $VICTIM"
kill $PROBE $SAMP $JST $JS2 2>/dev/null
hdfs --daemon stop datanode; [ -e /proc/$PID ] && hdfs --daemon stop namenode
sleep 3
for p in $(ps -u $(id -un) -o pid=,args= | grep -F "$R/" | grep -v -E 'run\.sh|batch\.sh|grep' | awk '{print $1}'); do kill -9 $p 2>/dev/null; done
{ echo "victim=$VICTIM"
  echo "--- first OOM in log (with 40 lines)"; grep -n -m1 -B2 -A40 'OutOfMemoryError' $NNLOG | cut -c1-400
  echo "--- OOM counts: log $(grep -c OutOfMemoryError $NNLOG) .out $(grep -c OutOfMemoryError $NNOUT)"
  echo "--- markers"; grep -n -E 'Bug in read selector|Exiting with status|SHUTDOWN_MSG|Error serializing call response|Out of Memory in server select|DIAG-I1|output error|GC overhead|Requested array|read lock held|ExitUtil|Exception in thread' $NNLOG | cut -c1-300 | head -40
  echo "--- Large response size count $(grep -c 'Large response size' $NNLOG); first 3:"; grep -m3 'Large response size' $NNLOG | cut -c1-300
  echo "--- OOM call lines (first 12)"; grep -E 'OutOfMemoryError' $NNLOG | grep -o -E 'IPC Server handler [0-9]+ on default port 8020, call Call#[0-9]+ Retry#[-0-9]+ [A-Za-z.]+' | head -12
  echo "--- .out"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $NNOUT | head -40
  echo "--- NN log size"; du -b $NNLOG
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- oom-first (A2)"; cat $R/oom-first.txt 2>/dev/null; for n in $(grep -o "nid 0x[0-9a-f]*" $R/oom-first.txt 2>/dev/null | cut -d" " -f2); do echo "thread $n: $(cat $R/threads-endpoint.txt $R/tsamples/t-*.txt 2>/dev/null | grep -m1 "nid=$n " | cut -c1-120)"; done
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
python3 -I $HN/gcstw.py $R > $R/gcstw.txt 2>&1
python3 -I $HN/summarize.py $R > $R/summary.txt 2>&1
rm -rf "${R:?}"/hadoop "${R:?}"/name "${R:?}"/tmp "${R:?}"/tsamples/cur.txt
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[N]nProbe|[B]atchFlood|[S]tockBatch' | grep -c .)"
