#!/usr/bin/env bash
# R13 A11 default-heap run driver (from stage 2's run.sh, case harness). Usage:
#   run.sh <run-id> <heap: default|2G|...> <P|Cp> <N> <hold-s> <last-delay> <dump|nodump>
# Changes vs stage 2 (DESIGN.md section 3): work dir /mydata/jingsong-oom/a11-R13; no conf-i (no intervention arm);
# heap "default" = MAX_HEAP_SIZE, HEAP_NEWSIZE, MAX_DIRECT_MEMORY_SIZE unset (cassandra-env.sh resolves them) plus a budget
# check on VM.flags (abort "budget" unless 31,744 / 15,872 MiB); nodump = JVM_EXTRA_OPTS=-XX:-HeapDumpOnOutOfMemoryError;
# added instruments: gcpause.sh (GC pause lines kept across gc.log rotation, file gc.log.pauses), nearfail.sh (one live
# class histogram when a Full GC first leaves >= 90 % of the heap), jvm.py snapshot at baseline and proc/direct at the hold
# end, a live class histogram at the hold end if alive (histo-end.txt), daemon-exit epoch, memory guard, DONE marker.
set -u
W=/mydata/jingsong-oom/a11-R13; H=$W/harness; T=$W/cassandra
LIB=$H/measure-lib
RID=$1; HEAP=$2; ARM=$3; N=$4; HOLD=$5; LD=$6; DM=$7
R=$W/runs/$RID; STOP=$R/STOP
mkdir -p $R; exec >> $R/driver.txt 2>&1
log(){ echo "$(date +%FT%T%z) $*"; }
done_(){ echo "$1" > $R/DONE; log "DONE $1"; }
dpid(){ ps -eo pid=,comm=,args= | awk '$2=="java" && /CassandraDaemon/ {print $1}' | head -1; }
log "run $RID heap=$HEAP arm=$ARM N=$N hold=$HOLD last_delay=$LD dump=$DM"
grep -q "^jingsong-a11 R13" /mydata/s4/NODE-LOCK/owner || { log "ABORT: lock not ours"; done_ othernode; exit 1; }
[ -n "$(dpid)" ] && { log "ABORT: a CassandraDaemon runs"; done_ busy; exit 1; }
for p in 7000 7199 9042; do ss -ltn | grep -q ":$p " && { log "ABORT: port $p busy"; done_ busy; exit 1; }; done
if [ "$HEAP" = default ]; then need=10; else need=$(( ${HEAP%G} + 8 )); fi
[ "$DM" = nodump ] && need=10
free=$(df -BG --output=avail /mydata | tail -1 | tr -dc 0-9)
[ "$free" -ge "$need" ] || { log "ABORT: /mydata free ${free}G < ${need}G"; done_ resources; exit 1; }
log "free ${free}G; MemAvailable $(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)G"
md5sum $T/conf/cassandra.yaml $T/conf/jvm11-server.options $T/conf/cassandra-env.sh $T/conf/jvm-server.options > $R/conf-md5.txt
rm -rf $T/data $T/logs
HO="MAX_HEAP_SIZE=$HEAP"; [ "$HEAP" = default ] && HO=""
XO=""; [ "$DM" = nodump ] && XO="JVM_EXTRA_OPTS=-XX:-HeapDumpOnOutOfMemoryError"
( ulimit -n 100000; cd $T; exec env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE -u JVM_EXTRA_OPTS -u JVM_OPTS \
    $HO $XO CASSANDRA_HEAPDUMP_DIR=$R setsid nohup systemd-run --user --scope -p MemorySwapMax=0 \
    --unit=a11r13-$RID -- bin/cassandra -f > $R/stdout.txt 2>&1 < /dev/null ) &
PID=
for i in $(seq 1 150); do
  sleep 2
  [ -z "$PID" ] && PID=$(dpid)
  grep -q "Starting listening for CQL clients" $R/stdout.txt 2>/dev/null && break
  if [ -n "$PID" ] && ! kill -0 $PID 2>/dev/null; then log "INVALID: daemon died during start"; done_ nostart; exit 1; fi
done
[ -z "$PID" ] && PID=$(dpid)
grep -q "Starting listening for CQL clients" $R/stdout.txt || { log "INVALID: no CQL in 300 s"; [ -n "$PID" ] && kill -9 $PID; done_ nostart; exit 1; }
log "daemon pid $PID up"
echo $PID > $R/pid
jcmd $PID VM.flags > $R/vm-flags.txt 2>&1
jcmd $PID VM.command_line > $R/vm-cmdline.txt 2>&1
grep -i "open files" /proc/$PID/limits >> $R/vm-flags.txt
MH=$(tr ' ' '\n' < $R/vm-flags.txt | sed -n 's/^-XX:MaxHeapSize=//p'); MD=$(tr ' ' '\n' < $R/vm-flags.txt | sed -n 's/^-XX:MaxDirectMemorySize=//p')
log "VM.flags MaxHeapSize=$MH MaxDirectMemorySize=$MD"
if [ "$HEAP" = default ] && { [ "$MH" != 33285996544 ] || [ "$MD" != 16642998272 ]; }; then
  log "ABORT: budget differs from 31,744 / 15,872 MiB"; kill -9 $PID; done_ budget; exit 1
fi
grep -o -E "native_transport_max_request_data_in_flight[a-z_]*=[^;]*;|native_transport_max_message_size=[^;]*;|batch_size_fail_threshold=[^;]*;|memtable_heap_space=[^;]*;|max_mutation_size=[^;]*;|native_transport_receive_queue_capacity=[^;]*;|memtable_allocation_type=[^;]*;|native_transport_max_threads=[^;]*;" $T/logs/system.log | sort -u > $R/resolved.txt
java -cp $H Jmx 7199 get org.apache.cassandra.db:type=StorageService NativeTransportMaxConcurrentRequestsInBytes \
  org.apache.cassandra.db:type=StorageService NativeTransportMaxConcurrentRequestsInBytesPerIp >> $R/resolved.txt 2>&1
python3 -I $H/client.py --ddl >> $R/driver.txt 2>&1 || { log "INVALID: ddl failed"; kill $PID; }
setsid nohup bash $H/monitor.sh $PID $R $STOP < /dev/null > $R/monitor.err 2>&1 &
setsid nohup bash $H/gcpause.sh $PID $R $STOP $T/logs < /dev/null > $R/gcpause.err 2>&1 &
setsid nohup bash $H/nearfail.sh $PID $R $STOP $T/logs $(( MH * 9 / 10 / 1048576 )) < /dev/null > $R/nearfail.err 2>&1 &
python3 $LIB/jvm.py snapshot $PID > $R/snapshot-base.json 2> $R/snapshot-base.err
log "jvm.py snapshot (baseline, forced GCs) rc=$?"
sleep 20
log "baseline done; client start N=$N"
P=$(( (N + 7) / 8 )); CP=""
for p in $(seq 0 $((P - 1))); do
  s=$(( p * 8 )); n=$(( N - s < 8 ? N - s : 8 ))
  python3 -I $H/client.py --arm $ARM --conn-start $s --conn-n $n --hold-s $HOLD --last-delay $LD --out $R --tag p$p > $R/client-p$p.err 2>&1 &
  CP="$CP $!"
done
alive(){ for c in $CP; do kill -0 $c 2>/dev/null && return 0; done; return 1; }
GUARD=""
while alive && kill -0 $PID 2>/dev/null; do
  sleep 1
  f=$(df -BM --output=avail /mydata | tail -1 | tr -dc 0-9); ma=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  if { [ "$f" -lt 6144 ] || [ "$ma" -lt 8192 ]; } && [ -z "$GUARD" ]; then GUARD="guard(disk ${f}M mem ${ma}M)"; log "GUARD: stopping client $GUARD"; for c in $CP; do kill $c; done; fi
done
if kill -0 $PID 2>/dev/null; then
  log "client ended; daemon alive (hold end) $GUARD"
  if grep -q "Dumping heap to" $R/stdout.txt && ! grep -q "Heap dump file created" $R/stdout.txt; then
    log "dump in progress at hold end: waiting (<= 900 s)"
    for i in $(seq 1 900); do grep -q "Heap dump file created" $R/stdout.txt && break; kill -0 $PID 2>/dev/null || break; sleep 1; done
    log "dump wait ended after ${i} s"
    for i in $(seq 1 30); do kill -0 $PID 2>/dev/null || break; sleep 1; done
  fi
  if kill -0 $PID 2>/dev/null; then
    python3 $LIB/jvm.py proc $PID > $R/proc-end.json 2>&1
    timeout 120 python3 $LIB/jvm.py direct $PID > $R/direct-end.json 2>&1
    log "hold-end histogram start"
    timeout 900 jcmd $PID GC.class_histogram > $R/histo-end.txt 2>&1
    log "hold-end histogram rc=$?"
  fi
  if kill -0 $PID 2>/dev/null; then
    kill $PID
    for i in $(seq 1 60); do kill -0 $PID 2>/dev/null || break; sleep 1; done
    kill -0 $PID 2>/dev/null && { log "kill -9"; kill -9 $PID; }
  fi
  END="hold $GUARD"
else
  echo "$(date +%s.%N | cut -c1-14)" > $R/daemon-exit-epoch
  log "daemon gone while client running"
  END=daemon-exit
  sleep 3; for c in $CP; do kill $c 2>/dev/null; done
fi
for c in $CP; do wait $c 2>/dev/null; done
touch $STOP
sleep 3
for i in $(seq 1 30); do systemctl --user is-active a11r13-$RID.scope >/dev/null 2>&1 || break; sleep 1; done
grep -qF "java.lang.OutOfMemoryError" $R/stdout.txt && END="$END oom:$(grep -m1 -F "java.lang.OutOfMemoryError" $R/stdout.txt | head -c 160)"
log "END $END"
cp $T/logs/system.log* $T/logs/gc.log* $T/logs/debug.log* $R/ 2>/dev/null
sleep 6
python3 -I $H/summarize.py $R > $R/summary.txt 2>&1
python3 -I $H/oomtime.py $R > $R/oomtime.txt 2>&1
python3 $LIB/jvm.py leftovers --ports 7000,7199,9042 > $R/leftovers.txt 2>&1; log "leftovers rc=$?"
done_ "$END"
