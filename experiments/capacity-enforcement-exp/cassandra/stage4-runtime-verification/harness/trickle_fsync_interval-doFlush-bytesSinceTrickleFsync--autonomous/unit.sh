#!/bin/bash
# o212 unit tier (B2e as amended 2026-12-02). Runs on the node; every command and its output go to the log via `bash -x ... 2>&1 | tee`.
set -x
RUN=/mydata/jingsong-cass-s4/o212-r2
P=$RUN/probe
UIDN=$(id -u)
CGB=/sys/fs/cgroup/user.slice/user-$UIDN.slice/user@$UIDN.service/app.slice
CP="$P/classes:$RUN/src/build/classes/main:$RUN/src/build/lib/jars/*:$RUN/src/lib/*"
JOPT="-Xmx1g -Dcassandra.config=file://$P/cassandra.yaml -Dcassandra.storagedir=$P/storage $(grep -E '^--add' $RUN/src/conf/jvm11-server.options | tr '\n' ' ')"
unset CASSANDRA_SKIP_SYNC

# sampler: epoch Cached_kB Dirty_kB Writeback_kB [scope: file file_dirty file_writeback (bytes)]
sampler() {
  while sleep 0.2; do
    s=$CGB/$2.scope/memory.stat
    echo "$(date +%s.%N) $(awk '/^(Cached|Dirty|Writeback):/{printf "%s ",$2}' /proc/meminfo)$( [ -f $s ] && awk '/^(file|file_dirty|file_writeback) /{printf "%s ",$2}' $s)"
  done > $1
}

# step 1-2
mkdir -p $P/{src/org/apache/cassandra/hints,classes,out,storage}
cp $RUN/harness/TrickleProbe.java $P/src/org/apache/cassandra/hints/
cp $RUN/src/conf/cassandra.yaml $P/cassandra.yaml
cat >> $P/cassandra.yaml <<EOF
data_file_directories:
    - $P/storage/data
commitlog_directory: $P/storage/commitlog
hints_directory: $P/storage/hints
saved_caches_directory: $P/storage/saved_caches
cdc_raw_directory: $P/storage/cdc_raw
EOF
grep -nE '^(data_file_directories|commitlog_directory|hints_directory|saved_caches_directory|cdc_raw_directory|trickle)' $P/cassandra.yaml
javac -cp "$CP" -d $P/classes $P/src/org/apache/cassandra/hints/TrickleProbe.java || exit 1
env | grep -c CASSANDRA_SKIP_SYNC

runsw() { # R T I
  R=$1
  rm -f $P/out/*
  free -m > $P/sw-$R.txt
  sampler $P/meminfo-sw-$R.txt o212-sw-$R & SP=$!
  sleep 10
  systemd-run --user --scope -q -p MemorySwapMax=0 --unit=o212-sw-$R -- env -u CASSANDRA_SKIP_SYNC java $JOPT -cp "$CP" org.apache.cassandra.hints.TrickleProbe sw $2 $3 $P/out 1024 2>&1 | grep -vE '^[0-9:.]+ \[|^WARNING' | tee -a $P/sw-$R.txt
  fincore --bytes $P/out/probe-sw.db | tee -a $P/sw-$R.txt
  ls -l $P/out/probe-sw.db | tee -a $P/sw-$R.txt
  sleep 3
  kill $SP
  if [ "$R" = 1M ]; then   # B2e step 6 (amended): positive control on the file sw-1M wrote
    echo "PC before dd: $(fincore --bytes --noheadings -o RES,SIZE $P/out/probe-sw.db)" | tee -a $P/sw-$R.txt
    dd if=$P/out/probe-sw.db iflag=nocache count=0 status=none
    echo "PC after dd:  $(fincore --bytes --noheadings -o RES,SIZE $P/out/probe-sw.db)" | tee -a $P/sw-$R.txt
  fi
  rm -f $P/out/*
}

runsw off false 10240
runsw 1M true 1024
runsw 10M true 10240
runsw 100M true 102400
runsw 2G true 2097152
runsw 4G true 4194304

# B2h: separate, unmeasured sw-1M run under strace
rm -f $P/out/*
strace -f -c -e trace=fdatasync,fsync -o $P/strace-sw-1M.txt java $JOPT -cp "$CP" org.apache.cassandra.hints.TrickleProbe sw true 1024 $P/out 1024 2>&1 | grep '^\(CONF\|SW\)'
cat $P/strace-sw-1M.txt
rm -f $P/out/*

runh() { # R T I
  rm -f $P/out/*
  free -m > $P/h-$1.txt
  systemd-run --user --scope -q -p MemorySwapMax=0 --unit=o212-h-$1 -- env -u CASSANDRA_SKIP_SYNC java $JOPT -cp "$CP" org.apache.cassandra.hints.TrickleProbe hints $2 $3 $P/out 120 2>&1 | grep -vE '^[0-9:.]+ \[|^WARNING' | tee -a $P/h-$1.txt
  ls -l $P/out | tee -a $P/h-$1.txt
  rm -f $P/out/*
}
runh 1M true 1024
runh 1M-off false 1024
runh 10M true 10240
runh 100M true 102400
runh 256M true 262144
echo UNIT-DONE
