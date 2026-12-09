#!/bin/bash
# C5 Kerberos arm (A7, 2026-12-09): one run on pc26 against the Kerberos kit (../../README.md).
# Adapted from stage 2's run.sh (cases/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver/harness/)
# and the B32 Kerberos arm's run.sh (../../B32/harness/run.sh). Changes (DESIGN.md §3): NN/DN come up via the kit's
# start-hdfs.sh (Kerberos conf, RD=<run dir>, FRESH=1, both daemons in the swap-0 systemd scope via DAEMON_WRAP; shipped
# security-logger defaults restored in NN_OPTS/DN_OPTS, plus the NN's hdfs-audit log switched on); the victim probe logs in
# from the keytab as victim@EXAMPLE.COM; no DataNode JMX polling during the run (one read at the end; HTTPS JMX pins netty
# heap chunks); JMX of the NN over HTTPS (curl -sk).
#   MODE=kany   attacker KStall as alice: env -i PATH=/usr/bin:/bin KRB5CCNAME=<alice's ticket cache>, -Djava.security.krb5.conf,
#               classpath = a dir with only KStall classes + a client conf dir with only the five public client settings
#               (atk-conf/) + the distribution's jars; its NameNode sockets (local ports) are sampled every 2 s (att-nnports.log)
#   MODE=nocred attacker NoCred: env -i PATH=/usr/bin:/bin, no krb5 setting, classpath = a dir with only NoCred classes + the
#               distribution's jars; block-pool id from one anonymous `curl -sk` of the NN's /jmx; at attempts_end a class
#               histogram and a live heap dump (nocred-live.hprof) are taken
# Daemons and helpers stopped by recorded PID (no pkill -f). The KDC stays up across runs (batch.sh starts it, stop-all.sh ends it).
# Env: RUN ARM HEAP MODE [N LEN GAP HOLD POST TRICKLE DUMP NNHEAP NA NB NCHOLD RUNS_DIR]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; MODE=${MODE:?}
N=${N:-192}; LEN=${LEN:-16777216}; GAP=${GAP:-0.25}; HOLD=${HOLD:-300}; POST=${POST:-5}; TRICKLE=${TRICKLE:-20}
DUMP=${DUMP:-0}; NNHEAP=${NNHEAP:-4g}; NA=${NA:-8}; NB=${NB:-8}; NCHOLD=${NCHOLD:-60}
NOFILE=16384
K=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/kerberos
BASE=/mydata/jingsong-oom/kerberos/C5; HN=$BASE/harness; PCL=$HN/classes
R=${RUNS_DIR:-$BASE/runs}/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p "$R"
export RD=$R
. $K/kit-env.sh          # KR, HD, FQDN, KEYTAB, KRB5, NN_PID, DN_PID, KDC_PID, PATH, HADOOP_CONF_DIR=$R/conf, HADOOP_OPTS (krb5.conf)
H=$FQDN
ulimit -n $NOFILE
log() { echo "$(date +%s.%N | cut -c1-14) $*" | tee -a $R/run.log; }
alive "$KDC_PID" || { log "KDC not running"; exit 3; }
if alive "$NN_PID" || alive "$DN_PID"; then log "kit NN/DN already running; refusing"; exit 3; fi
# free-space rule (stage 2 §2.3): >= 1.2 x cap x 64 MiB
NEED=$(( (N + 70) * 64 * 1048576 * 12 / 10 )); FREE=$(df -B1 --output=avail /mydata | tail -1)
[ "$FREE" -lt "$NEED" ] && { log "not enough free space: $FREE < $NEED"; exit 4; }
# header in stage 2's format (stage 2's summarize.py parses it), then the Kerberos-arm fields
log "RUN=$RUN ARM=$ARM HEAP=$HEAP N=$N LEN=$LEN GAP=$GAP HOLD=$HOLD POST=$POST TRICKLE=$TRICKLE MAXXC= DUMP=$DUMP HISTO_AT=0 MODE=$MODE NNHEAP=$NNHEAP NA=$NA NB=$NB NCHOLD=$NCHOLD NOFILE=$(ulimit -n) FREE=$FREE KDCPORT=$(cat $KR/kdc/port)"

INSTR="-Dhadoop.security.logger=ERROR,RFAS -Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
FRESH=1 NN_HEAP=$NNHEAP DN_HEAP=$HEAP NN_OPTS="-Dhadoop.security.logger=INFO,RFAS -Dhdfs.audit.logger=INFO,RFAAUDIT" DN_OPTS="$INSTR" NOFILE=$NOFILE \
  DAEMON_WRAP="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) --" \
  $K/start-hdfs.sh > $R/start-hdfs.log 2>&1
SH=$?
PROBE=; SAMP=; FDS=; NNL=; DFL=; JST=; ATT=; AW=; NNP=
stop_daemons() {
  for f in "$DN_PID" "$NN_PID"; do
    if alive "$f"; then p=$(cat "$f"); kill "$p"
      for i in $(seq 30); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
      kill -0 "$p" 2>/dev/null && kill -9 "$p"; fi
    rm -f "$f"
  done
}
cleanup_all() { for p in $ATT $AW $NNP $PROBE $SAMP $FDS $NNL $DFL $JST; do kill $p 2>/dev/null; done; stop_daemons; }
trap cleanup_all EXIT
[ $SH = 0 ] || { log "start-hdfs failed ($SH)"; exit 3; }
PID=$(cat $DN_PID); NNPID=$(cat $NN_PID)
echo $PID > $R/victim.pid
NNJMX="https://$H:9871/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState"
log "victim (DataNode) pid $PID; namenode pid $NNPID; live DNs: $(curl -sk -m 2 "$NNJMX" | grep -o '"NumLiveDataNodes" : [0-9]*')"
sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxDirectMemorySize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  grep -E 'open files|processes' /proc/$PID/limits; echo "threads-max $(cat /proc/sys/kernel/threads-max)"; /usr/sbin/swapon --show; free -m; uname -r;
  java -version 2>&1 | head -1; df -B1 /mydata | tail -1; } > $R/env.txt 2>&1
for k in dfs.data.transfer.max.packet.size dfs.datanode.max.transfer.threads dfs.client.socket-timeout dfs.block.access.token.enable \
  dfs.encrypt.data.transfer dfs.data.transfer.protection dfs.blocksize dfs.datanode.du.reserved dfs.datanode.data.write.bandwidthPerSec \
  dfs.datanode.socket.write.timeout dfs.namenode.fs-limits.min-block-size hadoop.security.authentication dfs.client-write-packet-size \
  dfs.datanode.handler.count dfs.namenode.redundancy.considerLoad hadoop.security.authorization hadoop.rpc.protection dfs.http.policy \
  dfs.datanode.address dfs.datanode.kerberos.principal dfs.namenode.kerberos.principal dfs.permissions.enabled dfs.permissions.superusergroup; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt

g() { echo "$1" | grep -o "\"$2\" : [0-9-]*" | head -1 | grep -o '[0-9-]*$'; }
# sampler (1 s): epoch_ms VmRSS_kB Threads, then stage 2's seven DataNode-JMX columns as '-' (not polled: DESIGN §3.6)
( while [ -e /proc/$PID ]; do
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null); th=$(awk '/Threads/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} ${th:--} - - - - - - -"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
( while [ -e /proc/$PID ]; do echo "$(date +%s%3N) $(ls /proc/$PID/fd 2>/dev/null | wc -l)"; sleep 5; done ) > $R/fds.log 2>&1 &
FDS=$!
( while true; do j=$(curl -sk -m 3 "$NNJMX"); echo "$(date +%s%3N) $(g "$j" NumLiveDataNodes) $(g "$j" NumDeadDataNodes) $([ -e /proc/$PID ] && echo up || echo gone)"; sleep 5; done ) > $R/nnlive.log 2>&1 &
NNL=$!
( while true; do echo "$(date +%s%3N) $(df -B1 --output=used,avail /mydata | tail -1)"; sleep 30; done ) > $R/df.log 2>&1 &
DFL=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
# victim probe: Kerberos principal victim, keytab login (no HADOOP_USER_NAME, no ticket cache)
env -u KRB5CCNAME java $HADOOP_OPTS -Xmx512m -cp $PCL:$(hadoop classpath) DnProbe hdfs://$H:8020 "$(princ victim)" "$KEYTAB" > $R/probe.log 2> $R/probe.err &
PROBE=$!
HCP=$(hadoop classpath); [ "${HCP%%:*}" = "$R/conf" ] || { log "unexpected hadoop classpath head ${HCP%%:*}"; exit 3; }
HCP=${HCP#*:}      # the distribution's jars only, without the cluster's conf dir
waitev() { for i in $(seq ${3:-1200}); do grep -q "\"ev\":\"$2\"" $1 2>/dev/null && return 0; sleep 0.5; done; return 1; }
if [ "$MODE" = kany ]; then
  ATK=$HN/atk-kany
  # alice's TGT (what `kinit alice` gives an ordinary user); the attacker JVM gets only this cache, never the keytab
  CC=$($K/kinit-as.sh alice) || { log "kinit alice failed"; exit 3; }
  cp $CC.log $R/kinit-alice.log
  mkdir -p $R/atk-conf
  pp() { echo "<property><name>$1</name><value>$2</value></property>"; }
  { echo '<?xml version="1.0"?><configuration>'; pp fs.defaultFS "hdfs://$H:8020"; pp hadoop.security.authentication kerberos
    pp hadoop.rpc.protection authentication; echo '</configuration>'; } > $R/atk-conf/core-site.xml
  { echo '<?xml version="1.0"?><configuration>'; pp dfs.namenode.kerberos.principal "nn/_HOST@EXAMPLE.COM"
    pp dfs.data.transfer.protection authentication; echo '</configuration>'; } > $R/atk-conf/hdfs-site.xml
fi
[ "$MODE" = nocred ] && ATK=$HN/atk-nocred
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30
ls -la $ATK > $R/atk-classes.txt; sha256sum $ATK/* >> $R/atk-classes.txt
if [ "$MODE" = kany ]; then
  log "attacker start (KStall as alice: env -i PATH KRB5CCNAME=$CC; classpath $ATK + $R/atk-conf + distribution jars)"
  env -i PATH=/usr/bin:/bin KRB5CCNAME=$CC $J8/bin/java -Djava.security.krb5.conf=$KRB5 -Xmx512m -Xss256k -cp $ATK:$R/atk-conf:$HCP \
    KStall --nn hdfs://$H:8020 --n $N --len $LEN --gap $GAP --hold $HOLD --post $POST --trickle $TRICKLE --recover 60 \
    --log $R/stall.jsonl > $R/stall.out 2> $R/stall.err &
  ATT=$!
  # the attacker's own sockets to the NameNode (local ports), every 2 s: links NN audit lines to this process
  ( while kill -0 $ATT 2>/dev/null; do
      ss -tnpH state established '( dport = :8020 )' 2>/dev/null | grep "pid=$ATT," | awk -v t=$(date +%s%3N) '{n=split($3,a,":"); print t, a[n]}'
      sleep 2; done ) > $R/att-nnports.log 2>&1 &
  NNP=$!
  EVEND=phaseA_end
else
  BPID=$(env -i PATH=/usr/bin:/bin curl -sk -m 5 "https://$H:9871/jmx?qry=Hadoop:service=NameNode,name=NameNodeInfo" | grep -o '"BlockPoolId" : "[^"]*"' | grep -o 'BP-[^"]*')
  echo "anonymous: env -i PATH=/usr/bin:/bin curl -sk https://$H:9871/jmx?qry=Hadoop:service=NameNode,name=NameNodeInfo -> BlockPoolId $BPID" > $R/nocred-bpid.txt
  log "attacker start (NoCred: env -i PATH; classpath $ATK + distribution jars; bpid $BPID read anonymously)"
  env -i PATH=/usr/bin:/bin $J8/bin/java -Xmx512m -Xss256k -cp $ATK:$HCP NoCred --host $H --port 9866 --nn hdfs://$H:8020 \
    --bpid "$BPID" --na $NA --nb $NB --len $LEN --gap $GAP --trickle $TRICKLE --hold $NCHOLD --log $R/nocred.jsonl > $R/nocred.out 2> $R/nocred.err &
  ATT=$!
  EVEND=attempts_end
fi
echo $ATT > $R/attacker.pid
sleep 1
tr '\0' ' ' < /proc/$ATT/cmdline > $R/att-cmdline.txt 2>/dev/null; tr '\0' '\n' < /proc/$ATT/environ > $R/att-environ.txt 2>/dev/null
log "attacker pid $ATT"
EVF=$R/stall.jsonl; [ "$MODE" = nocred ] && EVF=$R/nocred.jsonl
( waitev $EVF $EVEND 2400
  echo "$(date +%s.%N | cut -c1-14) attacker logged $EVEND" >> $R/run.log
  if [ "$MODE" = nocred ]; then
    timeout 120 jcmd $PID GC.class_histogram > $R/histo-attempts-end.txt 2>&1
    timeout 300 jmap -dump:live,format=b,file=$R/nocred-live.hprof $PID > /dev/null 2>&1
    echo "$(date +%s.%N | cut -c1-14) histogram + live dump at attempts_end rc=$?" >> $R/run.log
  fi ) &
AW=$!
wait $ATT
log "attacker end: $(cat $R/stall.out $R/nocred.out 2>/dev/null | tr '\n' ' ')"
wait $AW 2>/dev/null
kill $NNP 2>/dev/null
if [ -e /proc/$PID ]; then log "victim alive at end"; VICTIM=alive; else log "victim exited"; VICTIM=exited; fi
# end of phase R (stage 2 A2): GC.run, GC.run_finalization, live histogram; live dump in dump-enabled arms
if [ -e /proc/$PID ]; then
  jcmd $PID GC.run > /dev/null 2>&1; jcmd $PID GC.run_finalization > /dev/null 2>&1; sleep 2
  jcmd $PID GC.class_histogram > $R/histo-R-end.txt 2>&1
  [ "$DUMP" = 1 ] && { jmap -dump:live,format=b,file=$R/r-end.hprof $PID > /dev/null 2>&1; log "live dump r-end taken"; }
fi
jcmd $PID GC.heap_info > $R/heapinfo-end.txt 2>&1
DJ="https://$H:9865/jmx?qry=Hadoop:service=DataNode,name="
{ curl -sk -m 3 "${DJ}DataNodeActivity-*"; curl -sk -m 3 "${DJ}DataNodeInfo"; } > $R/jmx-dn-end.json 2>&1
for p in $PROBE $SAMP $FDS $NNL $DFL $JST; do kill $p 2>/dev/null; done
stop_daemons
sleep 2
L=$(ls $R/logs/hadoop-*-datanode-*.log); O=${L%.log}.out
A=$(ls $R/logs/SecurityAuth-*.audit 2>/dev/null); HA=$R/logs/hdfs-audit.log
{ echo "victim=$VICTIM"
  echo "--- first OOM in DN log (with 30 lines)"; grep -n -m1 -B2 -A30 'OutOfMemoryError' $L | cut -c1-300
  echo "--- marker counts"
  for m in 'OutOfMemoryError' 'DataXceiver error processing WRITE_BLOCK' 'DataNode is out of memory' 'Unexpected exception in block pool' \
    'Ending block pool service' 'Exiting Datanode' 'SHUTDOWN_MSG' 'Incorrect value for packet payload size' 'SocketTimeoutException' \
    'exceeds the limit of concurrent xceivers' 'GC overhead limit exceeded' 'Java heap space' \
    'Failed to read expected SASL data transfer protection handshake' 'Block token verification failed' 'DataXceiver error processing unknown' \
    'Login successful for user dn/'; do echo "$m: $(grep -c "$m" $L)"; done
  echo "--- marker lines (first 25)"; grep -n -E 'OutOfMemoryError|Unexpected exception in block pool|Ending block pool|Exiting Datanode|SHUTDOWN_MSG|DataNode is out of memory|Incorrect value for packet|exceeds the limit of concurrent' $L | cut -c1-300 | head -25
  echo "--- OOM thread lines (Exception in thread) in .out"; grep -n 'Exception in thread' $O | head -10
  echo "--- NN SecurityAuth audit (Auth successful/failed by principal)"; grep -oE 'Auth (successful|failed) for [^ ]+' $A | sort | uniq -c
  echo "--- NN hdfs-audit (ugi cmd counts)"; awk -F'\t' '{print $2, $4}' $HA 2>/dev/null | sort | uniq -c
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
du -sb $R/data > $R/data-size.txt 2>&1; rm -rf "${R:?}/data" "${R:?}/name" "${R:?}/tmp"
trap - EXIT
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[D]nProbe|[K]Stall|[N]oCred' | grep -c .)"
