#!/usr/bin/env bash
# o145 cluster tier (B3e) on the node, for each C in $CS (default "0 64 512"). Runs detached; logs everything.
set -uo pipefail
W=${W:-/mydata/jingsong-cass-s4/o145}
CS=${CS:-"0 64 512"}
LOG=$W/logs/cluster.log
exec >>"$LOG" 2>&1
ts() { date +%s%3N; }
run() { echo "+ [$(ts)] $*"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
S=$W/src; cd $S
NT="bin/nodetool -p 17199"
BM=$(find $S/build -name 'byteman-4.0.20.jar' | head -1)
echo "=== cluster.sh start $(date) on $(hostname) $(uname -m) BM=$BM CS=$CS"
ulimit -n 100000 2>/dev/null || ulimit -n $(ulimit -Hn); echo "ulimit -n $(ulimit -n)"
cp $W/harness/rcm.btm $W/rcm.btm; cp $W/harness/blobs.yaml $W/blobs.yaml
grep -q '^JMX_PORT="17199"' conf/cassandra-env.sh || run sed -i 's/^JMX_PORT="7199"/JMX_PORT="17199"/' conf/cassandra-env.sh
grep -n '^JMX_PORT=' conf/cassandra-env.sh
rss() { echo "$(ts) $(grep RssAnon /proc/$1/status)"; }
die() { echo "FATAL: $*"; [ -n "${PID:-}" ] && kill $PID 2>/dev/null; [ -n "${SAMP:-}" ] && kill $SAMP 2>/dev/null; exit 1; }
for C in $CS; do
  R=$W/run-$C
  echo "===== C=$C start $(date)"
  run rm -rf $W/node; mkdir -p $W/node $R
  python3 $W/harness/edit_yaml.py conf/cassandra.yaml $W $C || die "yaml check failed"
  rm -f logs/system.log logs/debug.log
  echo "+ [$(ts)] start node C=$C"
  MAX_HEAP_SIZE=2G HEAP_NEWSIZE=400M JVM_EXTRA_OPTS="-javaagent:$BM=script:$W/rcm.btm" \
    bin/cassandra -f -p $R/pid > $R/stdout.log 2>&1 &
  LAUNCH=$!
  up=0
  for i in $(seq 1 120); do
    sleep 5
    kill -0 $LAUNCH 2>/dev/null || die "daemon died during start (C=$C)"
    if $NT status 2>/dev/null | grep -q '^UN' && [ "$($NT statusbinary 2>/dev/null)" = running ]; then up=1; break; fi
  done
  [ $up = 1 ] || die "node not up after 600 s"
  PID=$LAUNCH; echo $PID > $R/pid   # defect 2 fix: -f execs the JVM, no pid file is written
  tr "\0" " " < /proc/$PID/cmdline | grep -q CassandraDaemon || die "PID $PID is not CassandraDaemon"
  echo "PID=$PID up after ~$((i*5)) s"
  ( while kill -0 $PID 2>/dev/null; do echo "$(date +%s) $(grep RssAnon /proc/$PID/status)"; sleep 5; done ) >> $R/rss.log 2>&1 &
  SAMP=$!; echo "SAMPLER=$SAMP"
  echo "READING C=$C baseline $(rss $PID)"
  grep -i 'Initializing row cache' logs/system.log | tee $R/rowcache-init.txt
  echo "+ [$(ts)] insert"
  tools/bin/cassandra-stress user profile=$W/blobs.yaml "ops(insert=1)" n=32768 \
    -pop seq=1..32768 -rate threads=8 -node 127.0.0.1 -port native=19145 jmx=17199 > $R/stress-insert.log 2>&1
  echo "  stress insert rc=$?"; grep -E '^(Op rate|Partition rate|Total partitions|Total errors|Total operation time)' $R/stress-insert.log
  run $NT flush o145
  sleep 30
  echo "READING C=$C post-insert $(rss $PID)"
  $NT info | grep 'Row Cache' | sed "s/^/READING C=$C post-insert /"
  for pass in 1 2; do
    echo "+ [$(ts)] read pass $pass"
    tools/bin/cassandra-stress user profile=$W/blobs.yaml "ops(read1=1)" n=65536 \
      -pop seq=1..32768 -rate threads=8 -node 127.0.0.1 -port native=19145 jmx=17199 > $R/stress-read$pass.log 2>&1
    echo "  stress read$pass rc=$?"; grep -E '^(Op rate|Partition rate|Total partitions|Total errors|Total operation time)' $R/stress-read$pass.log
    $NT info | grep 'Row Cache' | sed "s/^/READING C=$C read$pass /"
    echo "READING C=$C read$pass $(rss $PID)"
  done
  if [ "$C" = 512 ]; then
    run $NT setcachecapacity 100 64 50
    $NT info | grep 'Row Cache' | sed "s/^/READING C=$C after-shrink /"
    echo "READING C=$C after-shrink $(rss $PID)"
    echo "+ [$(ts)] read pass 3 (after shrink)"
    tools/bin/cassandra-stress user profile=$W/blobs.yaml "ops(read1=1)" n=65536 \
      -pop seq=1..32768 -rate threads=8 -node 127.0.0.1 -port native=19145 jmx=17199 > $R/stress-read3.log 2>&1
    echo "  stress read3 rc=$?"; grep -E '^(Op rate|Partition rate|Total partitions|Total errors|Total operation time)' $R/stress-read3.log
    $NT info | grep 'Row Cache' | sed "s/^/READING C=$C read3 /"
    echo "READING C=$C read3 $(rss $PID)"
  fi
  echo "READING C=$C RCM.copy count $(grep -c 'O145 RCM.copy' $R/stdout.log)"
  echo "READING C=$C RCM.alloc count $(grep -c 'O145 RCM.alloc' $R/stdout.log) bytes $(awk '/O145 RCM.alloc/{s+=$3} END{printf "%d", s}' $R/stdout.log)"
  echo "BYTEMAN-ERRORS C=$C $(grep -ciE 'byteman|rule\.|exception.*rule|failed to' $R/stdout.log)"
  grep -iE 'byteman|failed to (inject|compile)|TypeException|ParseException' $R/stdout.log | head -5
  run $NT drain
  kill $PID; for i in $(seq 1 60); do kill -0 $PID 2>/dev/null || break; sleep 2; done
  kill -0 $PID 2>/dev/null && { echo "node still alive, kill -9"; kill -9 $PID; }
  wait $LAUNCH 2>/dev/null; kill $SAMP 2>/dev/null; wait $SAMP 2>/dev/null
  cp logs/system.log $R/system.log 2>/dev/null
  echo "LEFTOVER C=$C: $(ps -eo pid,cmd | grep -E '[C]assandraDaemon|[c]assandra-stress' | wc -l)"
  du -sh $W/node
  echo "===== C=$C done $(date)"
  PID=; SAMP=
done
echo "=== cluster.sh done $(date)"
