#!/bin/bash
# B23 A17 (default heap) run driver. Adapted from stage 2's harness/run.sh (stage2-orig/run.sh); differences are marked "A17:".
# usage: bash run.sh <label> <n1-heap: default | e.g. 2G> <arm T|C> <N> [size=64000] [threads=200]
#   Three fresh instances on loopback: n1 127.0.0.31 (victim coordinator, JMX 7231, token 0, data/commitlog/hints/dump on /mydata),
#   n2 127.0.0.32 (seed, live replica, JMX 7232, token -2, 8G heap, data on /dev/shm/b23a/<label>),
#   n3 127.0.0.33 (replica stopped before the load, JMX 7233, token -1, 8G heap, data on /dev/shm). num_tokens 1, RF 2.
#   Arm T: n3 stopped; C: n3 up. (Stage 2's arm I is not run here.)
# A17: n1 heap "default" = MAX_HEAP_SIZE, HEAP_NEWSIZE, MAX_DIRECT_MEMORY_SIZE unset: cassandra-env.sh resolves them (G1: 31,744 / 15,872 MiB);
#      the run is aborted (DONE budget) if VM.flags differ from MaxHeapSize=33285996544 MaxDirectMemorySize=16642998272.
# Stop (first of; A17 time windows scaled x2 = 31,744/15,872, DESIGN §3):
#   n1 death; 1,200 s from load start if no OOM banner yet; after an OOM banner: n1 death or banner + 2,400 s (dump on the slow disk);
#   stress done + 120 s only while K <= MaxHintsInProgress (no backlog); /dev/shm used > 48 GiB (storage stop);
#   n2 death (invalid); hung (no poll and no GC log for 360 s, only before an OOM banner).
# Launch detached: ( setsid nohup bash run.sh ... < /dev/null > /dev/null 2>&1 & ); progress <run>/logs/driver.log; done marker <run>/DONE.
set -u
LABEL=$1; HEAP=$2; ARM=$3; N=$4; SIZE=${5:-64000}; THREADS=${6:-200}
BASE=/mydata/jingsong-oom/a17-B23; ORIG=$BASE/cassandra          # A17: own copy of /mydata/s4/cassandra-base
H1=$ORIG
RUN=$BASE/$LABEL; SHM=/dev/shm/b23a/$LABEL; DUMP=$RUN/dump
H=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64/bin                          # A17: pc89 JDK 11 is a JRE; jcmd/jstack from JDK 8
CAP=1200; OOMWAIT=2400; SDWIN=120; HUNG=360; SHMSTOP=49152         # A17: scaled windows (DESIGN §3.1), storage stop (§3.2)
WANT_HEAP=33285996544; WANT_DIRECT=16642998272
rm -rf "$RUN" "$SHM"; mkdir -p "$RUN/logs" "$RUN/hist" "$DUMP" "$SHM"
LOG=$RUN/logs/driver.log
log() { echo "$(date +%s.%N | cut -c1-14) $(TZ=America/New_York date +%T) $*" >> "$LOG"; }
col() { tail -2 "$RUN/logs/poll1.log" 2>/dev/null | awk -v h="$(head -1 "$RUN/logs/poll1.log" 2>/dev/null)" -v want="$1" 'BEGIN{n=split(h,a," "); for(i=1;i<=n;i++) if(a[i]==want) c=i} NF==n && $1 ~ /^[0-9]+$/ {v=$c} END{print v}'; }
log "start label=$LABEL n1heap=$HEAP arm=$ARM N=$N size=$SIZE threads=$THREADS n1home=$H1 cap=$CAP oomwait=$OOMWAIT sdwin=$SDWIN hung=$HUNG shmstop=${SHMSTOP}MiB"
[ -f /mydata/s4/NODE-LOCK/owner ] && log "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
if ! grep -q 'jingsong-a17 B23' /mydata/s4/NODE-LOCK/owner 2>/dev/null; then log "lock does not name B23, abort"; echo busy > "$RUN/DONE"; exit 1; fi
if ps -eo comm,args | awk '$1=="java" && /CassandraDaemon/' | grep -q .; then log "another CassandraDaemon runs, abort"; echo othernode > "$RUN/DONE"; exit 1; fi
free -m >> "$LOG"; df -m /dev/shm /mydata >> "$LOG"
ADDR=(x 127.0.0.31 127.0.0.32 127.0.0.33); TOK=(x 0 -2 -1); JMX=(x 7231 7232 7233)
declare -A PID
for i in 1 2 3; do
  if [ $i = 1 ]; then HOME_I=$H1; D=$RUN/n1; else HOME_I=$ORIG; D=$SHM/n$i; fi
  mkdir -p "$RUN/n$i/logs" "$D"/{data,commitlog,hints,saved_caches,cdc_raw}
  cp -a "$HOME_I/conf" "$RUN/n$i/conf"; Y=$RUN/n$i/conf/cassandra.yaml
  sed -i -e "s|^cluster_name:.*|cluster_name: 'b23-$LABEL'|" -e "s|^num_tokens:.*|num_tokens: 1|" \
         -e "s|^# initial_token:.*|initial_token: ${TOK[$i]}|" \
         -e "s|^listen_address:.*|listen_address: ${ADDR[$i]}|" -e "s|^rpc_address:.*|rpc_address: ${ADDR[$i]}|" \
         -e "s|- seeds: \"127.0.0.1:7000\"|- seeds: \"127.0.0.32:7000\"|" \
         -e "s|^# hints_directory:.*|hints_directory: $D/hints|" \
         -e "s|^# commitlog_directory:.*|commitlog_directory: $D/commitlog|" \
         -e "s|^# cdc_raw_directory:.*|cdc_raw_directory: $D/cdc_raw|" \
         -e "s|^# saved_caches_directory:.*|saved_caches_directory: $D/saved_caches|" "$Y"
  sed -i -e "s|^# data_file_directories:|data_file_directories:\n    - $D/data\n# (orig) data_file_directories:|" "$Y"
  sed -i -e 's|^JMX_PORT="7199"|JMX_PORT="'${JMX[$i]}'"|' "$RUN/n$i/conf/cassandra-env.sh"
  echo "-Xlog:gc*=info,gc+heap=debug,safepoint=info:file=$RUN/n$i/logs/gc.log:time,uptime,level,tags:filecount=50,filesize=20M" >> "$RUN/n$i/conf/jvm-server.options"
  (cd "$HOME_I/conf" && diff -r . "$RUN/n$i/conf") > "$RUN/n$i/logs/conf.diff" 2>&1
done
startnode() { # $1 = node index
  local i=$1 HOME_I=$ORIG HP=8G HD=$SHM/dump-n$1
  if [ $i = 1 ]; then HOME_I=$H1; HP=$HEAP; HD=$DUMP; fi
  mkdir -p "$HD"
  ( unset MAX_HEAP_SIZE HEAP_NEWSIZE MAX_DIRECT_MEMORY_SIZE
    export CASSANDRA_CONF=$RUN/n$i/conf CASSANDRA_LOG_DIR=$RUN/n$i/logs CASSANDRA_HEAPDUMP_DIR=$HD \
      JVM_EXTRA_OPTS="-Dcassandra.printHeapHistogramOnOutOfMemoryError=true"
    [ "$HP" != default ] && export MAX_HEAP_SIZE=$HP   # A17: n1 "default" leaves the heap to cassandra-env.sh
    [ $i = 1 ] && echo "n1 env: MAX_HEAP_SIZE=${MAX_HEAP_SIZE:-<unset>} HEAP_NEWSIZE=${HEAP_NEWSIZE:-<unset>} MAX_DIRECT_MEMORY_SIZE=${MAX_DIRECT_MEMORY_SIZE:-<unset>}" >> "$LOG"
    ulimit -n 1048576 2>/dev/null
    setsid nohup systemd-run --user --scope -p MemorySwapMax=0 "$HOME_I/bin/cassandra" -f < /dev/null > "$RUN/n$i/logs/stdout.txt" 2>&1 & )
  local ok=0
  for k in $(seq 1 150); do sleep 2
    if ss -ltn | awk '{print $4}' | grep -qF "${ADDR[$i]}:9042"; then ok=1; break; fi
    ps -eo comm,args | awk '$1=="java"' | grep -qF -- "-Dcassandra.logdir=$RUN/n$i/logs" || [ $k -lt 5 ] || break
  done
  PID[$i]=$(ps -eo pid,comm,args | awk '$2=="java" && /CassandraDaemon/' | grep -F -- "-Dcassandra.logdir=$RUN/n$i/logs" | awk '{print $1}' | head -1)
  log "n$i native up=$ok pid=${PID[$i]}"; echo "${PID[$i]}" > "$RUN/n$i/pid.txt"
  [ $ok = 1 ]
}
stopall() {
  for p in ${BGP:-}; do kill "$p" 2>/dev/null; done
  for i in 1 2 3; do
    p=${PID[$i]:-}; [ -z "$p" ] && continue
    if kill -0 "$p" 2>/dev/null; then kill "$p"; for k in $(seq 1 30); do kill -0 "$p" 2>/dev/null || break; sleep 1; done; kill -0 "$p" 2>/dev/null && kill -9 "$p"; fi
  done
  log "all nodes stopped"
}
fail() { log "FAIL: $*"; stopall; echo "${2:-fail}: $1" > "$RUN/DONE"; rm -rf "$SHM"; rm -rf "$RUN"/n1/{data,commitlog,hints,saved_caches,cdc_raw}; exit 1; }
startnode 2 || fail "n2 start" nostart
startnode 3 || fail "n3 start" nostart
startnode 1 || fail "n1 start" nostart
NT1="$ORIG/bin/nodetool -h 127.0.0.1 -p 7231"
$NT1 status > "$RUN/logs/status-up.txt" 2>&1; cat "$RUN/logs/status-up.txt" >> "$LOG"
[ "$(grep -c '^UN' "$RUN/logs/status-up.txt")" = 3 ] || fail "not 3 UN" nostart
P1=${PID[1]}
tr '\0' ' ' < /proc/$P1/cmdline > "$RUN/logs/n1-cmdline.txt"
grep -o -- '-XX:MaxDirectMemorySize=[^ ]*\|-Xmx[^ ]*\|-Xms[^ ]*\|-XX:HeapDumpPath=[^ ]*\|-XX:+Use[A-Za-z0-9]*GC\|-XX:ParallelGCThreads=[^ ]*' "$RUN/logs/n1-cmdline.txt" | tr '\n' ' ' >> "$LOG"; echo >> "$LOG"
$J8/jcmd $P1 VM.flags > "$RUN/logs/n1-vmflags.txt" 2>&1
grep -o 'MaxDirectMemorySize=[0-9]*\|MaxHeapSize=[0-9]*\|G1HeapRegionSize=[0-9]*\|ParallelGCThreads=[0-9]*\|UseG1GC' "$RUN/logs/n1-vmflags.txt" | tr '\n' ' ' >> "$LOG"; echo >> "$LOG"
for i in 2 3; do $J8/jcmd ${PID[$i]} VM.flags 2>&1 | grep -o 'MaxHeapSize=[0-9]*' | sed "s/^/n$i /" >> "$LOG"; done
if [ "$HEAP" = default ]; then
  grep -q "MaxHeapSize=$WANT_HEAP" "$RUN/logs/n1-vmflags.txt" && grep -q "MaxDirectMemorySize=$WANT_DIRECT" "$RUN/logs/n1-vmflags.txt" || fail "budget flags differ" budget
fi
python3 -I $BASE/measure-lib/jvm.py proc $P1 > "$RUN/logs/jvmpy-proc-start.json" 2>&1
cat /proc/$P1/cgroup >> "$LOG"
STRESS="$ORIG/tools/bin/cassandra-stress"
SOPT="cl=ONE -schema replication(strategy=SimpleStrategy,factor=2) -col size=FIXED($SIZE) n=FIXED(1) -mode native cql3 protocolVersion=4 -node whitelist 127.0.0.31"
log "schema: stress write n=1000"
$STRESS write n=1000 $SOPT -rate threads=50 -errors ignore retries=0 > "$RUN/logs/stress-schema.txt" 2>&1
tail -25 "$RUN/logs/stress-schema.txt" | grep -i "op rate\|total partitions\|total errors\|error" >> "$LOG"
if [ "$ARM" != C ]; then
  log "stopping n3 (nodetool stopdaemon)"
  "$ORIG/bin/nodetool" -h 127.0.0.1 -p 7233 stopdaemon >> "$LOG" 2>&1
  for k in $(seq 1 30); do kill -0 ${PID[3]} 2>/dev/null || break; sleep 1; done
  kill -0 ${PID[3]} 2>/dev/null && { log "n3 still alive, SIGTERM"; kill ${PID[3]}; sleep 10; kill -9 ${PID[3]} 2>/dev/null; }
  for k in $(seq 1 30); do $NT1 status 2>/dev/null | grep -q '^DN *127.0.0.33' && break; sleep 1; done
  $NT1 status > "$RUN/logs/status-down.txt" 2>&1; cat "$RUN/logs/status-down.txt" >> "$LOG"
  grep -q '^DN *127.0.0.33' "$RUN/logs/status-down.txt" || fail "n3 not DN at n1" nostart
fi
log "n1 hints dir before load: $(du -sb $RUN/n1/hints | cut -f1) B, files $(ls $RUN/n1/hints | wc -l)"
cd "$H"
( java -cp "$BASE/classes" Poll 7231 1000 > "$RUN/logs/poll1.log" 2> "$RUN/logs/poll1.err" & echo $! > "$RUN/pp1" )
( java -cp "$BASE/classes" Poll 7232 1000 > "$RUN/logs/poll2.log" 2> "$RUN/logs/poll2.err" & echo $! > "$RUN/pp2" )
( while kill -0 $P1 2>/dev/null; do echo "$(date +%s.%N | cut -c1-14) $(du -sb $RUN/n1/hints 2>/dev/null | cut -f1) $(awk '/RssAnon/{print $2}' /proc/$P1/status 2>/dev/null)"; sleep 1; done > "$RUN/logs/hints-rss.log" 2>/dev/null & echo $! > "$RUN/pp3" )
( while true; do echo "$(date +%s) $(df -m --output=used /dev/shm | tail -1)"; sleep 5; done > "$RUN/logs/shm.log" & echo $! > "$RUN/pp4" )
# A17: dump-file appearance and size every 2 s, free memory every 5 s (separate files; no perturbation)
( while true; do f=$(ls "$DUMP"/*.hprof 2>/dev/null | head -1); [ -n "$f" ] && echo "$(date +%s) $(stat -c %s "$f")"; sleep 2; done > "$RUN/logs/dumpfile.log" & echo $! > "$RUN/pp5" )
( while true; do echo "$(date +%s) $(free -m | awk '/^Mem:/{print $3, $6, $7}')"; sleep 5; done > "$RUN/logs/mem.log" & echo $! > "$RUN/pp6" )
sleep 3
BGP="$(cat $RUN/pp1) $(cat $RUN/pp2) $(cat $RUN/pp3) $(cat $RUN/pp4) $(cat $RUN/pp5) $(cat $RUN/pp6)"
log "MaxHintsInProgress: $(grep MaxHintsInProgress $RUN/logs/poll1.err)"
C_MAX=$(grep -o 'MaxHintsInProgress=[0-9]*' $RUN/logs/poll1.err | cut -d= -f2); C_MAX=${C_MAX:-4096}
LSTART=$(date +%s); log "load start N=$N"
( $STRESS write n=$N $SOPT -rate threads=$THREADS -errors ignore retries=0 -log interval=1 file=$RUN/logs/stress-main.log > "$RUN/logs/stress-stdout.txt" 2>&1 & echo $! > "$RUN/spid" )
sleep 0.5; SPIDS=$(cat "$RUN/spid")
log "stress pids $SPIDS"
WHY=""; SDONE=""; VALID=1; OOMAT=""
while true; do
  sleep 1; NOW=$(date +%s); EL=$((NOW - LSTART))
  if ! kill -0 $P1 2>/dev/null; then WHY="n1 death at L+$EL"; break; fi
  if ! kill -0 ${PID[2]} 2>/dev/null; then WHY="n2 death at L+$EL"; VALID=0; break; fi
  if [ -z "$OOMAT" ] && grep -qF 'java.lang.OutOfMemoryError' "$RUN/n1/logs/stdout.txt" 2>/dev/null; then OOMAT=$EL; log "OOM banner in n1 stdout at L+$EL: $(grep -m1 -F 'java.lang.OutOfMemoryError' $RUN/n1/logs/stdout.txt | cut -c1-200)"; fi
  if [ -z "$OOMAT" ] && [ $EL -ge $CAP ]; then WHY="$CAP s cap"; break; fi
  if [ -n "$OOMAT" ] && [ $((EL - OOMAT)) -ge $OOMWAIT ]; then WHY="OOM banner + $OOMWAIT s, n1 alive"; break; fi
  SU=$(tail -1 "$RUN/logs/shm.log" | awk '{print $2}'); if [ -z "$OOMAT" ] && [ -n "$SU" ] && [ "$SU" -gt $SHMSTOP ]; then WHY="storage stop (shm ${SU} MiB) at L+$EL"; break; fi
  K=$(col K)
  alive=0; for c in $SPIDS; do kill -0 $c 2>/dev/null && alive=1; done
  if [ $alive = 0 ] && [ -z "$SDONE" ]; then SDONE=$EL; log "stress done at L+$EL K=$K"; fi
  if [ -n "$SDONE" ] && [ -z "$OOMAT" ] && [ $((EL - SDONE)) -ge $SDWIN ] && [ -n "$K" ] && [ "$K" -le "$C_MAX" ] 2>/dev/null; then WHY="stress done + $SDWIN s (K=$K <= $C_MAX)"; break; fi
  PM=$(stat -c %Y "$RUN/logs/poll1.log" 2>/dev/null || echo 0); GM=$(stat -c %Y "$RUN/n1/logs/gc.log" 2>/dev/null || echo 0)
  if [ -z "$OOMAT" ] && [ $((NOW - PM)) -ge $HUNG ] && [ $((NOW - GM)) -ge $HUNG ]; then $J8/jstack $P1 > "$RUN/logs/hung-threads.txt" 2>&1; kill -9 $P1; WHY="hung"; break; fi
  [ $((EL % 10)) = 0 ] && log "L+$EL K=$K pending=$(col mut_pending) old=$(col old) old_coll=$(col old_coll) unavail=$(col unavail) wr_done=$(col wr_done) shm=${SU}MiB"
done
log "stop: $WHY valid=$VALID oom_banner_at=${OOMAT:-none}"
for c in $SPIDS; do kill $c 2>/dev/null; done
sleep 2
kill -0 $P1 2>/dev/null && ALIVE=1 || ALIVE=0
[ $ALIVE = 1 ] && python3 -I $BASE/measure-lib/jvm.py proc $P1 > "$RUN/logs/jvmpy-proc-end.json" 2>&1
stopall
for k in $(seq 1 180); do ps -eo comm,args | awk '$1=="java"' | grep -qF -- "-Dcassandra.logdir=$RUN/n1/logs" || break; sleep 1; done
grep -nF 'java.lang.OutOfMemoryError' "$RUN/n1/logs/system.log" "$RUN/n1/logs/stdout.txt" 2>/dev/null | grep -v 'JVM Arguments' > "$RUN/logs/oom-grep.txt"
log "OOM lines: $(wc -l < $RUN/logs/oom-grep.txt); first: $(head -1 $RUN/logs/oom-grep.txt | cut -c1-300)"
log "n1 hints dir at end: $(du -sb $RUN/n1/hints | cut -f1) B; n1 data $(du -sb $RUN/n1/data | cut -f1) B; shm $(du -sb $SHM | cut -f1) B"
ls -la "$DUMP" >> "$LOG"
rm -rf "$SHM" "$RUN"/n1/{data,commitlog,hints,saved_caches,cdc_raw}
# A17: the dump is analysed in-line (before the next run starts) and deleted; used only if HotSpot wrote "Heap dump file created"
if ls "$DUMP"/*.hprof > /dev/null 2>&1; then
  if grep -q 'Heap dump file created' "$RUN/n1/logs/stdout.txt"; then log "dump analysis start"; bash $H/dumpproc.sh "$RUN" 0; log "dump analysis done"
  else log "dump incomplete (no 'Heap dump file created'): deleted unread"; ls -la "$DUMP"/*.hprof > "$RUN/logs/hprofhist.txt"; echo "incomplete, deleted unread" >> "$RUN/logs/hprofhist.txt"; rm -f "$DUMP"/*.hprof; fi
fi
log "done alive=$ALIVE why=$WHY valid=$VALID oom_banner_at=${OOMAT:-none}"
echo "alive=$ALIVE why=$WHY valid=$VALID oom_banner_at=${OOMAT:-none}" > "$RUN/DONE"
