#!/bin/bash
# U31 one run on pc85 (design §2.5-§2.8; adapted from S1's run.sh and A4's hrun.sh). Env:
#   RUN ARM HEAP(2g|4g|8g|def) [RUNMODE(normal|r0|stock) DIST(base|i1) MODE(slow|fast) CONNS(3950) PAR(32) PAUSEAT(1000,2000)
#   CLOSEAFTER(0|1) CALLS(2) METHOD(gbl|batch) M(100) TPATH(/user/attacker/c/legal) NOFILE(65536) DUMP(0|1) DEBUGIPC(0|1)
#   EAUTO(0|1: extension E if the cap is reached without OOM) EXT(0|1: E from the start) WAITCAP(s after the cap, 300)
#   WAITE(s after the E cap, 900) HOLD(300) RECOV(120) KICK(1)]
# Clean start: fresh distribution copy, the golden name directory restored (copied), fresh NameNode JVM in a transient
# scope with swap 0; the DataNode reuses golden/data (the workload writes no blocks).
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; RUNMODE=${RUNMODE:-normal}; DIST=${DIST:-base}; MODE=${MODE:-slow}
CONNS=${CONNS:-3950}; PAR=${PAR:-32}; PAUSEAT=${PAUSEAT:-1000,2000}; CLOSEAFTER=${CLOSEAFTER:-0}; CALLS=${CALLS:-2}
METHOD=${METHOD:-gbl}; M=${M:-100}; TPATH=${TPATH:-/user/attacker/c/legal}; NOFILE=${NOFILE:-65536}; DUMP=${DUMP:-0}
DEBUGIPC=${DEBUGIPC:-0}; EAUTO=${EAUTO:-0}; EXT=${EXT:-0}; WAITCAP=${WAITCAP:-300}; WAITE=${WAITE:-900}
HOLD=${HOLD:-300}; RECOV=${RECOV:-120}; KICK=${KICK:-1}
BASE=/mydata/jingsong-oom/U31; HN=$BASE/harness; G=$BASE/golden
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,cmd}
cp -a $BASE/dist-$DIST $R/hadoop
cp -a $G/name $R/name
HD=$R/hadoop
cp -r $HD/etc/hadoop/. $R/conf/
bash $HN/mkconf.sh $R/conf $H $R/name $G/data $R/tmp
[ "$DEBUGIPC" = 1 ] && echo "log4j.logger.org.apache.hadoop.ipc.Server=DEBUG" >> $R/conf/log4j.properties
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
unset HADOOP_HEAPSIZE_MAX HADOOP_HEAPSIZE HADOOP_OPTS HDFS_NAMENODE_OPTS
ulimit -n 65536
log() { echo "$(date +%s.%N | cut -c1-14) $(date +%T) $*" | tee -a $R/run.log; }
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP RUNMODE=$RUNMODE DIST=$DIST MODE=$MODE CONNS=$CONNS PAR=$PAR PAUSEAT=$PAUSEAT CLOSEAFTER=$CLOSEAFTER CALLS=$CALLS METHOD=$METHOD M=$M TPATH=$TPATH NOFILE=$NOFILE DUMP=$DUMP DEBUGIPC=$DEBUGIPC EAUTO=$EAUTO EXT=$EXT WAITCAP=$WAITCAP HOLD=$HOLD RECOV=$RECOV KICK=$KICK"
sha256sum $HD/share/hadoop/common/hadoop-common-3.4.2.jar $HD/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar | cut -c1-16 > $R/jars.sha
INSTR="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -XX:OnOutOfMemoryError=$HN/onoom.sh"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"
T00=$(date +%s)
# the NameNode's nofile limit (D9): 65,536 in every arm except TB (1,024)
# (sudo/PAM inside the scope resets the shell ulimit to the node's 1,048,576, so the limit is set with prlimit; amendment A2)
$SCOPE HDFS_NAMENODE_OPTS="$INSTR" /usr/bin/prlimit --nofile=$NOFILE:$NOFILE $HD/bin/hdfs --daemon start namenode
sleep 3; PID=$(cat $R/pids/hadoop-*-namenode.pid)
HADOOP_HEAPSIZE_MAX=2g hdfs --daemon start datanode
timeout 900 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
log "victim pid $PID; safe mode: $(tail -1 $R/safemode.log) after $(( $(date +%s) - T00 )) s"
echo $PID > $R/victim.pid
NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log); NNOUT=${NNLOG%.log}.out
fsn() { curl -s -m 10 "http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystem" | grep -E '"(BlocksTotal|MissingBlocks|FilesTotal|CorruptBlocks)"' | tr -s ' \n' ' '; }
sleep 5; log "start check: $(fsn)"
sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxHeapSize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
grep "open files" /proc/$PID/limits >> $R/vmflags.txt
log "NN $(grep -o 'MaxHeapSize=[0-9]*' $R/vmflags.txt | head -1) $(grep 'open files' /proc/$PID/limits | tr -s ' ')"
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  swapon --show; free -m; uname -r; java -version 2>&1; nproc; df -h /mydata; sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem net.core.somaxconn; } > $R/env.txt 2>&1
for k in ipc.server.max.connections ipc.client.idlethreshold ipc.client.kill.max ipc.client.connection.maxidletime \
  ipc.client.connection.idle-scan-interval.ms ipc.server.purge.interval ipc.server.max.response.size ipc.server.read.threadpool.size \
  ipc.server.listen.queue.size ipc.server.handler.queue.size ipc.maximum.data.length dfs.namenode.handler.count \
  dfs.namenode.fs-limits.max-blocks-per-file dfs.namenode.fs-limits.min-block-size dfs.ls.limit dfs.batched.ls.limit \
  dfs.namenode.accesstime.precision dfs.block.access.token.enable hadoop.security.authentication dfs.permissions.enabled \
  dfs.namenode.service.rpc-address dfs.replication; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt
# sampler (1 s): epoch_ms VmRSS_kB SentBytes ReceivedBytes RpcProcessingTimeNumOps CallQueueLength NumOpenConnections NumDroppedConnections GetBlockLocations
J1="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020"
J2="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=NameNodeActivity"
( while [ -e /proc/$PID ]; do
    j=$(curl -s -m 1 "$J1"); k=$(curl -s -m 1 "$J2")
    g() { echo "$1" | grep -o "\"$2\" : [0-9.E-]*" | head -1 | awk '{print $3}'; }
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} $(g "$j" SentBytes) $(g "$j" ReceivedBytes) $(g "$j" RpcProcessingTimeNumOps) $(g "$j" CallQueueLength) $(g "$j" NumOpenConnections) $(g "$j" NumDroppedConnections) $(g "$k" GetBlockLocations)"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
CP=$HN:$(hadoop classpath)
HADOOP_USER_NAME=victim java -Xmx256m -cp $CP NnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30
summ() { awk 'function p(k,v){printf "%s=%s ", k, v}
       $4=="org.apache.hadoop.hdfs.protocol.proto.HdfsProtos$LocatedBlockProto"{p("LBP",$2)}
       $4=="org.apache.hadoop.hdfs.protocol.proto.ClientNamenodeProtocolProtos$GetBlockLocationsResponseProto"{p("GBLResp",$2)}
       $4=="org.apache.hadoop.hdfs.protocol.proto.ClientNamenodeProtocolProtos$GetBatchedListingResponseProto"{p("GBatchResp",$2)}
       $4=="org.apache.hadoop.ipc.Server$RpcCall"{p("RpcCall",$2)}
       $4=="org.apache.hadoop.ipc.Server$Connection"{p("Connection",$2)}
       $4=="sun.nio.ch.SelectionKeyImpl"{p("SelKey",$2)}
       $1=="Total"{p("liveMB", sprintf("%.1f",$3/1048576))}' $1; }
histo() { local t0=$(date +%s); timeout 600 jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1; log "H $1 ($(( $(date +%s) - t0 )) s): $(summ $R/histo-$1.txt)"; }
oom_seen() { [ -e $R/oom-first.txt ] || [ -e $R/cmd/oom ] || grep -q OutOfMemoryError $NNLOG $NNOUT 2>/dev/null || [ ! -e /proc/$PID ]; }
probe_stats() { awk -v a=$1 -v b=$2 '$1>=a && $1<b {n++; if ($3=="OK") ok++} END {printf "probe %d/%d OK", ok, n}' $R/probe.log; }
histo base
APID=""
atk() { # $1 cmd dir, rest KeepConn args (background; sets APID)
  local d=$1; shift
  bash -c "ulimit -n 65536; exec java -Xmx4g -cp $CP KeepConn --host $H --port 8020 --cmd-dir $d $*" > $d.jsonl 2> $d.err &
  APID=$!
}
wait_done() { # $1 cmd dir: until capdone-* appears or the attacker exits (timeout $2 s)
  local i=0; while [ -z "$(ls $1/capdone-* 2>/dev/null)" ] && kill -0 $APID 2>/dev/null && [ $i -lt $(( $2 * 5 )) ]; do sleep 0.2; i=$((i+1)); done; }
closeatk() { touch $1/close; local i=0; while kill -0 $APID 2>/dev/null && [ $i -lt 150 ]; do sleep 0.2; i=$((i+1)); done; kill $APID 2>/dev/null; }
TS=$(date +%s)
if [ $RUNMODE = r0 ]; then
  mkdir -p $R/cmd/a1 $R/cmd/a2 $R/cmd/b $R/cmd/c $R/cmd/e
  log "R0 (a) fast single call legal, decode"; atk $R/cmd/a1 --path /user/attacker/c/legal --mode fast --calls 1 --conns 1 --par 1 --close-after 1 --decode 1; wait_done $R/cmd/a1 120; closeatk $R/cmd/a1
  log "R0 (a) legal: $(grep '"conn"' $R/cmd/a1.jsonl | cut -c1-600)"
  atk $R/cmd/a2 --path /user/attacker/w/wide --mode fast --calls 1 --conns 1 --par 1 --close-after 1 --decode 1; wait_done $R/cmd/a2 120; closeatk $R/cmd/a2
  log "R0 (a) wide: $(grep '"conn"' $R/cmd/a2.jsonl | cut -c1-600)"
  sleep 5; histo a
  log "R0 (b) 20 connections slow pair legal, kept"; atk $R/cmd/b --path /user/attacker/c/legal --mode slow --calls 2 --conns 20 --par 4; BPID=$APID; wait_done $R/cmd/b 300
  log "R0 (b): $(grep -E '"capdone"' $R/cmd/b.jsonl | cut -c1-300)"; sleep 15; histo b
  log "R0 (c) 20 connections slow single call legal, kept; ss during the pauses"
  atk $R/cmd/c --path /user/attacker/c/legal --mode slow --calls 1 --conns 20 --par 4; CPID=$APID
  for i in 1 2 3 4 5 6; do { echo "== $(date +%s%3N)"; ss -tmi "( sport = :8020 or dport = :8020 )" | head -400; } >> $R/ss-c.txt; sleep 1; done
  wait_done $R/cmd/c 300; sleep 15; histo c
  log "R0 (d) dump"
  f=$R/d.hprof; t0=$(date +%s); timeout 900 jmap -dump:live,format=b,file=$f $PID > $R/jmap-d.log 2>&1
  log "D d: $(tail -1 $R/jmap-d.log) size $(stat -c %s $f) in $(( $(date +%s) - t0 )) s"
  t0=$(date +%s); python3 -I $HN/hprof-paths.py $f --max 60 > $R/paths-d.txt 2>&1
  log "D d analysed in $(( $(date +%s) - t0 )) s: $(grep -m1 '^SUMMARY' $R/paths-d.txt) | $(grep -m1 '^RPCCALLS' $R/paths-d.txt)"
  echo "$RUN d.hprof size $(stat -c %s $f) sha256 $(sha256sum $f | cut -c1-16) deleted $(date '+%F %T')" >> $BASE/deleted-dumps.txt; rm -f $f
  log "R0 (e) 5 connections slow pair wide, kept"; atk $R/cmd/e --path /user/attacker/w/wide --mode slow --calls 2 --conns 5 --par 5; EPID=$APID; wait_done $R/cmd/e 120; sleep 15; histo e
  log "R0 (f) close all 45"; for d in b c e; do touch $R/cmd/$d/close; done; sleep 5; kill $BPID $CPID $EPID 2>/dev/null
  log "closed: $(grep -h '"closed"' $R/cmd/b.jsonl $R/cmd/c.jsonl $R/cmd/e.jsonl | cut -c1-120 | tr '\n' ' ')"
  sleep 55; histo f
  RECOV=0
else
  mkdir -p $R/cmd/main
  if [ $RUNMODE = stock ]; then
    log "attacker start: StockKeep"
    bash -c "ulimit -n 65536; HADOOP_USER_NAME=attacker exec java -Xmx4g -cp $CP StockKeep hdfs://$H:8020 $TPATH $CONNS $PAR $R/cmd/main" > $R/cmd/main.jsonl 2> $R/cmd/main.err &
    APID=$!
  else
    log "attacker start"
    [ "$EXT" = 1 ] && touch $R/cmd/main/keepalive
    atk $R/cmd/main --path $TPATH --method $METHOD --m $M --mode $MODE --calls $CALLS --conns $CONNS --par $PAR --close-after $CLOSEAFTER --pause-at ${PAUSEAT:-none} --pause-s 45
  fi
  TE=""; TC=""; EUSED=$EXT; DONEPAUSE=""; HPIDS=""
  while true; do
    NOW=$(date +%s)
    for pf in $(ls $R/cmd/main/paused-* 2>/dev/null); do
      n=${pf##*-}; case " $DONEPAUSE " in *" $n "*) continue;; esac
      DONEPAUSE="$DONEPAUSE $n"; ( sleep 15; [ -z "$(ls $R/oom-first.txt 2>/dev/null)" ] && histo c$n ) & HPIDS="$HPIDS $!"
    done
    if [ -z "$TE" ] && oom_seen; then
      TE=$(date +%s); touch $R/cmd/main/stop
      log "endpoint seen after $(( TE - TS )) s (oom-first $(cat $R/oom-first.txt 2>/dev/null | head -1); attacker oom file $([ -e $R/cmd/main/oom ] && echo yes || echo no); NN $([ -e /proc/$PID ] && echo alive || echo gone))"
      log "attacker at endpoint: $(grep -c '"ev":"conn"' $R/cmd/main.jsonl) answered, $(grep -c conn_error $R/cmd/main.jsonl) errors"
      [ -e /proc/$PID ] && timeout 60 jcmd $PID Thread.print > $R/threads-endpoint.txt 2>&1
      [ -e /proc/$PID ] && histo endpoint
    fi
    [ -n "$TE" ] && [ $(date +%s) -ge $(( TE + HOLD )) ] && { log "hold $HOLD s done"; break; }
    if [ -z "$TE" ] && [ -z "$TC" ] && [ -n "$(ls $R/cmd/main/capdone-* 2>/dev/null)" ]; then
      TC=$(date +%s); log "cap reached ($(ls $R/cmd/main/ | grep capdone | tr '\n' ' ')) after $(( TC - TS )) s; $(grep -m1 capdone $R/cmd/main.jsonl | cut -c1-250)"
      ( sleep 15; [ -z "$(ls $R/oom-first.txt 2>/dev/null)" ] && histo cap ) & HPIDS="$HPIDS $!"
    fi
    if [ -z "$TE" ] && [ -n "$TC" ]; then
      if [ "$EAUTO" = 1 ] && [ "$EUSED" = 0 ] && [ $(date +%s) -ge $(( TC + WAITCAP )) ]; then
        EUSED=1; log "extension E: no OOM $WAITCAP s after the cap: keep-alive on, cap 6000"
        touch $R/cmd/main/keepalive; echo 6000 > $R/cmd/main/cap.tmp; mv $R/cmd/main/cap.tmp $R/cmd/main/cap
        rm -f $R/cmd/main/capdone-*; TC=""; WAITCAP=$WAITE
      elif [ $(date +%s) -ge $(( TC + WAITCAP )) ]; then
        log "no endpoint $WAITCAP s after the cap"; histo capend; break
      fi
    fi
    ! kill -0 $APID 2>/dev/null && { log "attacker exited"; break; }
    sleep 1
  done
  for hp in $HPIDS; do wait $hp 2>/dev/null; done
  if [ -e /proc/$PID ]; then
    timeout 60 jcmd $PID Thread.print > $R/threads-attackend.txt 2>&1
    log "live handlers at attack end: $(grep -c '^"IPC Server handler' $R/threads-attackend.txt); Responder $(grep -c '^"IPC Server Responder' $R/threads-attackend.txt) Reader $(grep -c '^"Socket Reader' $R/threads-attackend.txt) Listener $(grep -c '^"IPC Server listener' $R/threads-attackend.txt)"
  fi
  TCL=$(date +%s); closeatk $R/cmd/main
  log "attacker closed: $(grep -E '"ev":"(end|closed)"' $R/cmd/main.jsonl | cut -c1-250 | tr '\n' ' ')"
  while [ $(( $(date +%s) - TCL )) -lt $RECOV ] && [ -e /proc/$PID ]; do sleep 2; done
  log "recovery window end ($(probe_stats $(( TCL * 1000 )) $(date +%s%3N)) in the window)"
  [ -e /proc/$PID ] && histo afterclose
fi
if [ "$KICK" = 1 ] && [ -e /proc/$PID ]; then
  mkdir -p $R/cmd/kick
  atk $R/cmd/kick --path /user/attacker/c/legal --mode slow --calls 2 --conns 1 --par 1
  wait_done $R/cmd/kick 120   # 300 s up to ca-2, 120 s from ca-3 on (amendment A3): an unanswered kick after an OOM only waits
  log "kick: $(grep -E '"conn"|conn_error' $R/cmd/kick.jsonl | cut -c1-300)"
  sleep 30; [ -e /proc/$PID ] && histo afterkick
  closeatk $R/cmd/kick
fi
if [ -e /proc/$PID ]; then
  VICTIM=alive
  timeout 60 jcmd $PID Thread.print > $R/threads-end.txt 2>&1
  log "live handlers at end: $(grep -c '^"IPC Server handler' $R/threads-end.txt); Responder $(grep -c '^"IPC Server Responder' $R/threads-end.txt)"
  jstat -gc $PID > $R/jstat-end.txt 2>&1
  log "end check: $(fsn)"
else VICTIM=exited; fi
log "victim $VICTIM; $(probe_stats $(( TS * 1000 )) $(date +%s%3N)) since attacker start"
kill $PROBE $SAMP $JST 2>/dev/null
hdfs --daemon stop datanode; [ -e /proc/$PID ] && hdfs --daemon stop namenode
sleep 3
for p in $(ps -u $(id -un) -o pid=,args= | grep -F "$R/" | grep -v -E 'run\.sh|batch\.sh|grep' | awk '{print $1}'); do kill -9 $p 2>/dev/null; done
{ echo "victim=$VICTIM"
  echo "--- first OOM in log (with 40 lines)"; grep -n -m1 -B2 -A40 'OutOfMemoryError' $NNLOG | cut -c1-400
  echo "--- OOM counts: log $(grep -c OutOfMemoryError $NNLOG) .out $(grep -c OutOfMemoryError $NNOUT)"
  echo "--- markers"; grep -n -E 'Bug in read selector|Exiting with status|SHUTDOWN_MSG|Out of Memory in server select|DIAG-I1|GC overhead|Requested array|ExitUtil|Exception in thread|Too many open files' $NNLOG | cut -c1-300 | head -40
  echo "--- Large response size count $(grep -c 'Large response size' $NNLOG); first 2:"; grep -m2 'Large response size' $NNLOG | cut -c1-300
  echo "--- OOM call lines (first 12)"; grep -E 'OutOfMemoryError' $NNLOG | grep -o -E 'IPC Server handler [0-9]+ on default port 8020, call Call#[0-9]+ Retry#[-0-9]+ [A-Za-z.]+' | head -12
  echo "--- .out"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $NNOUT | head -40
  echo "--- NN log size"; du -b $NNLOG
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- oom-first (A2)"; cat $R/oom-first.txt 2>/dev/null; for n in $(grep -o "nid 0x[0-9a-f]*" $R/oom-first.txt 2>/dev/null | cut -d" " -f2); do echo "thread $n: $(cat $R/threads-endpoint.txt $R/threads-attackend.txt 2>/dev/null | grep -m1 "nid=$n " | cut -c1-120)"; done
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
if [ "$DEBUGIPC" = 1 ]; then
  grep -E 'Wrote partial|Wrote [0-9]+ bytes|disconnecting client|OutOfMemoryError' $NNLOG | grep -v -E 'getServiceStatus|sendHeartbeat|blockReport|blockReceivedAndDeleted|versionRequest|registerDatanode|cacheReport|getTransactionID|getFileInfo|mkdirs|delete' | cut -c1-260 > $R/ipc-debug.txt
fi
for f in $R/*.hprof; do [ -e "$f" ] || continue
  t0=$(date +%s); python3 -I $HN/hprof-oome.py $f > $R/oome-$(basename $f .hprof).txt 2>&1; log "hprof-oome $(basename $f) in $(( $(date +%s) - t0 )) s: $(sed -n 2,4p $R/oome-$(basename $f .hprof).txt | tr '\n' ' ' | cut -c1-300)"
  if [ "${PATHS_ON_DUMP:-0}" = 1 ]; then t0=$(date +%s); timeout 1200 python3 -I $HN/hprof-paths.py $f --max 5 > $R/paths-oom.txt 2>&1
    log "hprof-paths on the OOM dump ($(( $(date +%s) - t0 )) s, exit $?): $(grep -m1 '^SUMMARY' $R/paths-oom.txt) | $(grep -m1 '^RPCCALLS' $R/paths-oom.txt)"; fi
  echo "$RUN $(basename $f) size $(stat -c %s $f) sha256 $(sha256sum $f | cut -c1-16) deleted $(date '+%F %T')" >> $BASE/deleted-dumps.txt; rm -f "$f"
done
python3 -I $HN/gcstw.py $R > $R/gcstw.txt 2>&1
python3 -I $HN/summarize.py $R > $R/summary.txt 2>&1
rm -rf "${R:?}"/hadoop "${R:?}"/name "${R:?}"/tmp
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[N]nProbe|[K]eepConn|[S]tockKeep' | grep -c .)"
