#!/bin/bash
# Stage-4 cluster tier (B3e, with audit amendments A2-A6) for
# data_disk_usage_percentage_fail_threshold-compare-value--autonomous, order 158.
# Usage: run-cluster.sh [RUN ...]   (default: C50 C80 C50-fast CDIS CALLOW, the B3b order)
# Every command is traced (set -x); the caller wraps it in `script`.
set -uo pipefail
set -x
W=/mydata/jingsong-cass-s4/o158
cd $W/src
NT="bin/nodetool -p 17159"
RUNS=("$@"); [ ${#RUNS[@]} -eq 0 ] && RUNS=(C50 C80 C50-fast CDIS CALLOW)

die() { echo "DRIVER-STOP: $*"; exit 1; }

stop_node() {
  local p; p=$(cat $W/node.pid 2>/dev/null || true)
  if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then
    $NT stopdaemon >/dev/null 2>&1 || kill "$p"
    for i in $(seq 1 60); do kill -0 "$p" 2>/dev/null || break; sleep 2; done
    kill -0 "$p" 2>/dev/null && kill -9 "$p"
  fi
  local s; s=$(cat $W/sampler.pid 2>/dev/null || true)
  [ -n "$s" ] && kill "$s" 2>/dev/null
  pkill -u "$USER" -f 'org.apache.cassandra.stress' 2>/dev/null
  sleep 2
  rm -f $W/node.pid $W/sampler.pid
  echo "LEFT-DAEMON: $(ps -eo user,pid,cmd | grep '[C]assandraDaemon' | wc -l)  LEFT-STRESS: $(ps -eo cmd | grep '[c]assandra.stress' | wc -l)"
}
cleanup() { stop_node; mountpoint -q $W/src/data && sudo umount $W/src/data; echo "CLEANUP-DONE $(date +%s)"; }
trap cleanup EXIT

# ---- one-time setup: B3a configuration edits (verbatim) ----
if [ ! -f conf/cassandra.yaml.tmpl ]; then
  sed -i -e 's/^authenticator: AllowAllAuthenticator/authenticator: PasswordAuthenticator/' \
         -e 's/^native_transport_port: 9042/native_transport_port: 19158/' \
         -e 's/^storage_port: 7000/storage_port: 17158/' \
         -e 's/seeds: "127.0.0.1:7000"/seeds: "127.0.0.1:17158"/' \
         -e 's/^# data_disk_usage_max_disk_size:$/data_disk_usage_max_disk_size: 2048MiB/' \
         -e 's/^# data_disk_usage_percentage_warn_threshold: -1/data_disk_usage_percentage_warn_threshold: WARN_PH/' \
         -e 's/^# data_disk_usage_percentage_fail_threshold: -1/data_disk_usage_percentage_fail_threshold: FAIL_PH/' conf/cassandra.yaml
  sed -i 's/^JMX_PORT="7199"/JMX_PORT="17159"/' conf/cassandra-env.sh
  cp conf/cassandra.yaml conf/cassandra.yaml.tmpl
fi
n=$(grep -cE '^authenticator: PasswordAuthenticator|^native_transport_port: 19158|^storage_port: 17158|seeds: "127.0.0.1:17158"|^data_disk_usage_max_disk_size: 2048MiB|^data_disk_usage_percentage_warn_threshold: WARN_PH|^data_disk_usage_percentage_fail_threshold: FAIL_PH' conf/cassandra.yaml.tmpl)
[ "$n" = 7 ] || die "yaml template has $n of 7 edited lines"
grep -q '^JMX_PORT="17159"' conf/cassandra-env.sh || die "JMX port edit missing"
# A2: the separately sized volume for node data
[ -f $W/vol.img ] || truncate -s 10G $W/vol.img
mkdir -p $W/src/data
python3 -c "v='a'*65536; [print(f\"INSERT INTO cap.t (k,v) VALUES ({i},'{v}') IF NOT EXISTS;\") for i in range(200)]" > $W/lwt.cql

S_CMD="tools/bin/cassandra-stress write cl=ONE"   # D2: n=<count> goes right after this
S_OPTS="-col n=FIXED(1) size=FIXED(1024) -schema replication(strategy=SimpleStrategy,factor=1) -mode native cql3"
S_TAIL="-node 127.0.0.1 -port native=19158 jmx=17159"

for RUN in "${RUNS[@]}"; do
  case $RUN in
    C50)      WARN=40; FAIL=50; INT=;     AUTH=Password ;;
    C80)      WARN=70; FAIL=80; INT=;     AUTH=Password ;;
    C50-fast) WARN=40; FAIL=50; INT=1000; AUTH=Password ;;
    CDIS)     WARN=-1; FAIL=-1; INT=;     AUTH=Password ;;
    CALLOW)   WARN=40; FAIL=50; INT=;     AUTH=AllowAll ;;
    *) die "unknown run $RUN" ;;
  esac
  echo "=== RUN $RUN warn=$WARN fail=$FAIL interval=${INT:-30000(default)} auth=$AUTH start $(date +%s) ==="
  # step 1
  ps -eo user,cmd | grep "^$USER .*[C]assandraDaemon" && die "a CassandraDaemon of ours is running"
  mountpoint -q $W/src/data && sudo umount $W/src/data
  rm -rf $W/src/logs
  mkfs.ext4 -q -F $W/vol.img || die mkfs
  sudo mount -o loop $W/vol.img $W/src/data || die mount
  sudo chown "$USER" $W/src/data
  df -B1 $W/src/data
  sed -e "s/WARN_PH/$WARN/" -e "s/FAIL_PH/$FAIL/" conf/cassandra.yaml.tmpl > conf/cassandra.yaml
  [ $AUTH = AllowAll ] && sed -i 's/^authenticator: PasswordAuthenticator/authenticator: AllowAllAuthenticator/' conf/cassandra.yaml
  grep -nE '^authenticator:|^data_disk_usage_|^native_transport_port:|^storage_port:|seeds:' conf/cassandra.yaml
  # step 2 (A3, A4)
  ulimit -n 100000
  rm -f $W/cassandra.pid
  if [ -n "$INT" ]; then
    MAX_HEAP_SIZE=2G JVM_EXTRA_OPTS="-Dcassandra.disk_usage.monitor_interval_ms=$INT" bin/cassandra -p $W/cassandra.pid > $W/start-$RUN.out 2>&1
  else
    MAX_HEAP_SIZE=2G bin/cassandra -p $W/cassandra.pid > $W/start-$RUN.out 2>&1
  fi
  for i in $(seq 1 60); do [ -s $W/cassandra.pid ] && break; sleep 1; done
  cp $W/cassandra.pid $W/node.pid || die "no pidfile"
  ok=0
  for i in $(seq 1 90); do
    kill -0 "$(cat $W/node.pid)" 2>/dev/null || die "daemon died during start"
    if $NT status 2>/dev/null | grep -q '^UN' && [ "$($NT statusbinary 2>/dev/null)" = running ]; then ok=1; break; fi
    sleep 2
  done
  [ $ok = 1 ] || die "node not up"
  echo "NODE-UP $(date +%s) pid $(cat $W/node.pid)"
  ps -o args= -p "$(cat $W/node.pid)" | tr ' ' '\n' | grep -E '^-Xmx|monitor_interval|^-XX:\+UseG1GC'
  # step 3 (A5)
  if [ $AUTH = Password ]; then CQL="bin/cqlsh 127.0.0.1 19158 -u cassandra -p cassandra"; SAUTH="user=stress password=stress"
  else CQL="bin/cqlsh 127.0.0.1 19158"; SAUTH=""; fi
  ok=0; for i in $(seq 1 30); do $CQL -e "SELECT now() FROM system.local" >/dev/null 2>&1 && { ok=1; break; }; sleep 3; done
  [ $ok = 1 ] || die "cqlsh login failed"
  if [ $AUTH = Password ]; then
    $CQL -e "CREATE ROLE stress WITH PASSWORD='stress' AND LOGIN=true AND SUPERUSER=false;" || die "create role"
  fi
  $CQL -e "CREATE KEYSPACE cap WITH replication={'class':'SimpleStrategy','replication_factor':1};
           CREATE TABLE cap.t (k int PRIMARY KEY, v text) WITH compression={'enabled':'false'};" || die "create cap"
  # step 4
  S_O="$S_OPTS $SAUTH $S_TAIL"
  $S_CMD n=1000 $S_O -rate threads=1 > $W/stress-schema-$RUN.out 2>&1 || { tail -20 $W/stress-schema-$RUN.out; die "schema stress"; }
  grep -E 'Total errors|Total partitions' $W/stress-schema-$RUN.out
  $NT disableautocompaction keyspace1 standard1 && $NT flush || die "disableautocompaction/flush"
  # step 5: sampler (pid recorded so the driver can stop it)
  ( while kill -0 $(cat $W/node.pid) 2>/dev/null; do echo "$(date +%s),$(du -sb $W/src/data/data|cut -f1),$($NT tablestats keyspace1.standard1 | awk '/Memtable data size/{s+=$NF} END{print s}'),$($NT gossipinfo | grep -o 'DISK_USAGE:[^ ]*')"; sleep 5; done >> $W/samples-$RUN.csv ) &
  echo $! > $W/sampler.pid
  # step 6: main load
  echo "STRESS-START $(date +%s)"
  $S_CMD n=2600000 $S_O -rate threads=16 throttle=4000/s -errors ignore retries=0 -log interval=5s file=$W/stress-$RUN.log > $W/stress-$RUN.out 2> $W/stress-$RUN.err
  echo "STRESS-END $(date +%s) rc=$?"
  # step 7
  echo "GOSSIP-AFTER-STRESS $($NT gossipinfo | grep -o 'DISK_USAGE:[^ ]*')"
  case $RUN in
    C50|C80|C50-fast)
      bin/cqlsh 127.0.0.1 19158 -u stress -p stress -f $W/lwt.cql > $W/lwt-$RUN.out 2>&1; echo "lwt rc=$?"
      echo "LWT applied True: $(grep -c True $W/lwt-$RUN.out)  False: $(grep -c False $W/lwt-$RUN.out)"
      bin/cqlsh 127.0.0.1 19158 -u stress -p stress -e "INSERT INTO cap.t (k,v) VALUES (100001,'x');" > $W/plain-user-$RUN.out 2>&1; echo "plain user rc=$?"; cat $W/plain-user-$RUN.out
      $CQL -e "INSERT INTO cap.t (k,v) VALUES (100002,'x');" > $W/plain-super-$RUN.out 2>&1; echo "plain super rc=$?"; cat $W/plain-super-$RUN.out
      $CQL -e "SELECT count(*) FROM cap.t;" ;;
    CALLOW)
      $CQL -e "INSERT INTO cap.t (k,v) VALUES (100001,'x');" > $W/plain-anon-$RUN.out 2>&1; echo "plain anon rc=$?"; cat $W/plain-anon-$RUN.out ;;
  esac
  # step 8
  $NT flush; sleep 10
  echo "FINAL-DU data/data $(du -sb $W/src/data/data | cut -f1)  data/data/cap $(du -sb $W/src/data/data/cap | cut -f1)  data/data/keyspace1 $(du -sb $W/src/data/data/keyspace1 | cut -f1)"
  df -B1 $W/src/data
  # readings extracts (bulk stderr is counted, not kept)
  echo "STDERR-GREP-COUNT $(grep -c 'disk usage exceeds failure threshold' $W/stress-$RUN.err)  STDERR-LINES $(wc -l < $W/stress-$RUN.err)"
  head -4 $W/stress-$RUN.err > $W/stress-$RUN.err.head
  grep -E 'Total errors|Total partitions|Op rate|Row rate|Total operation time' $W/stress-$RUN.out $W/stress-$RUN.log | sort -u
  grep -E '^(ERROR|WARN).*Guardrail' $W/src/logs/system.log | head -5
  cp $W/src/logs/system.log $W/system-$RUN.log 2>/dev/null
  # step 9
  stop_node
  echo "=== RUN $RUN end $(date +%s) ==="
done
echo CLUSTER-DONE
