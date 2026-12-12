#!/bin/bash
# B32 Kerberos arm at the SHIPPED heap (B32-shipped, 2026-12-12): one run on pc72 against the Kerberos kit (../../README.md).
# Copy of the 2 GiB arm's run.sh (../../B32/harness/run.sh); changes (DESIGN.md §3): kit state KR=/mydata/jingsong-oom/kerberos-shipped,
# run data under $KR/B32; daemons started by start-hdfs-shipped.sh (HEAP=def -> no HADOOP_HEAPSIZE_MAX for the DataNode -> no
# -Xmx, JVM default heap, as stage 2's T-def); the jstack / class histogram at phaseA_end get a 600 s timeout instead of 120 s
# (a 30 GiB heap in full-GC thrash). Everything else unchanged.
# Adapted from the B32-sec run-net.sh (stage3b-client-trigger/logs/B32/pc91-3b-B32-sec/harness/run-net.sh), itself stage 2's
# run.sh. Changes (DESIGN.md §3): NN/DN come up via the kit's start-hdfs.sh (Kerberos conf, RD=<run dir>, FRESH=1, both
# daemons in the swap-0 systemd scope via DAEMON_WRAP; shipped security-logger defaults restored in NN_OPTS/DN_OPTS); the
# victim probe logs in from the keytab as victim@EXAMPLE.COM; JMX over HTTPS (9865/9871, curl -sk); the attacker runs
# under `env -i` with a classpath holding only the HeaderStall classes (no Hadoop jar, no krb5/ticket/Hadoop variable,
# no block-pool id); no controls inside a run (K-PLAIN is its own arm); HISTO_A=1 takes a class histogram when the
# attacker logs phaseA_end; JSTACK_A=1 takes a jstack then; daemons and helpers stopped by recorded PID (no pkill -f).
# Env: RUN ARM HEAP MODE [CAP X GAP TRICKLE POST POSTGAP POSTX HOLD TCAP DUMP CONTINUE HISTO_A JSTACK_A NNHEAP RUNS_DIR]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; MODE=${MODE:?}
CAP=${CAP:-32}; X=${X:-134217728}; GAP=${GAP:-0.25}; TRICKLE=${TRICKLE:-20}; POST=${POST:-300}; POSTGAP=${POSTGAP:-2}
POSTX=${POSTX:-1048576}; HOLD=${HOLD:-0}; TCAP=${TCAP:-600}; DUMP=${DUMP:-0}; CONTINUE=${CONTINUE:-0}
HISTO_A=${HISTO_A:-0}; JSTACK_A=${JSTACK_A:-0}; NNHEAP=${NNHEAP:-4g}
NOFILE=16384
K=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/kerberos
export KR=/mydata/jingsong-oom/kerberos-shipped
BASE=$KR/B32; HN=$BASE/harness; PCL=$HN/classes; ATK=$HN/atk
R=${RUNS_DIR:-$BASE/runs}/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p "$R"
export RD=$R
. $K/kit-env.sh          # KR, HD, FQDN, KEYTAB, NN_PID, DN_PID, KDC_PID, PATH, HADOOP_CONF_DIR=$R/conf, HADOOP_OPTS (krb5.conf)
H=$FQDN
ulimit -n $NOFILE
log() { echo "$(date +%s.%N | cut -c1-14) $*" | tee -a $R/run.log; }
alive "$KDC_PID" || { log "KDC not running"; exit 3; }
if alive "$NN_PID" || alive "$DN_PID"; then log "kit NN/DN already running; refusing"; exit 3; fi
log "RUN=$RUN ARM=$ARM HEAP=$HEAP MODE=$MODE CAP=$CAP X=$X GAP=$GAP TRICKLE=$TRICKLE POST=$POST POSTGAP=$POSTGAP POSTX=$POSTX HOLD=$HOLD TCAP=$TCAP DUMP=$DUMP CONTINUE=$CONTINUE HISTO_A=$HISTO_A JSTACK_A=$JSTACK_A NNHEAP=$NNHEAP NOFILE=$(ulimit -n) KDCPORT=$(cat $KR/kdc/port)"

INSTR="-Dhadoop.security.logger=ERROR,RFAS -Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
FRESH=1 NN_HEAP=$NNHEAP DN_HEAP=$HEAP NN_OPTS="-Dhadoop.security.logger=INFO,RFAS" DN_OPTS="$INSTR" NOFILE=$NOFILE \
  DAEMON_WRAP="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) --" \
  $HN/start-hdfs-shipped.sh > $R/start-hdfs.log 2>&1
SH=$?
PROBE=; SAMP=; FDS=; NNL=; JST=; ATT=; AW=
stop_daemons() {
  for f in "$DN_PID" "$NN_PID"; do
    if alive "$f"; then p=$(cat "$f"); kill "$p"
      for i in $(seq 30); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
      kill -0 "$p" 2>/dev/null && kill -9 "$p"; fi
    rm -f "$f"
  done
}
cleanup_all() { for p in $ATT $AW $PROBE $SAMP $FDS $NNL $JST; do kill $p 2>/dev/null; done; stop_daemons; }
trap cleanup_all EXIT
[ $SH = 0 ] || { log "start-hdfs failed ($SH)"; exit 3; }
PID=$(cat $DN_PID); NNPID=$(cat $NN_PID)
echo $PID > $R/victim.pid
BPID=$(ls $R/data/current | grep '^BP-' | head -1)
NNJMX="https://$H:9871/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState"
log "victim (DataNode) pid $PID; namenode pid $NNPID; bpid $BPID (not given to the attacker); live DNs: $(curl -sk -m 2 "$NNJMX" | grep -o '"NumLiveDataNodes" : [0-9]*')"
sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxDirectMemorySize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  grep -E 'open files|processes' /proc/$PID/limits; echo "threads-max $(cat /proc/sys/kernel/threads-max)"; /usr/sbin/swapon --show; free -m; uname -r;
  java -version 2>&1 | head -1; df -B1 /mydata | tail -1; } > $R/env.txt 2>&1
for k in dfs.datanode.max.transfer.threads dfs.client.socket-timeout dfs.datanode.socket.reuse.keepalive dfs.datanode.socket.write.timeout \
  io.file.buffer.size dfs.block.access.token.enable dfs.encrypt.data.transfer dfs.data.transfer.protection hadoop.security.authentication \
  hadoop.security.authorization hadoop.rpc.protection dfs.http.policy dfs.data.transfer.max.packet.size dfs.datanode.address \
  dfs.datanode.handler.count dfs.datanode.kerberos.principal; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt

DJ="https://$H:9865/jmx?qry=Hadoop:service=DataNode,name="
g() { echo "$1" | grep -o "\"$2\" : [0-9-]*" | head -1 | grep -o '[0-9-]*$'; }
# sampler (1 s): epoch_ms VmRSS_kB Threads, then six '-' (stage-2 format). The stage-2 DataNode JMX fields are NOT polled:
# over HTTPS every poll lands on a netty event loop whose pooled heap arena then keeps a 16 MiB chunk; pilot 1 showed
# the DataNode's live heap rising to ~336 MB (21 arenas x 16 MiB at 2 GiB) from the sampler alone (DESIGN.md §3.6, §8).
( while [ -e /proc/$PID ]; do
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null); th=$(awk '/Threads/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} ${th:--} - - - - - -"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
( while [ -e /proc/$PID ]; do echo "$(date +%s%3N) $(ls /proc/$PID/fd 2>/dev/null | wc -l)"; sleep 5; done ) > $R/fds.log 2>&1 &
FDS=$!
( while true; do j=$(curl -sk -m 3 "$NNJMX"); echo "$(date +%s%3N) $(g "$j" NumLiveDataNodes) $(g "$j" NumDeadDataNodes) $([ -e /proc/$PID ] && echo up || echo gone)"; sleep 5; done ) > $R/nnlive.log 2>&1 &
NNL=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
# victim probe: Kerberos principal victim, keytab login (no HADOOP_USER_NAME, no ticket cache)
env -u KRB5CCNAME java $HADOOP_OPTS -Xmx512m -cp $PCL:$(hadoop classpath) DnProbe hdfs://$H:8020 "$(princ victim)" "$KEYTAB" > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30
waitev() { for i in $(seq ${3:-1200}); do grep -q "\"ev\":\"$2\"" $1 2>/dev/null && return 0; sleep 0.5; done; return 1; }
# attacker: no credential and no Hadoop client: env -i, java with only the HeaderStall classes, raw TCP to 9866
ls -la $ATK > $R/atk-classes.txt; sha256sum $ATK/* >> $R/atk-classes.txt
log "attacker start (env -i PATH=/usr/bin:/bin; classpath $ATK only)"
env -i PATH=/usr/bin:/bin $J8/bin/java -Xmx1g -Xss512k -cp $ATK HeaderStall --host $H --port 9866 --mode $MODE --cap $CAP --x $X \
  --gap $GAP --trickle $TRICKLE --post $POST --post-gap $POSTGAP --post-x $POSTX --hold $HOLD --tcap $TCAP --recover 60 \
  --continue-on-close $CONTINUE --log $R/att.jsonl > $R/att.out 2> $R/att.err &
ATT=$!
echo $ATT > $R/attacker.pid
sleep 1
tr '\0' ' ' < /proc/$ATT/cmdline > $R/att-cmdline.txt 2>/dev/null; tr '\0' '\n' < /proc/$ATT/environ > $R/att-environ.txt 2>/dev/null
log "attacker pid $ATT"
( waitev $R/att.jsonl phaseA_end 2400
  [ "$JSTACK_A" = 1 ] && { timeout 600 jstack $PID > $R/jstack-A-end.txt 2>&1; echo "$(date +%s.%N | cut -c1-14) jstack at phaseA_end rc=$?" >> $R/run.log; }
  [ "$HISTO_A" = 1 ] && { timeout 600 jcmd $PID GC.class_histogram > $R/histo-A-end.txt 2>&1; echo "$(date +%s.%N | cut -c1-14) histogram at phaseA_end rc=$?" >> $R/run.log; }
) &
AW=$!
wait $ATT
log "attacker end: $(cat $R/att.out)"
wait $AW 2>/dev/null
if [ -e /proc/$PID ]; then log "victim alive at end"; VICTIM=alive; else log "victim exited"; VICTIM=exited; fi
# Phase R end (stage 2): GC.run, GC.run_finalization, live histogram; live dump in dump-enabled arms
if [ -e /proc/$PID ]; then
  jcmd $PID GC.run > /dev/null 2>&1; jcmd $PID GC.run_finalization > /dev/null 2>&1; sleep 2
  jcmd $PID GC.class_histogram > $R/histo-R-end.txt 2>&1
  [ "$DUMP" = 1 ] && { jmap -dump:live,format=b,file=$R/r-end.hprof $PID > /dev/null 2>&1; log "live dump r-end taken"; }
fi
jcmd $PID GC.heap_info > $R/heapinfo-end.txt 2>&1
curl -sk -m 3 "${DJ}DataNodeActivity-*" > $R/jmx-dn-end.json 2>&1
for p in $PROBE $SAMP $FDS $NNL $JST; do kill $p 2>/dev/null; done
stop_daemons
sleep 2
L=$(ls $R/logs/hadoop-*-datanode-*.log); O=${L%.log}.out
A=$(ls $R/logs/SecurityAuth-*.audit 2>/dev/null)
{ echo "victim=$VICTIM"
  echo "--- first OOM in DN log (with 40 lines)"; grep -n -m1 -B2 -A40 'OutOfMemoryError' $L | cut -c1-300
  echo "--- marker counts"
  for m in 'OutOfMemoryError' 'Java heap space' 'GC overhead limit exceeded' 'DataXceiver error processing READ_BLOCK' \
    'DataXceiver error processing unknown' 'DataNode is out of memory' 'Unexpected exception in block pool' 'Ending block pool service' \
    'Exiting Datanode' 'SHUTDOWN_MSG' 'Likely the client has stopped reading' 'SocketTimeoutException' 'InvalidProtocolBufferException' \
    'InvalidMagicNumberException' 'Failed to read expected SASL data transfer protection handshake' 'Block token verification failed' \
    'doSaslHandshake' 'getSaslStreams' 'Login successful for user dn/'; do
    echo "$m: $(grep -c "$m" $L)"; done
  echo "--- OOM / marker lines (first 40)"; grep -n -E 'OutOfMemoryError|Unexpected exception in block pool|Ending block pool|Exiting Datanode|SHUTDOWN_MSG|DataNode is out of memory' $L | cut -c1-300 | head -40
  echo "--- Exception in thread (.out)"; grep -n 'Exception in thread\|OutOfMemory' $O | head -10
  echo "--- NN SecurityAuth audit (Auth successful/failed by principal)"; grep -oE 'Auth (successful|failed) for [^ ]+' $A | sort | uniq -c
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
du -sb $R/data > $R/data-size.txt 2>&1; rm -rf "${R:?}/data" "${R:?}/name" "${R:?}/tmp"
trap - EXIT
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[D]nProbe|[H]eaderStall' | grep -c .)"
