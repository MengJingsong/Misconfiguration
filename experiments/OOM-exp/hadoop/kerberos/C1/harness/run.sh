#!/bin/bash
# C1 Kerberos arm (A7, 2026-12-08): one run on pc26 against the Kerberos kit (../../README.md).
# Adapted from the stage-2 run.sh (cases/ipc.maximum.data.length--stalled-frame-per-connection/harness/run.sh).
# Changes from stage 2 (DESIGN.md §3): the NN/DN come up via the kit's start-hdfs.sh (Kerberos conf, RD=<run dir>,
# FRESH=1, NN in the same systemd scope with MemorySwapMax=0 via DAEMON_WRAP); admin steps with the nn ticket;
# victim probe logs in from the keytab as victim@EXAMPLE.COM; JMX over HTTPS 9871; attacker auth byte = $AUTH;
# daemons stopped by the kit's PID files (no pkill -f); the KDC is left running (batch.sh starts it, stop-all.sh ends it).
# Env: RUN ARM N HOLD AUTH [HEAP LEN GAP DUMP HISTO_AT NOFILE RUNS_DIR (default $BASE/runs; the pre-freeze pilot uses $BASE/pilot)]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:-2g}; N=${N:-1}; HOLD=${HOLD:-300}; AUTH=${AUTH:?}
LEN=${LEN:-134217728}; GAP=${GAP:-0.25}; DUMP=${DUMP:-0}; HISTO_AT=${HISTO_AT:-0}; NOFILE=${NOFILE:-1024}
K=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/kerberos
BASE=/mydata/jingsong-oom/kerberos/C1; HN=$BASE/harness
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
log "RUN=$RUN ARM=$ARM HEAP=$HEAP N=$N LEN=$LEN GAP=$GAP HOLD=$HOLD DAEMON=nn MAXCONN= DUMP=$DUMP HISTO_AT=$HISTO_AT MODE=normal NOFILE=$(ulimit -n) AUTH=$AUTH KDCPORT=$(cat $KR/kdc/port)"

# -Dhadoop.security.logger=INFO,RFAS is the shipped HDFS_NAMENODE_OPTS default (libexec/hdfs-config.sh:64), which any
# non-empty NN_OPTS replaces; kept explicitly so the SecurityAuth audit (Auth successful/failed per ip:port) is written.
INSTR="-Dhadoop.security.logger=INFO,RFAS -Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
# NN heap $HEAP, DN 1g (as stage 2); both daemons in a transient scope with swap 0 and no memory limit
FRESH=1 NN_HEAP=$HEAP DN_HEAP=1g NN_OPTS="$INSTR" NOFILE=$NOFILE \
  DAEMON_WRAP="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) --" \
  $K/start-hdfs.sh > $R/start-hdfs.log 2>&1
SH=$?
stop_daemons() {
  for f in "$DN_PID" "$NN_PID"; do
    if alive "$f"; then p=$(cat "$f"); kill "$p"
      for i in $(seq 30); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
      kill -0 "$p" 2>/dev/null && kill -9 "$p"; fi
    rm -f "$f"
  done
}
[ $SH = 0 ] || { log "start-hdfs failed ($SH)"; stop_daemons; exit 3; }
PID=$(cat $NN_PID)
export KRB5CCNAME=$(cc nn)    # admin ticket written by start-hdfs.sh
hdfs dfs -mkdir /probe && hdfs dfs -chmod 777 /probe
unset KRB5CCNAME
echo $PID > $R/victim.pid
sudo -n dmesg | wc -l > $R/dmesg.start
log "victim pid $PID (DN pid $(cat $DN_PID))"
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxDirectMemorySize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  grep -E 'open files' /proc/$PID/limits; /usr/sbin/swapon --show; free -m; uname -r; } > $R/env.txt 2>&1
for k in ipc.maximum.data.length ipc.server.max.connections ipc.client.idlethreshold ipc.client.kill.max \
  ipc.client.connection.maxidletime ipc.client.connection.idle-scan-interval.ms ipc.server.read.threadpool.size \
  ipc.server.read.connection-queue.size ipc.server.listen.queue.size ipc.server.handler.queue.size \
  dfs.namenode.handler.count hadoop.security.authentication hadoop.security.authorization hadoop.rpc.protection \
  dfs.namenode.kerberos.principal; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt
cp $R/conf-diff.txt $R/conf-diff-vs-shipped.txt 2>/dev/null

JMX="https://$H:9871/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020"
# sampler: epoch_ms VmRSS_kB VmSwap_kB NumOpenConnections ReceivedBytes NumDroppedConnections
( while [ -e /proc/$PID ]; do
    j=$(curl -sk -m 1 "$JMX")
    oc=$(echo "$j" | grep -o '"NumOpenConnections" : [0-9]*' | grep -o '[0-9]*$')
    rb=$(echo "$j" | grep -o '"ReceivedBytes" : [0-9]*' | grep -o '[0-9]*$')
    dc=$(echo "$j" | grep -o '"NumDroppedConnections" : [0-9]*' | grep -o '[0-9]*$')
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null); sw=$(awk '/VmSwap/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} ${sw:--} ${oc:--} ${rb:--} ${dc:--}"; sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
# victim probe: Kerberos principal victim, keytab login (no HADOOP_USER_NAME)
java $HADOOP_OPTS -cp $HN:$(hadoop classpath) NnProbe hdfs://$H:8020 "$(princ victim)" "$KEYTAB" > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30
curl -sk -m 3 "$JMX" > $R/jmx-pre-attack.json
HISTO="jcmd $PID GC.class_histogram > $R/histo-at-$HISTO_AT.txt 2>&1"
# attacker: no Kerberos credential and no Hadoop client: raw sockets, ticket-cache/krb5 variables removed
log "attacker start (auth byte $AUTH; env: KRB5CCNAME/KRB5_CONFIG/HADOOP_OPTS unset)"
env -u KRB5CCNAME -u KRB5_CONFIG -u HADOOP_OPTS python3 -I $HN/stall.py --host $H --port 8020 --n $N --len $LEN \
  --gap $GAP --hold $HOLD --pid $PID --auth $AUTH --histo-at $HISTO_AT --histo-cmd "$HISTO" --log $R/stall.jsonl > $R/stall.out 2>&1 &
ATT=$!
echo "$ATT" > $R/attacker.pid
wait $ATT
log "attacker end: $(cat $R/stall.out)"
for i in $(seq 30); do [ -e /proc/$PID ] || break; sleep 1; done
if [ -e /proc/$PID ]; then log "victim alive at end"; VICTIM=alive; curl -sk -m 3 "$JMX" > $R/jmx-end.json; else log "victim exited"; VICTIM=exited; fi
sleep 2
kill $PROBE $SAMP $JST 2>/dev/null
stop_daemons
sleep 2
# endpoint evidence
L=$(ls $R/logs/hadoop-*-namenode-*.log)
O=${L%.log}.out
A=$(ls $R/logs/SecurityAuth-*.audit 2>/dev/null)
{ echo "victim=$VICTIM"
  echo "--- first OOM in log (with 25 lines)"; grep -n -m1 -A25 'OutOfMemoryError' $L
  echo "--- markers"; grep -n -E 'Bug in read selector|Exiting with status|SHUTDOWN_MSG|longer than maximum configured RPC length|OutOfMemoryError' $L | head -20
  echo "--- .out"; grep -v '^ulimit\|^core file\|^data seg\|^scheduling\|^file size\|^pending\|^max \|^open files\|^pipe\|^POSIX\|^real-time\|^stack\|^cpu time\|^virtual\|^file locks' $O | head -30
  echo "--- auth: SIMPLE refusals in NN log"; grep -c 'SIMPLE authentication is not enabled' $L
  echo "--- auth: SecurityAuth audit (Auth successful/failed by principal)"; grep -oE 'Auth (successful|failed) for [^ ]+' $A | sort | uniq -c
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
log "done; leftover: $(ps -eo pid,args | grep -E '[N]ameNode|[D]ataNode|[N]nProbe|[s]tall.py' | grep -c .)"
