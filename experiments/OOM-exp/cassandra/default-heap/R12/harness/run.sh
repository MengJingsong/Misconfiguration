#!/usr/bin/env bash
# A11 R12 run driver at the shipped default budget (from stage 2's run2.sh; changes marked A11).
# Usage: run.sh <run-id> <default|NG> <ident|distinct> <fixed:N | single:1,2,3> <cap-s> [dump:auto|jcmd@<s>]
#   heap "default": MAX_HEAP_SIZE / HEAP_NEWSIZE / MAX_DIRECT_MEMORY_SIZE unset, no -Xmx (A11: the one change).
#   tracing off, monitor 50, base build in every A11 arm (D-T, D-C, instchecks).
# Layout: $W/cassandra, $W/harness, $W/seed/data.tar, $W/runs/<run-id>; heap dumps in /dev/shm/a11r12/dump-<run-id>.
set -u
W=/mydata/jingsong-oom/a11-R12; H=$W/harness; LIB=$H/measure-lib
RID=$1; HEAP=$2; VAL=$3; MODE=$4; HOLD=$5; DUMPMODE=${6:-dump:auto}
K=${K:-$(cat $W/k_sel 2>/dev/null)}
T=$W/cassandra; R=$W/runs/$RID; DD=/dev/shm/a11r12/dump-$RID
mkdir -p $R $DD; exec > $R/driver.txt 2>&1
log(){ echo "$(date +%FT%T.%3N) $(date +%s.%3N) $*"; }
log "run $RID heap=$HEAP values=$VAL mode=$MODE cap=$HOLD k=$K dump=$DUMPMODE (tracing off, monitor 50, base build)"
[ -n "$K" ] || [ "${MODE%%:*}" = single ] || { log "ABORT: no k"; echo nostart > $R/DONE; exit 1; }
# preflight (A11: user-scoped, + /dev/shm room for a 31 GiB dump)
if pgrep -u $USER -f '[C]assandraDaemon' >/dev/null; then log "ABORT: a CassandraDaemon runs"; echo busy > $R/DONE; exit 1; fi
for p in 7000 7199 9042; do ss -ltn | grep -q ":$p " && { log "ABORT: port $p busy"; echo busy > $R/DONE; exit 1; }; done
free=$(df -BG --output=avail /mydata | tail -1 | tr -dc 0-9); shm=$(df -BG --output=avail /dev/shm | tail -1 | tr -dc 0-9)
[ "$free" -ge 40 ] && [ "$shm" -ge 40 ] || { log "ABORT: /mydata free ${free}G or /dev/shm free ${shm}G < 40G"; echo resources > $R/DONE; exit 1; }
log "free /mydata ${free}G /dev/shm ${shm}G; RAM: $(free -g | awk '/Mem:/{print $2" total "$7" available"}')"
rm -rf $T/data $T/logs
tar -C $T -xf $W/seed/data.tar || { log "ABORT: seed restore"; echo nostart > $R/DONE; exit 1; }
EXTRA=""
log "JVM_EXTRA_OPTS='$EXTRA'"
if [ "$HEAP" = default ]; then
  HENV="env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE"
else
  HENV="env MAX_HEAP_SIZE=$HEAP"
fi
log "heap env: $HENV"
( ulimit -n 100000; cd $T; exec $HENV CASSANDRA_HEAPDUMP_DIR=$DD JVM_EXTRA_OPTS="$EXTRA" \
    systemd-run --user --scope -p MemorySwapMax=0 --unit=a11r12-$RID -- bin/cassandra -f > $R/stdout.txt 2>&1 < /dev/null ) &
PID=
for i in $(seq 1 150); do
  sleep 2
  [ -z "$PID" ] && PID=$(pgrep -u $USER -f "CassandraDaemon" | head -1)
  grep -q "Starting listening for CQL clients" $R/stdout.txt 2>/dev/null && break
  if [ -n "$PID" ] && ! kill -0 $PID 2>/dev/null; then log "INVALID: daemon died during start"; echo nostart > $R/DONE; exit 1; fi
done
grep -q "Starting listening for CQL clients" $R/stdout.txt || { log "INVALID: no CQL in 300 s"; [ -n "$PID" ] && kill -9 $PID; echo nostart > $R/DONE; exit 1; }
log "daemon pid $PID up"
echo $PID > $R/pid
jcmd $PID VM.flags > $R/vm-flags.txt 2>&1
jcmd $PID VM.command_line > $R/vm-cmdline.txt 2>&1
grep -i "open files" /proc/$PID/limits >> $R/vm-flags.txt
# A11: budget check (shipped G1 default on this node)
if [ "$HEAP" = default ]; then
  if ! grep -q 'MaxHeapSize=33285996544' $R/vm-flags.txt || ! grep -q 'MaxDirectMemorySize=16642998272' $R/vm-flags.txt || ! grep -q '+UseG1GC' $R/vm-flags.txt; then
    log "INVALID: budget flags differ"; kill -9 $PID; echo budget > $R/DONE; exit 1; fi
  log "budget ok: MaxHeapSize=33285996544 MaxDirectMemorySize=16642998272 G1"
fi
python3 -I $LIB/jvm.py proc $PID > $R/jvmpy-proc-start.json 2>&1
setsid nohup bash $H/monitor.sh $PID $R $T < /dev/null > $R/monitor.err 2>&1 &
MPID=$!
echo $MPID > $R/monitor.pid
# A11: gc.log rotation collector (shipped -Xlog keeps 10 x 10 MB files; copy each rotated file once) + dump-file watch
setsid nohup bash $H/gccollect.sh $PID $T/logs $R/gcarch $DD $R/dumpwatch.txt < /dev/null > $R/gccollect.err 2>&1 &
GPID=$!
echo $GPID > $R/gccollect.pid
CARGS="--fixed ${MODE#fixed:} --hold-s $HOLD"
DARG=""; [ "$VAL" = distinct ] && DARG="--distinct"
log "client start --k $K --tracing off $DARG $CARGS"
if [ "${MODE%%:*}" = single ]; then
  ( for kk in $(echo ${MODE#single:} | tr , ' '); do python3 -I $H/client.py --single $kk --count 20; done > $R/single.txt 2>&1 ) &
else
  python3 -I $H/client.py --k $K --tracing off $DARG $CARGS --out $R > $R/client.err 2>&1 &
fi
CPID=$!; CSTART=$(date +%s)
log "client pid $CPID"
JD=0
while kill -0 $CPID 2>/dev/null && kill -0 $PID 2>/dev/null && [ ! -e $R/DISKGUARD ]; do
  sleep 1
  # A11 instcheck only: one live-object dump (jcmd GC.heap_dump) at client start + <s> s, to test the dump scripts
  if [ "${DUMPMODE%%@*}" = "dump:jcmd" ] && [ $JD = 0 ]; then
    el=$(( $(date +%s) - CSTART ))
    if [ $el -ge ${DUMPMODE#*@} ]; then log "jcmd GC.heap_dump start"; jcmd $PID GC.heap_dump $DD/jcmd-$RID.hprof > $R/jcmd-dump.txt 2>&1; log "jcmd GC.heap_dump end"; JD=1; fi
  fi
done
if [ -e $R/DISKGUARD ]; then
  log "disk guard fired"; END=diskguard; kill -9 $PID 2>/dev/null; sleep 2; kill $CPID 2>/dev/null
elif kill -0 $PID 2>/dev/null; then
  log "client ended; daemon alive (hold end)"
  python3 -I $LIB/jvm.py proc $PID > $R/jvmpy-proc-end.json 2>&1
  kill $PID
  for i in $(seq 1 60); do kill -0 $PID 2>/dev/null || break; sleep 1; done
  kill -0 $PID 2>/dev/null && { log "kill -9"; kill -9 $PID; }
  END=hold
else
  log "daemon gone while client running"
  END=daemon-exit
  sleep 3; kill $CPID 2>/dev/null
fi
wait $CPID 2>/dev/null
sleep 3
for i in $(seq 1 120); do systemctl --user is-active a11r12-$RID.scope >/dev/null 2>&1 || break; sleep 1; done
kill $MPID 2>/dev/null; pkill -P $MPID 2>/dev/null
sleep 3; kill $GPID 2>/dev/null; pkill -P $GPID 2>/dev/null
grep -qF "java.lang.OutOfMemoryError" $R/stdout.txt && END="$END oom:$(grep -m1 -F "java.lang.OutOfMemoryError" $R/stdout.txt | head -c 160)"
log "END $END"
cp $T/logs/system.log* $T/logs/gc.log* $R/ 2>/dev/null
grep -h "Scheduling monitoring task" $R/system.log* > $R/montask.txt 2>/dev/null
WANT="max operations 50"
if [ -s $R/montask.txt ] && ! grep -q "$WANT\$" $R/montask.txt; then log "INVALID: monitor setting differs: $(cat $R/montask.txt)"; echo monitor > $R/DONE; fi
[ -s $R/montask.txt ] || log "NOTE: no 'Scheduling monitoring task' line (no slow/failed op reached the monitor)"
ls -l $T/logs/ > $R/logs-ls.txt 2>&1
ls -l $DD/ > $R/dumpdir-ls.txt 2>&1
bash $H/drains.sh $T/logs > $R/drains.txt 2>&1
# A11: keep the debug.log lines that are not monitor names (squashed), for the slow-drain / VM-limit check
{ for f in $(ls -tr $T/logs/debug.log*.zip 2>/dev/null) $T/logs/debug.log; do [ -e "$f" ] || continue
    case "$f" in *.zip) unzip -p "$f" ;; *) cat "$f" ;; esac; done; } | python3 -I $H/squash.py \
  | grep -aE 'OutOfMemoryError|MonitoringTask|operations (were slow|timed out)|Query cancelled|exceeds VM limit|^ERROR|^WARN' | cut -c1-400 > $R/debug-excerpt.txt 2>&1
rm -f $T/logs/debug.log*
python3 -I $H/summarize.py $R > $R/summary.txt 2>&1
[ -e $R/DONE ] || echo "$END" | cut -c1-200 > $R/DONE
log "done"
