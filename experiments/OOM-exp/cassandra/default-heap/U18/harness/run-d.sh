#!/usr/bin/env bash
# A17 U18 (2026-12-10): one run at the shipped default budget, from a clean start. Derived from stage 2's run-o.sh
# (O-multi driver). Changes vs run-o.sh (DESIGN section 3):
#   - paths: W=/mydata/jingsong-oom/a17-U18, LAN address 10.10.1.1 (pc34);
#   - budget: MAX_HEAP_SIZE / HEAP_NEWSIZE / MAX_DIRECT_MEMORY_SIZE / JVM_OPTS / JVM_EXTRA_OPTS removed from the
#     environment, so conf/cassandra-env.sh resolves heap and direct (no -Xmx, no -XX:MaxDirectMemorySize from us);
#   - heap dump: the shipped -XX:+HeapDumpOnOutOfMemoryError is left on (stage 2 appended -XX:-... above 2 GiB);
#     the hold is extended while HotSpot is still writing a dump (the kill follows the dump);
#   - jvm.py (measure-lib) snapshot after start (before probe/peer) and after the hold for survivors;
#   - 'END' line in driver.txt; budget check from VM.flags; S-checks for k connections as run-o.sh.
# Usage: run-d.sh <run-id> <HEAP|C768|C64|W> <conns k> <jfr 0|1>
set -u
W=/mydata/jingsong-oom/a17-U18; H=$W/harness; LIB=$H/measure-lib
RID=$1; KIND=$2; CONNS=$3; JFR=$4
T=$W/cassandra
POSTW=3; [ "$KIND" = W ] && POSTW=0
R=$W/runs/$RID; mkdir -p $R; exec >> $R/driver.txt 2>&1
log(){ echo "$(date +%s%3N) $(TZ=America/New_York date +%T) $*"; }
res(){ echo "$*" >> $R/result.txt; }
log "run $RID kind=$KIND conns=$CONNS jfr=$JFR budget=cassandra-env.sh-resolved (no MAX_HEAP_SIZE)"
res "run=$RID kind=$KIND conns=$CONNS jfr=$JFR"
DPAT='^[^ ]*java .*org[.]apache[.]cassandra[.]service[.]CassandraDaemon'
if pgrep -f "$DPAT" >/dev/null; then log "INVALID: a CassandraDaemon runs"; res "class=invalid reason=daemon-running"; log END INVALID daemon-running; exit 1; fi
for p in 7000 7199 9042; do ss -ltn | grep -q ":$p " && { log "INVALID: port $p busy"; res "class=invalid reason=port$p"; log END INVALID port; exit 1; }; done
free=$(df -BG --output=avail /mydata | tail -1 | tr -dc 0-9); mav=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
log "preflight /mydata free ${free}G MemAvailable ${mav}G"
[ "$free" -ge 80 ] || { log "ABORT: /mydata free < 80G"; res "class=invalid reason=disk"; log END INVALID disk; exit 1; }
[ "$mav" -ge 60 ] || { log "ABORT: MemAvailable < 60G"; res "class=invalid reason=mem"; log END INVALID mem; exit 1; }
free -m > $R/free.txt
md5sum $T/conf/cassandra.yaml $T/conf/jvm11-server.options $T/conf/cassandra-env.sh $T/conf/jvm-server.options $T/build/apache-cassandra-5.0.9-SNAPSHOT.jar > $R/conf-md5.txt
rm -rf $T/data $T/logs
( ulimit -n 100000; cd $T; exec env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE -u JVM_OPTS -u JVM_EXTRA_OPTS \
    CASSANDRA_LOG_DIR=$R/logs CASSANDRA_HEAPDUMP_DIR=$R \
    setsid nohup systemd-run --user --scope -p MemorySwapMax=0 --unit=u18a17-$RID-$$ -- \
    bash -c "bin/cassandra -f > $R/stdout.log 2>&1; echo \"exit=\$? \$(date +%s%3N)\" > $R/exit.txt" < /dev/null > $R/scope.log 2>&1 ) &
PID=; t0=$(date +%s)
while [ $(( $(date +%s) - t0 )) -lt 300 ]; do
  sleep 1
  [ -z "$PID" ] && PID=$(pgrep -f "$DPAT" | head -1)
  grep -q "Starting listening for CQL clients" $R/stdout.log 2>/dev/null && break
  [ -s $R/exit.txt ] && break
done
if ! grep -q "Starting listening for CQL clients" $R/stdout.log 2>/dev/null; then
  log "INVALID: no CQL in 300 s"; res "class=invalid reason=start"; [ -n "$PID" ] && kill -9 $PID; log END INVALID start; exit 1; fi
log "daemon pid $PID up after $(( $(date +%s) - t0 )) s (cwd $(readlink /proc/$PID/cwd))"
echo $PID > $R/pid
jcmd $PID VM.flags > $R/vm-flags.txt 2>&1; jcmd $PID VM.command_line > $R/vm-cmdline.txt 2>&1
grep -o -E "MaxHeapSize=[0-9]+|MaxDirectMemorySize=[0-9]+|G1HeapRegionSize=[0-9]+|HeapDumpOnOutOfMemoryError|OnOutOfMemoryError=[^ ]*|AlwaysPreTouch|Xmx[0-9A-Za-z]+|ParallelGCThreads=[0-9]+" $R/vm-flags.txt $R/vm-cmdline.txt | sort -u > $R/resolved.txt
grep -o -E -- "-Xm[sx][0-9]+M|MaxDirectMemorySize=[0-9]+M" $R/stdout.log | sort -u >> $R/resolved.txt
log "resolved: $(grep -h -o -E 'MaxHeapSize=[0-9]+|MaxDirectMemorySize=[0-9]+' $R/vm-flags.txt | tr '\n' ' ')"
python3 -I $LIB/jvm.py snapshot $PID > $R/jvm-base.json 2> $R/jvm-base.err; log "jvm.py baseline snapshot rc=$?"
STOPP=$R/probe.stop; rm -f $STOPP
setsid nohup python3 -I $H/u18probe.py --stop-file $STOPP > $R/probe.csv 2> $R/probe.err < /dev/null &
PPID_=$!
if [ "$JFR" = 1 ]; then jcmd $PID JFR.start name=u18 settings=profile filename=$R/u18.jfr >> $R/jfr-cmd.txt 2>&1; fi
sleep 20
GO=$R/go; rm -f $GO
setsid nohup python3 -I $H/u18peer.py --host 10.10.1.1 --port 7000 --from 192.0.2.86:7000 --pre-w 3 --kind $KIND \
   --post-w $POSTW --post-delay-s 3 --hold-s 60 --conns $CONNS --go-timeout-s 300 --go-file $GO > $R/client.log 2>&1 < /dev/null &
CPID=$!
for i in $(seq 1 1200); do grep -q PRE_W_DONE $R/client.log && break; grep -q FINAL $R/client.log && break; sleep 0.1; done
sleep 1.5
SC="org.apache.cassandra.metrics:type=InboundConnection,scope=192.0.2.86_7000"
jmx(){ java -cp $H Jmx 7199 get $SC,name=ReceivedCount Value $SC,name=ProcessedCount Value $SC,name=ErrorCount Value \
        $SC,name=ReceivedBytes Value $SC,name=ProcessedBytes Value $SC,name=ErrorBytes Value \
        $SC,name=CorruptFramesRecovered Value $SC,name=CorruptFramesUnrecovered Value java.lang:type=Memory HeapMemoryUsage 2>&1; }
jmx > $R/jmx-pre.txt
v(){ grep "name=$2|" $1 | cut -d'|' -f3 | tr -dc 0-9; }
S1a=$(grep -c "HANDSHAKE_OK conn=.* use=12" $R/client.log)
S1b=$(grep -c "192.0.2.86:7000.*messaging connection established, version = 12, framing = CRC" $R/logs/system.log)
S2p=$(v $R/jmx-pre.txt ProcessedCount); S2r=$(v $R/jmx-pre.txt ReceivedCount); S2e=$(v $R/jmx-pre.txt ErrorCount)
S2c=$(( $(v $R/jmx-pre.txt CorruptFramesRecovered)0 / 10 + $(v $R/jmx-pre.txt CorruptFramesUnrecovered)0 / 10 ))
log "S1 client=$S1a log=$S1b; S2 received=$S2r processed=$S2p errors=$S2e corrupt=$S2c"
res "S1=$S1a/$S1b S2=recv$S2r,proc$S2p,err$S2e,corrupt$S2c"
if [ "$S1a" = "$CONNS" ] && [ "$S1b" -ge 1 ] && [ "$S2p" = $(( 3 * CONNS )) ] && [ "$S2r" = $(( 3 * CONNS )) ] && [ "$S2e" = 0 ] && [ "$S2c" = 0 ]; then OK=1; else OK=0; fi
if [ $OK = 1 ]; then echo go > $GO; else echo abort > $GO; log "INVALID: S1/S2 failed"; fi
for i in $(seq 1 200); do [ "$(grep -c "SENT conn=.* kind=$KIND" $R/client.log)" -ge "$CONNS" ] && break; grep -q FINAL $R/client.log && break; sleep 0.02; done
TSEND=$(grep -m1 "SENT conn=0 kind=$KIND" $R/client.log | sed 's/.* t=//'); [ "$KIND" = W ] && TSEND=$(grep "SENT conn=0 kind=W" $R/client.log | sed -n 4p | sed 's/.* t=//')
TLAST=$(grep "SENT conn=.* kind=$KIND" $R/client.log | grep -v "id=[123] " | tail -1 | sed 's/.* t=//')
log "t_send=$TSEND t_last_payload=$TLAST payload_frames=$(grep "SENT conn=.* kind=$KIND" $R/client.log | grep -vc "id=[123] ")"
TDEATH=
while :; do
  el=$(( $(date +%s%3N) - ${TSEND:-0} ))
  if ! kill -0 $PID 2>/dev/null; then TDEATH=$(date +%s%3N); break; fi
  if [ $el -ge 60000 ]; then
    # a heap dump in progress (banner + 'Dumping heap' without 'Heap dump file created') extends the hold, max +600 s
    if grep -q "Dumping heap" $R/stdout.log && ! grep -q "Heap dump file created" $R/stdout.log && [ $el -lt 660000 ]; then :; else break; fi
  fi
  sleep 0.05
done
if [ -n "$TDEATH" ]; then
  log "DEATH t_death=$TDEATH (t_death - t_send = $(( TDEATH - TSEND )) ms)"; res "t_send=$TSEND t_death=$TDEATH dt_ms=$(( TDEATH - TSEND ))"
else
  log "alive after 60 s hold"; res "t_send=$TSEND alive_60s"
  jmx > $R/jmx-post.txt
  [ "$JFR" = 1 ] && jcmd $PID JFR.dump name=u18 filename=$R/u18-dump.jfr >> $R/jfr-cmd.txt 2>&1
  res "post: recv$(v $R/jmx-post.txt ReceivedCount) proc$(v $R/jmx-post.txt ProcessedCount) err$(v $R/jmx-post.txt ErrorCount) errbytes$(v $R/jmx-post.txt ErrorBytes) corrupt$(( $(v $R/jmx-post.txt CorruptFramesRecovered) + $(v $R/jmx-post.txt CorruptFramesUnrecovered) )) heapused=$(grep HeapMemoryUsage $R/jmx-post.txt | cut -d'|' -f3)"
  python3 -I $LIB/jvm.py snapshot $PID > $R/jvm-post.json 2> $R/jvm-post.err; log "jvm.py post-hold snapshot rc=$?"
fi
sleep 30
touch $STOPP; sleep 1; kill $PPID_ 2>/dev/null
kill $CPID 2>/dev/null; wait $CPID 2>/dev/null
if kill -0 $PID 2>/dev/null; then
  kill -TERM $PID; for i in $(seq 1 30); do kill -0 $PID 2>/dev/null || break; sleep 1; done
  kill -0 $PID 2>/dev/null && { log "SIGKILL after 30 s"; kill -9 $PID; }
fi
for i in $(seq 1 30); do [ -s $R/exit.txt ] && break; sleep 1; done
log "exit: $(cat $R/exit.txt 2>/dev/null)"
OOMVM=$(grep -c -E "java\.lang\.OutOfMemoryError: Requested array size exceeds VM limit" $R/stdout.log)
OOMH=$(grep -c -E "java\.lang\.OutOfMemoryError: Java heap space" $R/stdout.log)
EX=$(sed 's/exit=\([0-9]*\).*/\1/' $R/exit.txt 2>/dev/null)
pb=$(awk -F, -v t=${TSEND:-0} 'NR>1{n++; if($3=="ok")ok++; if($1>=t){m++; if($3=="ok")mo++; else if(!ff)ff=$1}} END{printf "probe all %d/%d ok; after t_send %d/%d ok; first_fail_after_send=%s", ok,n,mo,m,(ff?ff-t:"none")}' $R/probe.csv)
res "$pb"
res "banner_vm=$OOMVM banner_heap=$OOMH exit=$EX kill9=$(grep -c 'Executing /bin/sh -c "kill -9' $R/stdout.log) dump=$(ls $R/*.hprof 2>/dev/null | wc -l) S_ok=$OK"
log "banner_vm=$OOMVM banner_heap=$OOMH exit=$EX; $pb"
log END
echo DONE >> $R/result.txt
