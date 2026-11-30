#!/bin/bash
# B3e: one knob run for order 180 on pc82.  usage: run-knob.sh <ID> "<-D props or empty>" [load]
set -u
ID=$1; PROPS=$2; LOAD=${3:-}
WORK=/mydata/jingsong-cass-s4/o180
LOG=$WORK/logs/cluster/$ID; mkdir -p $LOG
exec > >(tee -a $LOG/run.log) 2>&1
ulimit -n 100000
NT1="$WORK/n1/bin/nodetool -p 7199"; NT2="$WORK/n2/bin/nodetool -p 7299"
EXTRA="$PROPS -Dcassandra.streaming.session.parallelTransfers=1 -Dcassandra.reset_bootstrap_progress=true"
mark() { echo "MARK $1 $(date +%s%3N)" | tee -a $LOG/markers.txt; }
SAMPLER=""
stop_all() {
  set +e
  [ -f $WORK/n2.pid ] && kill -CONT $(cat $WORK/n2.pid) 2>/dev/null
  [ -n "$SAMPLER" ] && kill $SAMPLER 2>/dev/null
  PIDS=""; for i in 1 2; do [ -f $WORK/n$i.pid ] && PIDS="$PIDS $(cat $WORK/n$i.pid)"; done
  [ -n "$PIDS" ] && kill $PIDS 2>/dev/null
  for t in $(seq 1 90); do alive=0; for p in $PIDS; do kill -0 $p 2>/dev/null && alive=1; done; [ $alive = 0 ] && break; sleep 1; done
  for p in $PIDS; do kill -0 $p 2>/dev/null && { echo "force kill $p"; kill -9 $p; }; done
  pgrep -fa CassandraDaemon | cut -c1-80
  for t in $(seq 1 60); do ss -ltn | grep -qE ':(7199|7299) |127.0.0.[12]:(7000|9042) ' || break; sleep 1; done
  rm -f $WORK/n1.pid $WORK/n2.pid
  echo "remaining java: $(pgrep -c java)"; pgrep -a java | cut -c1-120
}
fail() { echo "FAIL: $*"; mark fail; stop_all; exit 1; }
set -x
date; mark start
pgrep -f CassandraDaemon >/dev/null && fail "CassandraDaemon already running"
for t in $(seq 1 60); do ss -ltn | grep -qE ':(7199|7299) |127.0.0.[12]:(7000|9042) ' || break; sleep 1; done
ss -ltn | grep -E '127.0.0.[12]:(7000|9042)|:(7199|7299) ' && fail "ports busy"
start_node() {
  local i=$1 port=$2
  wc -l < $WORK/n$i/logs/system.log 2>/dev/null > $LOG/n$i-syslog-start-line || echo 0 > $LOG/n$i-syslog-start-line
  JVM_EXTRA_OPTS="$EXTRA" MAX_HEAP_SIZE=2G HEAP_NEWSIZE=400M CASSANDRA_CONF=$WORK/n$i/conf $WORK/n$i/bin/cassandra -p $WORK/n$i.pid > $LOG/start-n$i.out 2>&1
  for t in $(seq 1 120); do
    sleep 2
    [ -f $WORK/n$i.pid ] && ! kill -0 $(cat $WORK/n$i.pid) 2>/dev/null && fail "n$i died during start"
    if $WORK/n$i/bin/nodetool -p $port status 2>/dev/null | grep -q "^UN  127.0.0.$i" && \
       [ "$($WORK/n$i/bin/nodetool -p $port statusbinary 2>/dev/null)" = running ]; then return 0; fi
  done
  fail "n$i not up"
}
start_node 1 7199; mark n1up
start_node 2 7299; mark n2up
$NT1 status
ps -eo pid,args | grep '[C]assandraDaemon' | grep -o 'Ds4[^ ]*\|parallelTransfers[^ ]*' | sort | uniq -c; ps -eo args | grep "[C]assandraDaemon" | grep -o "reset_bootstrap_progress=[a-z]*" | uniq -c
if [ "$LOAD" = load ]; then
  mark load-start
  $WORK/src/tools/bin/cassandra-stress write n=1000000 -col 'size=FIXED(1024)' 'n=FIXED(1)' -schema 'replication(factor=2)' keyspace=s4 -rate threads=32 -node 127.0.0.1 > $LOG/stress.log 2>&1 || fail "stress"
  grep -A 30 '^Results:' $LOG/stress.log | head -30
  $NT1 flush; $NT2 flush
  mark load-done
  $WORK/n1/bin/cqlsh 127.0.0.1 -e "DESCRIBE TABLE s4.standard1" | tee $LOG/schema.txt
fi
$NT1 tablestats s4.standard1 | grep -E 'SSTable count|Space used \(live\)'
$NT2 tablestats s4.standard1 | grep -E 'SSTable count|Space used \(live\)'
java -cp $WORK/hx S4JmxSampler 7199 500 $LOG/sampler.txt & SAMPLER=$!
sleep 4; mark baseline-done
$NT2 rebuild -ks s4 datacenter1 > $LOG/rebuild.out 2>&1 & RB=$!
mark rebuild-start
for t in $(seq 1 120); do
  B=$($NT1 netstats 2>/dev/null | grep -o 'Already sent [0-9]* files[^,]*, [0-9]* bytes' | grep -o '[0-9]* bytes' | grep -o '[0-9]*' | head -1)
  [ -n "$B" ] && [ "$B" -gt 0 ] && break
  kill -0 $RB 2>/dev/null || fail "rebuild ended before streaming was seen"
done
echo "bytes sent at detection: $B"; mark streaming-seen
sleep 3
N2=$(cat $WORK/n2.pid); N1=$(cat $WORK/n1.pid)
trap 'kill -CONT '$N2' 2>/dev/null' EXIT
$NT1 netstats > $LOG/netstats-before-stall.txt 2>&1
kill -STOP $N2; mark stop
sleep 4
jcmd $N1 Thread.print > $LOG/threads-t4.txt 2>&1; mark threaddump
ss -tmi '( sport = :7000 or dport = :7000 )' > $LOG/ss-t4.txt 2>&1
sleep $(awk -v a=$(cat $LOG/markers.txt | awk '/stop/{print $3}') -v b=$(date +%s%3N) 'BEGIN{d=6-(b-a)/1000; if(d<0)d=0; print d}')
kill -CONT $N2; mark cont
grep -B2 -A12 'NettyStreaming-Outbound' $LOG/threads-t4.txt | grep -E 'NettyStreaming-Outbound|java.lang.Thread.State|parkUntilFlushed|acquire|RateLimiter|at org.apache.cassandra' | head -30
wait $RB; echo "rebuild exit $?"; mark rebuild-done
cat $LOG/rebuild.out | tail -5
sleep 2
kill $SAMPLER; SAMPLER=""
tail -n +$(( $(cat $LOG/n1-syslog-start-line) + 1 )) $WORK/n1/logs/system.log | grep 'S4 stream out' > $LOG/s4-lines.txt
wc -l < $LOG/s4-lines.txt
tail -n +$(( $(cat $LOG/n1-syslog-start-line) + 1 )) $WORK/n1/logs/system.log | grep -E '^(ERROR|WARN)' | grep -v -i 'jmx\|swap\|memlock\|jemalloc\|xss\|Java 11\|LZ4' | head -20
$NT2 compact s4; mark compact-done
$NT2 tablestats s4.standard1 | grep -E 'SSTable count|Space used \(live\)'
stop_all; mark end
df -h /mydata | tail -1
