#!/bin/bash
# o212 cluster tier (B3e as amended 2026-12-02). Runs on the node; `set -x` + the caller's redirection log every command.
set -x
RUN=/mydata/jingsong-cass-s4/o212-r2; SRC=$RUN/src; OBS=$RUN/obs; NT=$SRC/bin/nodetool; STRESS=$SRC/tools/bin/cassandra-stress
UIDN=$(id -u); CGB=/sys/fs/cgroup/user.slice/user-$UIDN.slice/user@$UIDN.service/app.slice
mkdir -p $OBS
ulimit -n 100000
ms() { date +%s%3N; }

cleanup() {
  for j in $(jobs -p); do kill $j 2>/dev/null; done
  [ -f $OBS/strace.pid ] && sudo kill -INT $(cat $OBS/strace.pid) 2>/dev/null
  for n in n1 n2; do [ -f $RUN/$n/pid ] && grep -q CassandraDaemon /proc/$(cat $RUN/$n/pid)/cmdline 2>/dev/null && kill $(cat $RUN/$n/pid); done
  sleep 15
  for n in n1 n2; do [ -f $RUN/$n/pid ] && grep -q CassandraDaemon /proc/$(cat $RUN/$n/pid)/cmdline 2>/dev/null && kill -9 $(cat $RUN/$n/pid); done
  echo "CLEANUP DONE $(ms)"
}
trap cleanup EXIT

mkconf() { # node ip jmx
  local N=$RUN/$1; mkdir -p $N/{data,commitlog,hints,saved_caches,cdc,logs}
  rm -rf $N/conf; cp -r $SRC/conf $N/conf
  sed -i -E "s#^listen_address:.*#listen_address: $2#; s#^rpc_address:.*#rpc_address: $2#; s#- seeds:.*#- seeds: \"127.0.0.1:7000\"#; s#^compaction_throughput:.*#compaction_throughput: 0MiB/s#; s#^\#? *concurrent_compactors:.*#concurrent_compactors: 1#" $N/conf/cassandra.yaml
  cat >> $N/conf/cassandra.yaml <<EOF
data_file_directories:
    - $N/data
commitlog_directory: $N/commitlog
hints_directory: $N/hints
saved_caches_directory: $N/saved_caches
cdc_raw_directory: $N/cdc
EOF
  sed -i -E "s#^JMX_PORT=.*#JMX_PORT=\"$3\"#" $N/conf/cassandra-env.sh
  grep -n '^JMX_PORT=' $N/conf/cassandra-env.sh
}
setknob() { # node trickle interval
  sed -i -E "s#^trickle_fsync:.*#trickle_fsync: $2#; s#^trickle_fsync_interval:.*#trickle_fsync_interval: $3#" $RUN/$1/conf/cassandra.yaml
  grep -nE '^(trickle_fsync|trickle_fsync_interval|listen_address|rpc_address|concurrent_compactors|compaction_throughput|auto_bootstrap|data_file_directories|commitlog_directory|hints_directory):|seeds:' $RUN/$1/conf/cassandra.yaml
}
start() { # node ip jmx unit [systemd props]
  local N=$RUN/$1; rm -f $N/pid
  systemd-run --user --scope -q -p MemorySwapMax=0 $5 --unit=$4 -- env CASSANDRA_CONF=$N/conf CASSANDRA_LOG_DIR=$N/logs MAX_HEAP_SIZE=2G HEAP_NEWSIZE=400M $SRC/bin/cassandra -p $N/pid > $N/logs/start-$4.out 2>&1
  for i in $(seq 1 150); do
    sleep 2
    if [ -f $N/pid ] && ! kill -0 $(cat $N/pid) 2>/dev/null; then echo "DAEMON DIED $1"; return 1; fi
    if $NT -p $3 statusbinary 2>/dev/null | grep -q running && $NT -p $3 status 2>/dev/null | grep -q "^UN  $2 "; then
      $NT -p $3 status; echo "STARTED $1 $(ms) pid=$(cat $N/pid) cgroup=$(cat /proc/$(cat $N/pid)/cgroup)"; return 0
    fi
  done
  echo "START TIMEOUT $1"; return 1
}
stopn() { # node jmx
  local N=$RUN/$1; [ -f $N/pid ] || return 0
  local P=$(cat $N/pid); kill -0 $P 2>/dev/null || return 0
  $NT -p $2 drain; kill $P
  for i in $(seq 1 60); do kill -0 $P 2>/dev/null || { echo "STOPPED $1 $(ms)"; return 0; }; sleep 1; done
  kill -9 $P; sleep 2
}
# 0.5 s: epoch_ms MemAvailable Cached Dirty Writeback (kB) rss_kB scope memory.current and memory.stat file/file_dirty/file_writeback (bytes)
sampS() { # out node unit
  echo "# epoch_ms MemAvailable_kB Cached_kB Dirty_kB Writeback_kB rss_kB cur file file_dirty file_writeback" > $1
  while sleep 0.5; do
    local cg=$CGB/$3.scope
    echo "$(ms) $(awk '/^(MemAvailable|Cached|Dirty|Writeback):/{printf "%s ",$2}' /proc/meminfo)rss=$(ps -o rss= -p $(cat $RUN/$2/pid) 2>/dev/null | tr -d ' ') cur=$(cat $cg/memory.current 2>/dev/null) $(awk '/^(file|file_dirty|file_writeback) /{printf "%s=%s ",$1,$2}' $cg/memory.stat 2>/dev/null)"
  done >> $1
}
sampHeap() { # out pid
  while sleep 2; do echo "$(ms) $(jcmd $2 GC.heap_info 2>/dev/null | grep -m1 -E 'heap +total')"; done > $1
}
sampH() { # out
  while sleep 1; do
    t=$(ms)
    fincore --bytes --noheadings -o RES,SIZE,FILE $RUN/n1/hints/*.hints 2>/dev/null | awk -v t=$t '{r+=$1; s+=$2; n++; printf "%s F %s %s %s\n",t,$1,$2,$3} END{printf "%s TOTAL files=%d res=%d size=%d\n",t,n,r,s}'
  done > $1
}

runS() { # R trickle interval [systemd props]
  local R=$1
  stopn n1 7199
  setknob n1 $2 $3
  start n1 127.0.0.1 7199 o212-n1-S$R "$4" || exit 1
  local PID=$(cat $RUN/n1/pid)
  grep -o 'trickle_fsync=[a-z]*; trickle_fsync_interval=[0-9A-Za-z]*' $RUN/n1/logs/system.log | tail -1 | tee $OBS/S-$R-conf.txt
  { du -sb $RUN/n1/data/keyspace1; ls -l $RUN/n1/data/keyspace1/standard1-*/; fincore --bytes $RUN/n1/data/keyspace1/standard1-*/*-Data.db; } > $OBS/S-$R-before.txt
  sampS $OBS/S-$R.txt n1 o212-n1-S$R & local S1=$!
  sampHeap $OBS/S-$R-heap.txt $PID & local S2=$!
  rm -f $OBS/strace.pid
  sudo sh -c "echo \$\$ > $OBS/strace.pid; exec strace -f -c -e trace=fdatasync,fsync $(for t in /proc/$PID/task/*; do printf -- '-p %s ' ${t##*/}; done) -o $OBS/strace-S-$R.txt" 2>$OBS/strace-S-$R.err &
  local ST=$!
  sleep 60
  echo "REWRITE_START $(ms)" | tee $OBS/S-$R-window.txt
  $NT -p 7199 upgradesstables -a -j 1 keyspace1 standard1
  echo "REWRITE_END $(ms)" | tee -a $OBS/S-$R-window.txt
  sudo kill -INT $(cat $OBS/strace.pid); wait $ST; rm -f $OBS/strace.pid
  sleep 60
  { du -sb $RUN/n1/data/keyspace1; ls -l $RUN/n1/data/keyspace1/standard1-*/; fincore --bytes $RUN/n1/data/keyspace1/standard1-*/*; } > $OBS/S-$R-after.txt
  cat $OBS/S-$R-after.txt
  if [ -n "$4" ]; then cat $CGB/o212-n1-S$R.scope/memory.max $CGB/o212-n1-S$R.scope/memory.peak $CGB/o212-n1-S$R.scope/memory.events 2>&1 | tee -a $OBS/S-$R-after.txt; fi
  kill $S1 $S2
  grep -E '^(ERROR|WARN)' $RUN/n1/logs/system.log | grep -v 'GCInspector\|JMX\|swap' | tail -5
}

runH() { # R trickle interval
  local R=$1
  stopn n1 7199
  setknob n1 $2 $3
  start n1 127.0.0.1 7199 o212-n1-H$R || exit 1
  grep -o 'trickle_fsync=[a-z]*; trickle_fsync_interval=[0-9A-Za-z]*' $RUN/n1/logs/system.log | tail -1 | tee $OBS/H-$R-conf.txt
  for i in $(seq 1 60); do $NT -p 7199 status | grep -q '^DN  127.0.0.2 ' && break; sleep 2; done
  $NT -p 7199 status
  $NT -p 7199 truncatehints; ls -l $RUN/n1/hints
  sampH $OBS/H-$R-hints.txt & local S1=$!
  sampS $OBS/H-$R.txt n1 o212-n1-H$R & local S2=$!
  echo "STRESS_START $(ms)"
  $STRESS write n=600000 cl=ONE -col 'n=FIXED(1)' 'size=FIXED(1024)' -schema 'replication(factor=2)' keyspace=hk -rate threads=32 -node 127.0.0.1 > $OBS/H-$R-stress.log 2>&1
  echo "STRESS_END $(ms) rc=$?"; grep -E 'Total partitions|Total errors|Op rate' $OBS/H-$R-stress.log | head -5
  sleep 30
  { ls -l $RUN/n1/hints; fincore --bytes $RUN/n1/hints/*.hints; } | tee $OBS/H-$R-final.txt
  kill $S1 $S2
  grep -E 'Failed trySkipCache' $RUN/n1/logs/system.log | head -3
}

# ---- Phase S ----
df -h $RUN; free -g; sysctl vm.dirty_ratio vm.dirty_background_ratio vm.dirty_expire_centisecs vm.dirty_writeback_centisecs
mkconf n1 127.0.0.1 7199
setknob n1 false 10240KiB
start n1 127.0.0.1 7199 o212-n1-load || exit 1
echo "LOAD_START $(ms)"
$STRESS write n=4000000 cl=ONE -col 'n=FIXED(1)' 'size=FIXED(1024)' -schema 'replication(factor=1)' -rate threads=64 -node 127.0.0.1 > $OBS/load-stress.log 2>&1
echo "LOAD_END $(ms) rc=$?"; grep -E 'Total partitions|Total errors|Op rate' $OBS/load-stress.log | head -5
$NT -p 7199 flush keyspace1 standard1
$NT -p 7199 compact keyspace1 standard1
$NT -p 7199 tablestats keyspace1.standard1 | tee $OBS/tablestats-after-load.txt

runS off false 10240KiB
runS 1M true 1024KiB
runS 10M true 10240KiB
runS 100M true 102400KiB
runS 2G true 2097152KiB
runS PC true 1024KiB "-p MemoryMax=4G"
$NT -p 7199 tablestats keyspace1.standard1 | tee $OBS/tablestats-end-S.txt
echo "PHASE_S_DONE $(ms)"

# ---- Phase H ----
stopn n1 7199
mkconf n2 127.0.0.2 7299
echo "auto_bootstrap: false" >> $RUN/n2/conf/cassandra.yaml   # deviation: n2 must not stream keyspace1 (RF1, ~4 GiB) on join
setknob n2 false 10240KiB
setknob n1 true 1024KiB
start n1 127.0.0.1 7199 o212-n1-Hsetup || exit 1
start n2 127.0.0.2 7299 o212-n2 || exit 1
$STRESS write n=1000 cl=ONE -col 'n=FIXED(1)' 'size=FIXED(1024)' -schema 'replication(factor=2)' keyspace=hk -rate threads=4 -node 127.0.0.1 > $OBS/H-schema-stress.log 2>&1
grep -E 'Total partitions|Total errors' $OBS/H-schema-stress.log
$NT -p 7299 stopdaemon
for i in $(seq 1 60); do $NT -p 7199 status | grep -q '^DN  127.0.0.2 ' && break; sleep 2; done
$NT -p 7199 status
runH 1M true 1024KiB
runH 256M true 262144KiB
runH 1M-off false 1024KiB
stopn n1 7199
echo "CLUSTER-DONE $(ms)"
