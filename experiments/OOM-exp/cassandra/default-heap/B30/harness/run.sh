#!/usr/bin/env bash
# U19 stage-2 run driver (2026-12-08; design §2.5 "Driver"). Copied from U18's run.sh (and its run-o.sh, merged via CONNS),
# changed only as the design lists: W=/mydata/s4/u19, U19 kinds, from/scope 192.0.2.19, property
# -Dcassandra.u19.cap_declared_count=true for iv, POSTW=0 for W/WF/GW, post-run JMX after the reconnect, unit names u19-...
# Plus: jmx-mid.txt (counters after the node closed the connection, before the reconnect; S3/O8) and, amendment A1,
# --post-wait-close-s 15 for header kinds.
# Usage: run.sh <run-id> <base|iv|ivp0> <heap MiB> <kind> <jfr 0|1> <dump 0|1> [r0]     env CONNS=k (O-multi; default 1)
# A17 B30 (2026-12-10, DESIGN.md §2-§3): W=/mydata/jingsong-oom/a17-B30, node pc91 (LAN 10.10.1.1); heap 'auto' = no
# MAX_HEAP_SIZE/HEAP_NEWSIZE (cassandra-env.sh resolves the budget; the launch env is recorded); FH30 is a header kind;
# a banner watch (t_banner) in the death poll, and the poll waits up to 600 s more for death once a banner is seen (dump
# in progress); jvm.py snapshot after start; MemAvailable >= 60G; unit names a17b30-. Nothing else changed.
set -u
W=/mydata/jingsong-oom/a17-B30; H=$W/harness; IP=10.10.1.1
RID=$1; BUILD=$2; HMIB=$3; KIND=$4; JFR=$5; DUMP=$6; MODE=${7:-}; CONNS=${CONNS:-1}
T=$W/cassandra; EXTRA=""
case $BUILD in iv) T=$W/cassandra-iv; EXTRA="-Dcassandra.u19.cap_declared_count=true";; ivp0) T=$W/cassandra-iv;; esac
[ "$DUMP" = 0 ] && EXTRA="$EXTRA -XX:-HeapDumpOnOutOfMemoryError"
POSTW=3; case $KIND in W|WF|GW) POSTW=0;; esac
PWC=0; case $KIND in FVM|FHEAP|FC|FMAX|FH30|FVME|CMVM|CMMAP|SRVM) PWC=15;; esac
R=$W/runs/$RID; mkdir -p $R; exec >> $R/driver.txt 2>&1
log(){ echo "$(date +%s%3N) $(TZ=America/New_York date +%T) $*"; }
res(){ echo "$*" >> $R/result.txt; }
log "run $RID build=$BUILD heap=${HMIB}M kind=$KIND jfr=$JFR dump=$DUMP mode=$MODE conns=$CONNS postw=$POSTW pwc=$PWC extra='$EXTRA'"
res "run=$RID build=$BUILD heap=$HMIB kind=$KIND jfr=$JFR dump=$DUMP conns=$CONNS"
DPAT='^[^ ]*java .*org[.]apache[.]cassandra[.]service[.]CassandraDaemon'
# preflight
if pgrep -u $(id -un) -f "$DPAT" >/dev/null || pgrep -f "$DPAT" >/dev/null; then log "INVALID: a CassandraDaemon runs"; res "class=invalid reason=daemon-running"; exit 1; fi
for p in 7000 7199 9042; do ss -ltn | grep -q ":$p " && { log "INVALID: port $p busy"; res "class=invalid reason=port$p"; exit 1; }; done
free=$(df -BG --output=avail /mydata | tail -1 | tr -dc 0-9); mav=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
log "preflight /mydata free ${free}G MemAvailable ${mav}G"
[ "$free" -ge 60 ] || { log "ABORT: /mydata free < 60G"; res "class=invalid reason=disk"; exit 1; }
[ "$mav" -ge 60 ] || { log "ABORT: MemAvailable < 60G"; res "class=invalid reason=mem"; exit 1; }
md5sum $T/conf/cassandra.yaml $T/conf/jvm11-server.options $T/conf/cassandra-env.sh $T/conf/jvm-server.options $T/build/apache-cassandra-5.0.9-SNAPSHOT.jar > $R/conf-md5.txt
rm -rf $T/data $T/logs
# start
if [ "$HMIB" = auto ]; then HENV="-u MAX_HEAP_SIZE -u HEAP_NEWSIZE"; else HENV="MAX_HEAP_SIZE=${HMIB}M"; fi
( ulimit -n 100000; cd $T; env $HENV CASSANDRA_LOG_DIR=$R/logs bash -c 'env | grep -E "HEAP|DIRECT|JVM_" ; echo END' > $R/launch-env.txt 2>&1
  exec env $HENV CASSANDRA_LOG_DIR=$R/logs CASSANDRA_HEAPDUMP_DIR=$R JVM_EXTRA_OPTS="$EXTRA" \
    setsid nohup systemd-run --user --scope -p MemorySwapMax=0 --unit=a17b30-$RID-$$ -- \
    bash -c "bin/cassandra -f > $R/stdout.log 2>&1; echo \"exit=\$? \$(date +%s%3N)\" > $R/exit.txt" < /dev/null > $R/scope.log 2>&1 ) &
PID=; t0=$(date +%s)
while [ $(( $(date +%s) - t0 )) -lt 300 ]; do
  sleep 1
  [ -z "$PID" ] && PID=$(pgrep -f "$DPAT" | head -1)
  grep -q "Starting listening for CQL clients" $R/stdout.log 2>/dev/null && break
  [ -s $R/exit.txt ] && break
done
if ! grep -q "Starting listening for CQL clients" $R/stdout.log 2>/dev/null; then
  log "INVALID: no CQL in 300 s"; res "class=invalid reason=start"; [ -n "$PID" ] && kill -9 $PID; exit 1; fi
log "daemon pid $PID up after $(( $(date +%s) - t0 )) s (cwd $(readlink /proc/$PID/cwd))"
echo $PID > $R/pid
timeout 120 python3 -I $H/jvm.py snapshot $PID > $R/snap-start.json 2> $R/snap-start.err
jcmd $PID VM.flags > $R/vm-flags.txt 2>&1; jcmd $PID VM.command_line > $R/vm-cmdline.txt 2>&1
grep -o -E "MaxHeapSize=[0-9]+|MaxDirectMemorySize=[0-9]+|G1HeapRegionSize=[0-9]+|UseCompressedOops|HeapDumpOnOutOfMemoryError|OnOutOfMemoryError=[^ ]*|AlwaysPreTouch|cap_declared_count=true" $R/vm-flags.txt $R/vm-cmdline.txt | sort -u > $R/resolved.txt
STOPP=$R/probe.stop; rm -f $STOPP
setsid nohup python3 -I $H/u18probe.py --stop-file $STOPP > $R/probe.csv 2> $R/probe.err < /dev/null &
PPID_=$!
if [ "$JFR" = 1 ]; then jcmd $PID JFR.start name=u19 settings=profile filename=$R/u19.jfr >> $R/jfr-cmd.txt 2>&1; fi
sleep 20
GO=$R/go; rm -f $GO
setsid nohup python3 -I $H/u19peer.py --host $IP --port 7000 --from 192.0.2.19:7000 --pre-w 3 --kind $KIND \
   --post-w $POSTW --post-delay-s 3 --post-wait-close-s $PWC --hold-s 60 --conns $CONNS --go-timeout-s 300 --go-file $GO \
   > $R/client.log 2>&1 < /dev/null &
CPID=$!
for i in $(seq 1 1200); do grep -q PRE_W_DONE $R/client.log && break; grep -q FINAL $R/client.log && break; sleep 0.1; done
sleep 1.5
SC="org.apache.cassandra.metrics:type=InboundConnection,scope=192.0.2.19_7000"
jmx(){ timeout 30 java -cp $H Jmx 7199 get $SC,name=ReceivedCount Value $SC,name=ProcessedCount Value $SC,name=ErrorCount Value \
        $SC,name=ReceivedBytes Value $SC,name=ProcessedBytes Value $SC,name=ErrorBytes Value \
        $SC,name=CorruptFramesRecovered Value $SC,name=CorruptFramesUnrecovered Value java.lang:type=Memory HeapMemoryUsage 2>&1; }
[ "$MODE" = r0 ] && java -cp $H Jmx 7199 query "org.apache.cassandra.metrics:type=InboundConnection,*" Value > $R/jmx-names.txt 2>&1
jmx > $R/jmx-pre.txt
v(){ grep "name=$2|" $1 | cut -d'|' -f3 | tr -dc 0-9; }
S1a=$(grep -c "HANDSHAKE_OK conn=.* use=12" $R/client.log)
S1b=$(grep -c "192.0.2.19:7000.*messaging connection established, version = 12, framing = CRC" $R/logs/system.log)
S2p=$(v $R/jmx-pre.txt ProcessedCount); S2r=$(v $R/jmx-pre.txt ReceivedCount); S2e=$(v $R/jmx-pre.txt ErrorCount)
S2c=$(( $(v $R/jmx-pre.txt CorruptFramesRecovered) + $(v $R/jmx-pre.txt CorruptFramesUnrecovered) ))
log "S1 client=$S1a log=$S1b; S2 received=$S2r processed=$S2p errors=$S2e corrupt=$S2c"
res "S1=$S1a/$S1b S2=recv$S2r,proc$S2p,err$S2e,corrupt$S2c"
if [ "$S1a" = $CONNS ] && [ "$S1b" -ge 1 ] && [ "$S2p" = $(( 3 * CONNS )) ] && [ "$S2r" = $(( 3 * CONNS )) ] && [ "$S2e" = 0 ] && [ "$S2c" = 0 ]; then OK=1; else OK=0; fi
if [ "$MODE" = r0 ]; then
  jcmd $PID GC.class_histogram > $R/r0-histo.txt 2>&1; jcmd $PID GC.heap_info > $R/r0-heapinfo.txt 2>&1
  log "R0 baseline: $(grep -m1 'garbage-first heap' $R/r0-heapinfo.txt)"
fi
if [ $OK = 1 ]; then echo go > $GO; else echo abort > $GO; log "INVALID: S1/S2 failed"; fi
for i in $(seq 1 100); do grep -q "SENT conn=0 kind=$KIND\|FINAL" $R/client.log && break; sleep 0.02; done
TSEND=$(grep -m1 "SENT conn=0 kind=$KIND " $R/client.log | sed 's/.* t=//')
log "t_send=$TSEND"
TDEATH=; MID=0; TBAN=; LIM=60000
while [ $(( $(date +%s%3N) - ${TSEND:-0} )) -lt $LIM ]; do
  if ! kill -0 $PID 2>/dev/null; then TDEATH=$(date +%s%3N); break; fi
  if [ -z "$TBAN" ] && grep -q "java\.lang\.OutOfMemoryError" $R/stdout.log; then TBAN=$(date +%s%3N); LIM=660000; log "BANNER seen t_banner=$TBAN (+$(( TBAN - TSEND )) ms)"; res "t_banner=$TBAN banner_dt_ms=$(( TBAN - TSEND ))"; fi
  if [ $MID = 0 ] && grep -q "PEER_CLOSED conn=0" $R/client.log; then MID=1; log "peer saw close; jmx-mid"; ( jmx > $R/jmx-mid.txt ) & fi
  sleep 0.05
done
if [ -n "$TDEATH" ]; then
  log "DEATH t_death=$TDEATH (t_death - t_send = $(( TDEATH - TSEND )) ms)"; res "t_send=$TSEND t_death=$TDEATH dt_ms=$(( TDEATH - TSEND ))"
else
  log "alive after 60 s hold"; res "t_send=$TSEND alive_60s"
  jmx > $R/jmx-post.txt
  [ "$JFR" = 1 ] && jcmd $PID JFR.dump name=u19 filename=$R/u19-dump.jfr >> $R/jfr-cmd.txt 2>&1
  [ -s $R/jmx-mid.txt ] && res "mid: recv$(v $R/jmx-mid.txt ReceivedCount) proc$(v $R/jmx-mid.txt ProcessedCount) err$(v $R/jmx-mid.txt ErrorCount)"
  res "post: recv$(v $R/jmx-post.txt ReceivedCount) proc$(v $R/jmx-post.txt ProcessedCount) err$(v $R/jmx-post.txt ErrorCount) recvbytes$(v $R/jmx-post.txt ReceivedBytes) errbytes$(v $R/jmx-post.txt ErrorBytes) corrupt$(( $(v $R/jmx-post.txt CorruptFramesRecovered) + $(v $R/jmx-post.txt CorruptFramesUnrecovered) )) heapused=$(grep HeapMemoryUsage $R/jmx-post.txt | cut -d'|' -f3)"
fi
res "client: closed=$(grep -c PEER_CLOSED $R/client.log) reconnect_ok=$(grep -c RECONNECT_OK $R/client.log) reconnect_fail=$(grep -c RECONNECT_FAIL $R/client.log) postw_done=$(grep -c POST_W_DONE $R/client.log)"
sleep 30
touch $STOPP; sleep 1; kill $PPID_ 2>/dev/null
wait $CPID 2>/dev/null
if kill -0 $PID 2>/dev/null; then
  kill -TERM $PID; for i in $(seq 1 30); do kill -0 $PID 2>/dev/null || break; sleep 1; done
  kill -0 $PID 2>/dev/null && { log "SIGKILL after 30 s"; kill -9 $PID; }
fi
for i in $(seq 1 30); do [ -s $R/exit.txt ] && break; sleep 1; done
log "exit: $(cat $R/exit.txt 2>/dev/null)"
# classify
OOMVM=$(grep -c -E "java\.lang\.OutOfMemoryError: Requested array size exceeds VM limit" $R/stdout.log)
OOMH=$(grep -c -E "java\.lang\.OutOfMemoryError: Java heap space" $R/stdout.log)
EX=$(sed 's/exit=\([0-9]*\).*/\1/' $R/exit.txt 2>/dev/null)
CL=other
if [ $OK = 0 ]; then CL=invalid
elif [ -n "$TDEATH" ] && [ "$OOMVM" -gt 0 ] && [ "$EX" = 137 ]; then CL=OOM-VM
elif [ -n "$TDEATH" ] && [ "$OOMH" -gt 0 ] && [ "$EX" = 137 ]; then CL=OOM-heap
elif [ -z "$TDEATH" ] && [ "$OOMVM$OOMH" = 00 ]; then CL=alive; fi
pb=$(awk -F, -v t=${TSEND:-0} 'NR>1{n++; if($3=="ok")ok++; if($1>=t){m++; if($3=="ok")mo++; else if(!ff)ff=$1; if($2>mx)mx=$2}} END{printf "probe all %d/%d ok; after t_send %d/%d ok; max_ms=%d; first_fail_after_send=%s", ok,n,mo,m,mx,(ff?ff-t:"none")}' $R/probe.csv)
res "$pb"
res "banner_vm=$OOMVM banner_heap=$OOMH exit=$EX kill9=$(grep -c 'Executing /bin/sh -c "kill -9' $R/stdout.log) dump=$(ls $R/*.hprof 2>/dev/null | wc -l)"
res "class=$CL"
log "class=$CL; $pb"
echo DONE >> $R/result.txt
