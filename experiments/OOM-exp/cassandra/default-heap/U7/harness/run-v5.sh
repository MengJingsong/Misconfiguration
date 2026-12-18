#!/usr/bin/env bash
# run-v5.sh: copy of the frozen run.sh made after the readings for the supporting arm D-T-V5 (RESULTS.md §3); the only
# change: the periodic -all histogram interval is HPERIOD (env, default 900 = run.sh) instead of the fixed 900 s.
# U7 A11 run driver (pc75). Adapted from stage 2's run.sh (harness/stage2-orig/run.sh; diff in DESIGN.md §7). Changes:
#  - W=/mydata/jingsong-oom/a11-U7; refuses unless /mydata/s4/NODE-LOCK/owner names "jingsong-a11 U7"
#  - heap "auto" = the change under test: MAX_HEAP_SIZE, HEAP_NEWSIZE, MAX_DIRECT_MEMORY_SIZE unset (env -u), so the
#    shipped conf/cassandra-env.sh resolves the budget; budget gate: INVALID unless VM.flags show
#    MaxHeapSize=33285996544 (31,744 MiB) and MaxDirectMemorySize=16642998272 (15,872 MiB)
#  - JVM_EXTRA_OPTS: -XX:-HeapDumpOnOutOfMemoryError (as stage 2's >= 8 GiB search arms) and a second, small GC log
#    (gc*=info, rotated 10 x 50 MB) in $R/gcA/ because the shipped gc.log (heap*=trace, 10 x 10 MB) rotates away the
#    early part of a 1-hour run; instrumentation only
#  - CAP (env, default 3600 s) from the first send; HOLD (env, default 0): a run whose steps all end keeps the daemon
#    up, watching for the endpoint, until first send + HOLD s (D-C: 900)
#  - measure-lib: jvm.py snapshot (forces GC on the idle node) + proc after the DDL; proc and direct at the stop if
#    alive (leftovers are checked by seq.sh's caller after the series: run.sh's own shell would count)
#  - non-forcing histograms (GC.class_histogram -all, top 45 + Total line) every 900 s after monitor.sh's at-75 % one, right
#    after an OOM banner if the JVM is alive, and at the stop if alive
#  - endpoint files: load.t0 (epoch s of the first send), oom.banner / death / mark1500 ("<s after load.t0> <epoch>")
#  - after the run: gcwin.py (service-loss criterion) and gctrend.py on gcA, summarize.py (stage 2), verdict.py
# Usage: run.sh <run-id> <base> <auto> <step> [<step> ...]   step = kind:P:Q:K0
set -u
W=/mydata/jingsong-oom/a11-U7; H=$W/harness; T=$W/cassandra; LIB=$W/measure-lib
RID=$1; CONF=$2; HEAP=$3; shift 3; STEPS="$*"
CAP=${CAP:-3600}; HOLD=${HOLD:-0}
R=$W/runs/$RID; STOP=$R/STOP
[ -e $R ] && { echo "run dir $R exists"; exit 1; }
mkdir -p $R/gcA; exec >> $R/driver.txt 2>&1
log(){ echo "$(date +%FT%T%z) $*"; }
log "run $RID conf=$CONF heap=$HEAP steps=$STEPS CAP=$CAP HOLD=$HOLD"
grep -q "^jingsong-a11 U7" /mydata/s4/NODE-LOCK/owner 2>/dev/null || { log "INVALID: ABORT lock does not name U7"; exit 1; }
if pgrep -f 'org.apache.cassandra.service.CassandraDaemon' >/dev/null; then log "INVALID: ABORT a CassandraDaemon runs"; exit 1; fi
for p in 7000 7199 9042; do ss -ltn | grep -q ":$p " && { log "INVALID: ABORT port $p busy"; exit 1; }; done
free=$(df -BG --output=avail /mydata | tail -1 | tr -dc 0-9)
[ "$free" -ge 40 ] || { log "INVALID: ABORT /mydata free ${free}G < 40G"; exit 1; }
log "free ${free}G"
[ "$CONF" = base ] || { log "INVALID: only conf base in this design"; exit 1; }
CD=$T/conf
md5sum $CD/cassandra.yaml $CD/jvm11-server.options $CD/cassandra-env.sh $CD/jvm-server.options > $R/conf-md5.txt
grep -n "^authenticator\|^in_select_cartesian" $CD/cassandra.yaml >> $R/conf-md5.txt
rm -rf $T/data $T/logs
EX="-XX:-HeapDumpOnOutOfMemoryError -Xlog:gc*=info:file=$R/gcA/gc.log:time,uptime,level,tags:filecount=10,filesize=50m"
[ "$HEAP" = auto ] || { log "INVALID: only heap auto in this design"; exit 1; }
echo "env: MAX_HEAP_SIZE=<unset> HEAP_NEWSIZE=<unset> MAX_DIRECT_MEMORY_SIZE=<unset> JVM_EXTRA_OPTS=$EX" > $R/run.meta
( ulimit -n 100000; cd $T; exec env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE CASSANDRA_CONF=$CD JVM_EXTRA_OPTS="$EX" CASSANDRA_HEAPDUMP_DIR=$R \
    setsid nohup systemd-run --user --scope -p MemorySwapMax=0 --unit=a11u7-$RID-$(date +%s) -- bin/cassandra -f > $R/stdout.txt 2>&1 < /dev/null ) &
PID=
for i in $(seq 1 150); do
  sleep 2
  [ -z "$PID" ] && PID=$(pgrep -f 'org.apache.cassandra.service.CassandraDaemon' | head -1)
  grep -q "Starting listening for CQL clients" $R/stdout.txt 2>/dev/null && break
  if [ -n "$PID" ] && ! kill -0 $PID 2>/dev/null; then log "INVALID: daemon died during start"; exit 1; fi
done
grep -q "Starting listening for CQL clients" $R/stdout.txt || { log "INVALID: no CQL in 300 s"; [ -n "$PID" ] && kill -9 $PID; exit 1; }
log "daemon pid $PID up"
echo $PID > $R/pid
touch $R/nodump
jcmd $PID VM.flags > $R/vm-flags.txt 2>&1
jcmd $PID VM.command_line > $R/vm-cmdline.txt 2>&1
grep -i "open files" /proc/$PID/limits >> $R/vm-flags.txt
grep -o -E "native_transport_max_request_data_in_flight[a-z_]*=[^;]*;|native_transport_max_message_size=[^;]*;|in_select_cartesian_product[a-z_]*=[^;]*;|memtable_heap_space=[^;]*;|max_mutation_size=[^;]*;|native_transport_receive_queue_capacity=[^;]*;|memtable_allocation_type=[^;]*;|authenticator=[^;]*;|commitlog_segment_size=[^;]*;|native_transport_max_threads=[^;]*;|write_request_timeout=[^;]*;|native_transport_timeout=[^;]*;" $T/logs/system.log | sort -u > $R/resolved.txt
HB=$(tr ' ' '\n' < $R/vm-flags.txt | sed -n 's/^-XX:MaxHeapSize=//p'); DB=$(tr ' ' '\n' < $R/vm-flags.txt | sed -n 's/^-XX:MaxDirectMemorySize=//p')
log "VM.flags MaxHeapSize=$HB MaxDirectMemorySize=$DB"
BUDGET_OK=1
if [ "$HB" != 33285996544 ] || [ "$DB" != 16642998272 ]; then log "INVALID: budget heap=$HB direct=$DB"; BUDGET_OK=0; fi
if [ $BUDGET_OK = 1 ]; then
python3 -I $H/u7.py ddl >> $R/driver.txt 2>&1 || { log "INVALID: ddl failed"; BUDGET_OK=0; }
python3 -I $H/u7.py settings > $R/settings.txt 2>&1
python3 -I $LIB/jvm.py snapshot $PID > $R/snap-base.json 2> $R/snap-base.err
python3 -I $LIB/jvm.py proc $PID > $R/proc-base.json 2>&1
setsid nohup bash $H/monitor.sh $PID $R $STOP < /dev/null > $R/monitor.err 2>&1 &
sleep 20
log "baseline done"
fi
T0=$(date +%s); END=""; echo "$T0" > $R/load.t0; cp $R/load.t0 $R/gcA/load.t0
[ $BUDGET_OK = 1 ] || { END="INVALID"; STEPS=""; }
el(){ echo $(( $(date +%s) - T0 )); }
LASTH=-1; M1500=0
periodic(){  # every loop tick: mark1500, periodic -all histograms after the at-75 % one
  local e; e=$(el)
  [ $M1500 = 0 ] && [ $e -ge 1500 ] && { M1500=1; echo "$e $(date +%s)" > $R/mark1500; }
  if [ -e $R/class-histo.txt ]; then
    [ $LASTH = -1 ] && LASTH=$e
    if [ $(( e - LASTH )) -ge ${HPERIOD:-900} ]; then LASTH=$e; log "periodic histogram at +${e}s"
      { echo "histogram -all at +${e}s $(date +%s)"; timeout 300 jcmd $PID GC.class_histogram -all 2>&1 | awk 'NR<=45 || /^Total/'; } > $R/histo-p$e.txt; fi
  fi
}
# endpoint (stage 2 amendment): the OOM line is in stdout (no dump in this design); first sighting writes oom.banner
oom_done(){ grep -qF "java.lang.OutOfMemoryError" $R/stdout.txt || return 1
  [ -e $R/oom.banner ] || echo "$(el) $(date +%s)" > $R/oom.banner
  return 0; }
after_oom(){ log "OOM endpoint ($1)"; if kill -0 $PID 2>/dev/null; then
    { echo "histogram -all after OOM banner at +$(el)s $(date +%s)"; timeout 300 jcmd $PID GC.class_histogram -all 2>&1 | awk 'NR<=45 || /^Total/'; } > $R/histo-oom.txt; fi
  log "30 s for OnOutOfMemoryError"; sleep 30; }
for st in $STEPS; do
  IFS=: read kind p q k0 <<< "$st"
  kill -0 $PID 2>/dev/null || { log "daemon gone before step $st"; END="daemon-exit"; break; }
  log "step $st start"
  python3 -I $H/u7.py send --kind $kind --p $p --q $q --k0 $k0 --out $R/client.txt >> $R/client.err 2>&1 &
  CP=$!
  while kill -0 $CP 2>/dev/null && kill -0 $PID 2>/dev/null; do
    sleep 1; periodic
    if [ $(el) -ge $CAP ]; then log "CAP ${CAP}s reached in step $st"; END="cap"; break; fi
    f=$(df -BM --output=avail /mydata | tail -1 | tr -dc 0-9)
    [ "$f" -lt 20480 ] && { log "DISK GUARD ${f}M"; END="disk-guard"; break; }
    if oom_done; then after_oom "step $st, client alive"; END="oom"; break; fi
  done
  [ -n "$END" ] && break
  if ! kill -0 $PID 2>/dev/null; then log "daemon gone during step $st"; END="daemon-exit"; sleep 3; kill $CP 2>/dev/null; break; fi
  # stage 2 amendment: a client that lost its connection does not end the step; wait for daemon exit, endpoint or cap
  if tail -1 $R/client.txt | grep -q -E "outcome=ERR (NoHostAvailable|ConnectionShutdown|OperationTimedOut|ConnectionException)"; then
    log "step $st client lost its connection: $(tail -1 $R/client.txt | cut -c1-160); waiting for daemon exit or cap"
    while kill -0 $PID 2>/dev/null; do
      sleep 2; periodic
      if [ $(el) -ge $CAP ]; then log "CAP ${CAP}s reached in step $st (daemon alive)"; END="cap"; break; fi
      if oom_done; then after_oom "step $st"; END="oom"; break; fi
    done
    [ -z "$END" ] && { log "daemon gone during step $st (after client loss)"; END="daemon-exit"; }
    break
  fi
  wait $CP
  log "step $st client done: $(tail -1 $R/client.txt)"
  sleep 15
  python3 -I $H/u7.py count --k $k0 >> $R/client.txt 2>&1
  python3 -I $H/u7.py count --k $(( k0 + p - 1 )) >> $R/client.txt 2>&1
done
if [ -z "$END" ] && [ $(el) -lt $HOLD ]; then
  log "steps done; holding to first send + ${HOLD}s"
  while kill -0 $PID 2>/dev/null && [ $(el) -lt $HOLD ]; do
    sleep 2; periodic
    if oom_done; then after_oom "hold"; END="oom"; break; fi
  done
  [ -z "$END" ] && ! kill -0 $PID 2>/dev/null && END="daemon-exit"
fi
[ -z "$END" ] && END="survived"
[ "$END" = daemon-exit ] && [ ! -e $R/death ] && echo "$(el) $(date +%s)" > $R/death
oom_done >/dev/null 2>&1
if kill -0 $PID 2>/dev/null; then
  { echo "histogram -all at stop +$(el)s $(date +%s)"; timeout 300 jcmd $PID GC.class_histogram -all 2>&1 | awk 'NR<=45 || /^Total/'; } > $R/histo-end.txt
  timeout 60 python3 -I $LIB/jvm.py proc $PID > $R/proc-end.json 2>&1
  timeout 120 python3 -I $LIB/jvm.py direct $PID > $R/direct-end.json 2>&1
  log "stopping daemon ($END) at +$(el)s"
  kill $PID
  for i in $(seq 1 60); do kill -0 $PID 2>/dev/null || break; sleep 1; done
  kill -0 $PID 2>/dev/null && { log "kill -9"; kill -9 $PID; }
fi
pkill -f "$H/u7.py" 2>/dev/null
touch $STOP
sleep 3
for i in $(seq 1 30); do pgrep -f "Jmx 7199 poll" >/dev/null || break; sleep 1; done
grep -qF "java.lang.OutOfMemoryError" $R/stdout.txt && END="OOM($END) oom:$(grep -m1 -F "java.lang.OutOfMemoryError" $R/stdout.txt | head -c 160)"
log "END $END"
cp $T/logs/system.log* $T/logs/debug.log $T/logs/gc.log* $R/ 2>/dev/null
gzip -f $R/debug.log 2>/dev/null
sleep 6
python3 -I $H/summarize.py $R > $R/summary.txt 2>&1
python3 -I $H/gcwin.py $R/gcA > $R/gcwin.txt 2>&1
python3 -I $H/gctrend.py $R/gcA > $R/gctrend.txt 2>&1
python3 -I $H/verdict.py run $R > $R/verdict.json 2>&1
rm -rf $T/data $T/logs
log "done"
