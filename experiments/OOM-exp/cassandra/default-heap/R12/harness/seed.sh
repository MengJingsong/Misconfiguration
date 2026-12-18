#!/usr/bin/env bash
# R12 SEED: start the base tree empty at 2 GiB, create schema, load k=1/2/3, flush, compact, drain, stop, tar data.
set -u
W=/mydata/jingsong-oom/a11-R12; H=$W/harness; T=$W/cassandra; R=$W/runs/SEED  # A11: paths
mkdir -p $R; exec > $R/driver.txt 2>&1
log(){ echo "$(date +%FT%T) $*"; }
if pgrep -u $USER -f '[C]assandraDaemon' >/dev/null; then log "ABORT: a CassandraDaemon runs"; exit 1; fi
rm -rf $T/data $T/logs
( ulimit -n 100000; cd $T; MAX_HEAP_SIZE=2G CASSANDRA_HEAPDUMP_DIR=$R exec systemd-run --user --scope -p MemorySwapMax=0 \
    --unit=a11r12-SEED -- bin/cassandra -f > $R/stdout.txt 2>&1 < /dev/null ) &
PID=
for i in $(seq 1 150); do sleep 2; [ -z "$PID" ] && PID=$(pgrep -u $USER -f CassandraDaemon | head -1)
  grep -q "Starting listening for CQL clients" $R/stdout.txt 2>/dev/null && break; done
log "daemon pid $PID up"
python3 -I $H/client.py --ddl; sleep 2
python3 -I $H/client.py --load --conns 8
$T/bin/nodetool flush r12; log flushed
$T/bin/nodetool compact r12; log compacted
$T/bin/nodetool tablestats r12.t | head -30
ls -l $T/data/data/r12/t-*/
$T/bin/nodetool drain; log drained
kill $PID; for i in $(seq 1 60); do kill -0 $PID 2>/dev/null || break; sleep 1; done; kill -0 $PID 2>/dev/null && kill -9 $PID
cp $T/logs/system.log $R/
rm -rf $T/logs
tar -C $T -cf $W/seed/data.tar data && ls -l $W/seed/data.tar
rm -rf $T/data
log "SEED done"
