#!/usr/bin/env bash
# B12 A11 run driver (adapted from stage 2's run.sh; differences marked "A11").
# Usage: run.sh <run-id> <SERIAL|ONE> <K> <N_max> <M> <plateau> <hold_s> <max_load_s> [heap: default|2G|...]
# Layout: $W/cassandra (cp -a of /mydata/s4/cassandra-base), $W/harness, $W/runs/<run-id>; heap dumps to /dev/shm/a11-B12/<run-id>.
# A11: heap "default" = MAX_HEAP_SIZE/HEAP_NEWSIZE unset, cassandra-env.sh resolves the shipped G1 budget; run aborts (DONE budget)
#      unless VM.flags MaxHeapSize=33285996544 and MaxDirectMemorySize=16642998272.
set -u
W=/mydata/jingsong-oom/a11-B12; H=$W/harness
RID=$1; CLV=$2; K=$3; NMAX=$4; M=$5; PLAT=$6; HOLD=$7; MAXL=$8; HEAP=${9:-default}
T=$W/cassandra; R=$W/runs/$RID; D=/dev/shm/a11-B12/$RID; L=$T/logs
mkdir -p $R $D; exec > $R/driver.txt 2>&1
log(){ echo "$(date +%FT%T) $*"; }
done_(){ echo "$1" > $R/DONE; log "DONE $1"; }
NT=$T/bin/nodetool
log "run $RID heap=$HEAP K=$K cl=$CLV nmax=$NMAX m=$M plateau=$PLAT hold=$HOLD maxload=$MAXL arch=$(uname -m) host=$(hostname -s)"
# A11: node lock
grep -q '^jingsong-a11 B12' /mydata/s4/NODE-LOCK/owner 2>/dev/null || { log "ABORT: lock not B12: $(cat /mydata/s4/NODE-LOCK/owner 2>&1)"; done_ othernode; exit 1; }
# 1. preflight
if ps -eo cmd | grep -q '[C]assandraDaemon'; then log "ABORT: a CassandraDaemon runs"; done_ busy; exit 1; fi
for p in 7000 7199 9042; do ss -ltn | grep -q ":$p " && { log "ABORT: port $p busy"; done_ busy; exit 1; }; done
free=$(df -BG --output=avail /mydata | tail -1 | tr -dc 0-9); shm=$(df -BG --output=avail /dev/shm | tail -1 | tr -dc 0-9)
memav=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
log "free /mydata ${free}G /dev/shm ${shm}G MemAvailable ${memav}G"
[ "$free" -ge "${NEED_G:-8}" ] || { log "ABORT: /mydata free ${free}G < ${NEED_G:-8}G"; done_ resources; exit 1; }
[ "$shm" -ge 34 ] || { log "ABORT: /dev/shm free ${shm}G"; done_ resources; exit 1; }
[ "$memav" -ge 90 ] || { log "ABORT: MemAvailable ${memav}G"; done_ resources; exit 1; }
# 2. wipe
rm -rf $T/data $T/logs
md5sum $T/conf/cassandra.yaml $T/conf/jvm11-server.options $T/conf/cassandra-env.sh | tee $R/conf-md5.txt
# 3. start (A11: no MAX_HEAP_SIZE unless a heap is given)
if [ "$HEAP" = default ]; then HEAPENV="env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE -u JVM_OPTS"; else HEAPENV="env MAX_HEAP_SIZE=$HEAP"; fi
( ulimit -n 100000; cd $T; exec $HEAPENV JVM_EXTRA_OPTS= CASSANDRA_HEAPDUMP_DIR=$D systemd-run --user --scope -p MemorySwapMax=0 \
    --unit=a11b12-$RID -- bin/cassandra -f > $R/stdout.txt 2>&1 < /dev/null ) &
PID=
for i in $(seq 1 150); do
  sleep 2
  [ -z "$PID" ] && PID=$(pgrep -u $(id -u) -f "CassandraDaemon" | head -1)
  grep -q "Starting listening for CQL clients" $R/stdout.txt 2>/dev/null && break
  if [ -n "$PID" ] && ! kill -0 $PID 2>/dev/null; then log "INVALID: daemon died during start"; done_ nostart; exit 1; fi
done
grep -q "Starting listening for CQL clients" $R/stdout.txt || { log "INVALID: no CQL in 300 s"; [ -n "$PID" ] && kill -9 $PID; done_ nostart; exit 1; }
log "daemon pid $PID up"
echo $PID > $R/pid
# 4. flags and read-back
jcmd $PID VM.flags > $R/vm-flags.txt 2>&1
jcmd $PID VM.command_line > $R/vm-cmdline.txt 2>&1
if [ "$HEAP" = default ]; then
  if ! grep -q -- '-XX:MaxHeapSize=33285996544' $R/vm-flags.txt || ! grep -q -- '-XX:MaxDirectMemorySize=16642998272' $R/vm-flags.txt; then
    log "ABORT: budget not the shipped default: $(grep -oE 'MaxHeapSize=[0-9]+|MaxDirectMemorySize=[0-9]+' $R/vm-flags.txt | tr '\n' ' ')"
    kill $PID; sleep 30; kill -9 $PID 2>/dev/null; done_ budget; exit 1
  fi
fi
python3 -I $H/client.py --settings > $R/settings.txt 2>&1
cat $R/settings.txt
# 5. DDL, baseline histogram
python3 -I $H/client.py --ddl || { log "INVALID: ddl failed"; kill $PID; done_ nostart; exit 1; }
sleep 3
# A11: measure-lib snapshot (baseline live heap, direct, RssAnon; starts the local management agent before the load)
timeout 300 python3 -I /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py snapshot $PID > $R/snapshot-0.json 2> $R/snapshot-0.err
timeout 120 jcmd $PID GC.class_histogram > $R/histo-0.txt 2>&1
milestone(){  # $1 = tag
  timeout 120 jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1
  { echo "== $(date +%FT%T) $1"
    timeout 60 $NT tablestats system.paxos b12.t 2>&1 | grep -E "Table:|Memtable|SSTable count|Space used \(live\)|Number of partitions"
    for nm in MemtableOnHeapDataSize AllMemtablesOnHeapDataSize; do
      echo "system.paxos $nm $(timeout 30 $NT sjk mx -b org.apache.cassandra.metrics:type=Table,keyspace=system,scope=paxos,name=$nm -f Value --get 2>/dev/null | tail -1)"
    done
    timeout 60 $NT info 2>&1 | grep -iE "key cache|heap memory"
    df -BM --output=used,avail /mydata | tail -1 | sed 's/^/df_mydata /'
  } >> $R/milestones.txt
}
milestone 0
# 6. monitor + client (A11: + gcpause.sh, nearfail.sh, df/meminfo guard)
STOP=$R/stop-aux
( setsid nohup $H/monitor.sh $PID $R $T < /dev/null > $R/monitor.err 2>&1 & )
( setsid nohup $H/gcpause.sh $PID $R $STOP $L < /dev/null > $R/gcpause.err 2>&1 & )
( setsid nohup $H/nearfail.sh $PID $R $STOP $L 28569 < /dev/null > $R/nearfail.err 2>&1 & )
log "client start"
python3 -I $H/client.py --cl $CLV --K $K --nmax $NMAX --m $M --plateau $PLAT --hold-after-s $HOLD --max-load-s $MAXL --out $R > $R/client.err 2>&1 &
CPID=$!
# 7. serve milestones; guard; daemon-exit epoch (1 s)
GUARD=
while kill -0 $CPID 2>/dev/null && kill -0 $PID 2>/dev/null; do
  for f in $R/ms-*.req; do
    [ -e "$f" ] || continue
    n=$(basename $f .req); n=${n#ms-}
    [ -e $R/ms-$n.done ] && continue
    log "milestone $n drained=$(cat $f)"
    milestone $n
    touch $R/ms-$n.done
  done
  fr=$(df -BG --output=avail /mydata | tail -1 | tr -dc 0-9); ma=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
  if [ -z "$GUARD" ] && { [ "$fr" -lt 40 ] || [ "$ma" -lt 16 ]; }; then GUARD="guard free=${fr}G memav=${ma}G"; log "GUARD: $GUARD, stopping client"; kill $CPID; fi
  sleep 1
done
if kill -0 $PID 2>/dev/null; then
  # 8. client ended, daemon alive
  log "client ended; daemon alive; hold 60 s"
  sleep 60
  kill -0 $PID 2>/dev/null && milestone end
  kill -0 $PID 2>/dev/null && timeout 300 python3 -I /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py proc $PID > $R/proc-end.json 2>&1
  END=alive
  kill $PID
  for i in $(seq 1 60); do kill -0 $PID 2>/dev/null || break; sleep 1; done
  kill -0 $PID 2>/dev/null && { log "kill -9"; kill -9 $PID; }
else
  # 9. daemon died
  date +%s.%N | cut -c1-14 > $R/daemon-exit-epoch
  log "daemon gone while client running"
  END=daemon-exit
  for i in $(seq 1 40); do kill -0 $CPID 2>/dev/null || break; sleep 1; done
  kill $CPID 2>/dev/null
fi
wait $CPID 2>/dev/null
touch $STOP
sleep 6
for i in $(seq 1 30); do systemctl --user is-active a11b12-$RID.scope >/dev/null 2>&1 || break; sleep 1; done
grep -qF "java.lang.OutOfMemoryError" $R/stdout.txt && END="$END oom:$(grep -m1 -F "java.lang.OutOfMemoryError" $R/stdout.txt | head -c 160)"
[ -n "$GUARD" ] && END="$END $GUARD"
log "END $END"
# 10. logs, summary
cp $L/system.log* $L/debug.log* $L/gc.log* $R/ 2>/dev/null
pkill -u $(id -u) -f "monitor.sh $PID" 2>/dev/null
du -sh $T/data >> $R/driver.txt 2>&1
python3 -I $H/summarize.py $R > $R/summary.txt 2>&1
ls -la $D >> $R/driver.txt
# 11. wipe data
rm -rf $T/data
case "$END" in daemon-exit*) done_ daemon-exit;; *) done_ "alive${GUARD:+ guard}";; esac
log "done"
