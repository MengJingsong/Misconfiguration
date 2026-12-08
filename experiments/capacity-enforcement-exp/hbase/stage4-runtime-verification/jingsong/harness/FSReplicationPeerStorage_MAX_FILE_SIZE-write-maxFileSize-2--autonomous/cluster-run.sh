#!/usr/bin/env bash
# Stage-4 cluster tier (B3e as amended, A6-A9) for FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous.
# Runs ON pc75 (standalone HBase from the run's copy of the node distribution). Usage: cluster-run.sh <AD|E|X> <harness-dir>
#   X : instrument check before the freeze (A12): one 2048-byte peer, known answer peer_config-0 = 2066 B
#   AD: B3e steps 1-8: run A (S1, S2), run B (S3, S4, +120 s), run C (update 1 -> S3), run D (restart), stop, remove data
#   E : B3e step 9 on a fresh cluster: S5, then a restart; stop; remove data
# Log: $R/c<ARM>/cluster-run.out ; readings: $R/c<ARM>/readings.txt (judged by check-cluster.py, A10)
set -uo pipefail
ARM=${1:?arm AD|E|X}; HD=${2:?harness dir}
R=/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2-run1
H=$R/hbase
A=$R/c$ARM
PORTS='22181|26000|26010|26020|26030'
mkdir -p "$A"
exec > >(tee -a "$A/cluster-run.out") 2>&1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
RD=$A/readings.txt
log() { echo "[$(date '+%T %Z')] $*"; }
log "== cluster-run $ARM start $(date '+%F %T %Z') on $(hostname -s); H=$H"
cat /mydata/s4/NODE-LOCK/owner
[ -x "$H/bin/hbase" ] || { log "no distribution $H"; exit 1; }
[ -f "$R/client/PeerSizeProbe.class" ] || { log "PeerSizeProbe not compiled (prep.sh)"; exit 1; }

# ---- B3a/B3e step 1: conf and fresh directories
rm -rf "$A/hbase" "$A/tmp" "$A/zk" "$A/logs" "$A/pids" "$A/conf"
mkdir -p "$A/hbase" "$A/tmp" "$A/zk" "$A/logs" "$A/pids"
cp -r "$H/conf" "$A/conf"
sed "s#@A@#$A#g" "$HD/hbase-site.xml" > "$A/conf/hbase-site.xml"
cat "$HD/hbase-env.append.sh" >> "$A/conf/hbase-env.sh"
export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids
cat "$A/conf/hbase-site.xml"; tail -4 "$A/conf/hbase-env.sh"
CP="$A/conf:$H/lib/*:$H/lib/client-facing-thirdparty/*"
pp() { java -Xmx1g -cp "$R/client:$CP" PeerSizeProbe "$@"; }
ppprocs() { java -Xmx2g -cp "$R/client:$CP" PeerSizeProbe procs; }
MLOG=$A/logs/hbase-$USER-master-$(hostname).log
mpid() { ps -eo pid,args | awk -v a="-Dhbase.log.dir=$A/logs" 'index($0,a) && /-Dproc_master/ {print $1}' | head -1; }
logsize() { stat -c %s "$MLOG" 2>/dev/null || echo 0; }

snap() { # label
  local L=$1 p=$A/hbase/peers pn pc mx fl du md mdf lg
  if [ -d "$p" ]; then
    pn=$(find "$p" -type f ! -name '.*.crc' -printf '%s\n' | awk '{s+=$1} END{print s+0}')
    pc=$(find "$p" -type f -name '.*.crc' -printf '%s\n' | awk '{s+=$1} END{print s+0}')
    mx=$(find "$p" -type f -name 'peer_config-*' -printf '%s\n' | sort -n | tail -1)
    fl=$(find "$p" -type f -printf '%P=%s,' | tr '\n' ',' )
    du=$(du -sb "$p" | cut -f1)
  else pn=absent; pc=absent; mx=none; fl=absent; du=absent; fi
  md=$(du -sb "$A/hbase/MasterData" 2>/dev/null | cut -f1)
  mdf=$(find "$A/hbase/MasterData" -type f -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}')
  lg=$(logsize)
  echo -e "SNAP\t$L\t$(date '+%T')\tpeersNoCrc=$pn\tpeersCrc=$pc\tmaxRotate=${mx:-none}\tduPeers=$du\tMasterDataDu=${md:-0}\tMasterDataFiles=$mdf\tmasterLog=$lg\tmasterAlive=$([ -n "$(mpid)" ] && echo yes || echo no)\tfiles=$fl" | tee -a "$RD"
}
greps() { # label offset   (counts in the master log from byte offset on)
  local lab=$1 off=${2:-0} t
  t=$(mktemp)
  tail -c +$((off + 1)) "$MLOG" > "$t" 2>/dev/null
  echo -e "GREP\t$lab\tfrom=$off\tto=$(logsize)" | tee -a "$RD"
  grep -aoE 'Data size [0-9]+ is greater than max allowed size [0-9]+' "$t" | sort | uniq -c | awk -v l="$lab" '{print "G\t" l "\tdatasize\t" $4 "\t" $NF "\t" $1}' | tee -a "$RD"
  grep -aoE '(AddPeerProcedure|UpdatePeerConfigProcedure) update peer storage for peer [0-9a-z]+ failed' "$t" | sort | uniq -c | awk -v l="$lab" '{print "G\t" l "\tstoragefail\t" $2 "\t" $(NF-1) "\t" $1}' | tee -a "$RD"
  grep -aoE 'Invalid file length [0-9]+, either less than 0 or greater then max allowed size [0-9]+' "$t" | sort | uniq -c | tr -d ',' | awk -v l="$lab" '{print "G\t" l "\tinvalidlen\t" $5 "\t" $NF "\t" $1}' | tee -a "$RD"
  grep -aoE 'Refresh peer [0-9a-z]+ for [A-Z_]+ on [^ ]+ (failed|suceeded)' "$t" | awk '{print $3, $5, $NF}' | sort | uniq -c | awk -v l="$lab" '{print "G\t" l "\trefresh\t" $2 "\t" $3 "_" $4 "\t" $1}' | tee -a "$RD"
  echo -e "G\t$lab\tprecheckfail\t-\t-\t$(grep -ac 'pre check is failed' "$t")" | tee -a "$RD"
  echo -e "G\t$lab\tlistfail\t-\t-\t$(grep -ac 'Cannot get the list of peers' "$t")" | tee -a "$RD"
  echo -e "G\t$lab\tinitialized\t-\t-\t$(grep -ac 'Master has completed initialization' "$t")" | tee -a "$RD"
  echo -e "G\t$lab\tbecomeactivefail\t-\t-\t$(grep -ac 'Failed to become active master' "$t")" | tee -a "$RD"
  echo -e "G\t$lab\toom\t-\t-\t$(grep -ac 'OutOfMemoryError' "$t")" | tee -a "$RD"
  rm -f "$t"
}
plist() { # label
  pp list > "$A/list-$1.out" 2> "$A/list-$1.err"; echo "  (list exit $?)"
  grep -E '^LISTPEER' "$A/list-$1.out" | sed "s/^/LIST\t$1\t/" | tee -a "$RD"
}
pprocs() { # label
  ppprocs > "$A/procs-$1.out" 2> "$A/procs-$1.err"; echo "  (procs exit $?)"
  grep -E '^PROC' "$A/procs-$1.out" | grep -vE 'class=(RefreshPeerProcedure|InitMetaProcedure|CreateTableProcedure|ServerCrashProcedure|TransitRegionStateProcedure|OpenRegionProcedure|CloseRegionProcedure)' \
    | sed "s/^/PROCS\t$1\t/" | tee -a "$RD"
  grep -E '^PROC\t' "$A/procs-$1.out" | awk -F'\t' '{print $4, $5}' | sort | uniq -c | sed "s/^/  procs-summary $1: /"
}
start_hb() { # label
  local i off; off=$(logsize)
  log "start-hbase.sh ($1), log offset $off"
  "$H/bin/start-hbase.sh"
  for i in $(seq 1 120); do
    tail -c +$((off + 1)) "$MLOG" 2>/dev/null | grep -aq 'Master has completed initialization' && { log "initialized after ${i}s"; echo -e "INIT\t$1\tok\t${i}s\tpid=$(mpid)" >> "$RD"; return 0; }
    tail -c +$((off + 1)) "$MLOG" 2>/dev/null | grep -aq 'Failed to become active master' && { log "FAILED to become active after ${i}s"; echo -e "INIT\t$1\tfailed\t${i}s\tpid=$(mpid)" >> "$RD"; return 1; }
    sleep 1
  done
  log "NOT initialized after 120s"; echo -e "INIT\t$1\ttimeout\t120s\tpid=$(mpid)" >> "$RD"; return 1
}
stop_hb() { # [force: skip stop-hbase.sh, for a master that never became active]
  local pid i; pid=$(mpid); log "stopping, master pid ${pid:-none} ${1:-}"
  [ -z "$pid" ] && return 0
  if [ "${1:-}" != force ]; then timeout 150 "$H/bin/stop-hbase.sh"; log "stop-hbase.sh exit $?"; fi
  for i in $(seq 1 120); do
    kill -0 "$pid" 2>/dev/null || { log "JVM $pid gone after ${i}s"; echo -e "STOP\tok\t$pid" >> "$RD"; return 0; }
    sleep 1
  done
  log "JVM $pid still alive -> hbase-daemon.sh stop master, then kill"
  timeout 60 "$H/bin/hbase-daemon.sh" stop master
  kill "$pid" 2>/dev/null; sleep 10; kill -9 "$pid" 2>/dev/null; sleep 2
  if kill -0 "$pid" 2>/dev/null; then log "STILL ALIVE $pid"; else log "killed $pid"; fi
  echo -e "STOP\tkilled\t$pid" >> "$RD"
}
call() { # mode id target   (B3c: 120 s client wait)
  log "PeerSizeProbe $1 $2 $3 120"
  pp "$1" "$2" "$3" 120 > "$A/client-$1-$2.out" 2> "$A/client-$1-$2.err"; echo "  (client exit $?)"
  grep -E '^(PAD|RESULT)' "$A/client-$1-$2.out" | sed "s/^/CLIENT\t$1-$2\t/" | tee -a "$RD"
}

: > "$RD"
if ss -ltn | grep -E ":($PORTS)\b"; then log "PORTS BUSY"; exit 1; fi
start_hb start || { stop_hb; exit 1; }
PID=$(mpid); log "master pid $PID"
echo -e "FLAGS\t$(ps -o args= -p "$PID" | tr ' ' '\n' | grep -E '^-Xm[sx]|^-XX:\+Use[A-Za-z]+GC' | sort -u | tr '\n' ' ')" | tee -a "$RD"
echo -e "MAXHEAP\t$($JAVA_HOME/bin/jinfo -flag MaxHeapSize "$PID" 2>&1)" | tee -a "$RD"
ss -ltnp 2>/dev/null | grep -E ":($PORTS)\b" | awk '{print "  listen " $4}'
snap base

if [ "$ARM" = AD ]; then
  # ---- run A (under the limit)
  call add 1 1048576;  snap A-1-post
  call add 2 16776192; snap A-2-post
  greps A 0; plist A
  # ---- run B (over the limit)
  call add 3 16778240; snap B-3-post; greps B-3-post 0
  call add 4 33554432; snap B-4-post; greps B-4-post 0
  log "sleep 120 (B3d: second sample 2 minutes later)"; sleep 120
  snap B-post120; greps B-post120 0; pprocs B; plist B
  # ---- run C (update over the limit)
  call update 1 16778240; snap C-post; greps C-post 0; pprocs C; plist C
  # ---- run D (restart persistence)
  snap D-pre
  stop_hb
  snap D-stopped
  OFF=$(logsize)
  start_hb D-restart
  log "sleep 60 (resumed procedures retry)"; sleep 60
  snap D-post; greps D-post "$OFF"; pprocs D; plist D
  stop_hb
elif [ "$ARM" = X ]; then
  # ---- instrument check before the freeze (A12): tiny known-answer peer, far below the limit
  call add x1 2048; snap X-post; greps X-post 0; plist X; pprocs X
  stop_hb
else
  # ---- run E (mismatch window, fresh cluster)
  call add 5 16777210; snap E-post; greps E-post 0; plist E; pprocs E
  stop_hb
  snap E-stopped
  OFF=$(logsize)
  if start_hb E-restart; then F=; else F=force; fi
  sleep 5
  snap E-restart; greps E-restart "$OFF"
  stop_hb $F
fi
# ---- B3e step 8 / B4: nothing left, then remove data dirs (A11)
log "== java left:"; ps -eo user,pid,comm | awk '$3=="java"'
ss -ltn | grep -E ":($PORTS)\b" || log "no HBase port listening"
find "$A/hbase/peers" -printf '%y %s %P\n' 2>/dev/null | sort -k3 > "$A/peers-final-ls.txt"
du -sb "$A/hbase" "$A/zk" "$A/tmp" "$A/logs" 2>/dev/null
rm -rf "$A/hbase" "$A/tmp" "$A/zk"
log "== cluster-run $ARM end $(date '+%F %T %Z')"
