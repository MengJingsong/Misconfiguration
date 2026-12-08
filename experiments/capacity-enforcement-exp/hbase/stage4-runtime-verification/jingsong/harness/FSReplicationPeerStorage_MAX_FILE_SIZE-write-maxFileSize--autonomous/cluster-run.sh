#!/usr/bin/env bash
# Stage-4 cluster tier (B3e as amended, A6-A9) for FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.
# Runs ON pc75. Usage: cluster-run.sh <arm: c16|c4> <harness-dir>
#   c16: the shipped constant (16 MiB), cases p1 p2 p4 p5 then the gap case p3, then the restart step (B3e 5)
#   c4 : distribution with the constant patched to 4 MiB (A6), cases q1 q2 q4 q5
# Log: $R/<arm>/cluster-run.out ; readings: $R/<arm>/readings.txt
set -uo pipefail
ARM=${1:?arm}; HD=${2:?harness dir}
R=/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-run1
A=$R/$ARM
if [ "$ARM" = c16 ]; then H=$R/hbase; else H=$R/hbase4m; fi
mkdir -p "$A"
exec > >(tee -a "$A/cluster-run.out") 2>&1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
ROOT=$A/data/hbase
RD=$A/readings.txt
ZKPORT=2181
log() { echo "[$(date '+%T')] $*"; }
log "== cluster-run $ARM start $(date '+%F %T %Z') on $(hostname -s); H=$H"
cat /mydata/s4/NODE-LOCK/owner
[ -d "$H" ] || { log "no distribution $H"; exit 1; }
md5sum "$H/lib/hbase-replication-2.6.7.jar"
javap -c -p -classpath "$H/lib/hbase-replication-2.6.7.jar" org.apache.hadoop.hbase.replication.FSReplicationPeerStorage \
  | grep -E 'ldc2_w.*long (4194304|16777216)l' | sort | uniq -c

# ---- conf (A6): copy of the distribution's conf + the B3a site file and env lines
rm -rf "$A/data" "$A/logs" "$A/pids" "$A/conf" "$A/client"
mkdir -p "$A/data" "$A/logs" "$A/pids" "$A/client"
cp -r "$H/conf" "$A/conf"
sed "s#@A@#$A#g" "$HD/hbase-site.xml" > "$A/conf/hbase-site.xml"
cat "$HD/hbase-env.append.sh" >> "$A/conf/hbase-env.sh"
export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids
cat "$A/conf/hbase-site.xml"; tail -6 "$A/conf/hbase-env.sh"
CP="$A/conf:$H/lib/*:$H/lib/client-facing-thirdparty/*"
cp "$HD/PeerPad.java" "$A/client/"
javac -nowarn -cp "$CP" -d "$A/client" "$A/client/PeerPad.java" 2>&1 | grep -v '^Note:' ; ls "$A/client"
pp() { java -Xmx1g -cp "$A/client:$CP" PeerPad "$@"; }

MLOG() { ls "$A/logs/"hbase-*-master-*.log 2>/dev/null | head -1; }
fsum() { find "$@" -type f -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}'; }
snap() { # label
  local L=$1 p=$ROOT/peers
  local pn pc rl mx np md ow ar lg
  if [ -d "$p" ]; then
    pn=$(find "$p" -type f ! -name '.*.crc' -printf '%s\n' | awk '{s+=$1} END{print s+0}')
    pc=$(find "$p" -type f -name '.*.crc' -printf '%s\n' | awk '{s+=$1} END{print s+0}')
    rl=$(find "$p" -type f ! -name '.*.crc' -printf '%P=%s,' | tr -d '\n')
    mx=$(find "$p" -type f -name 'peer_config-*' ! -name '.*' -printf '%s\n' | sort -n | tail -1)
  else pn=absent; pc=absent; rl=absent; mx=none; fi
  np=$(find "$ROOT" -type f ! -path "$p/*" -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}')
  md=$(fsum "$ROOT/MasterData"); ow=$(fsum "$ROOT/oldWALs"); ar=$(fsum "$ROOT/archive")
  lg=$(stat -c %s "$(MLOG)" 2>/dev/null || echo 0)
  echo -e "SNAP\t$L\t$(date '+%T')\tpeersNoCrc=$pn\tpeersCrc=$pc\tmaxRotate=${mx:-none}\tnonPeerRoot=$np\tMasterData=$md\toldWALs=$ow\tarchive=$ar\tmasterLog=$lg\tfiles=$rl" | tee -a "$RD"
  [ -d "$p" ] && find "$p" -printf '%y %s %P\n' | sort -k3 >> "$A/peers-ls.txt" && echo "-- after $L" >> "$A/peers-ls.txt"
}
greps() { # label
  local f; f=$(MLOG)
  echo -e "GREP\t$1\t$(date '+%T')" | tee -a "$RD"
  grep -aoE 'Data size [0-9]+ is greater than max allowed size [0-9]+' "$f" | sort | uniq -c | sed 's/^/  /' | tee -a "$RD"
  grep -aoE 'AddPeerProcedure update peer storage for peer [a-z0-9]+ failed, sleep [0-9]+ secs' "$f" \
    | sed -E 's/, sleep ([0-9]+) secs/ sleep=\1/' | awk '{print $NF, $(NF-2)}' | sort | uniq -c | sed 's/^/  /' | tee -a "$RD"
  grep -aoE 'Invalid file length [0-9]+, either less than 0 or greater then max allowed size [0-9]+' "$f" | sort | uniq -c | sed 's/^/  /' | tee -a "$RD"
  grep -aoE 'Refresh peer [a-z0-9]+ for [A-Z_]+ on [^ ]+ (failed|suceeded)' "$f" | awk '{print $3,$5,$NF}' | sort | uniq -c | sed 's/^/  /' | tee -a "$RD"
  grep -aoE 'Cannot get the list of peers|Error getting configuration for peer with id=[a-z0-9]+' "$f" | sort | uniq -c | sed 's/^/  /' | tee -a "$RD"
}
master_pid() { cat "$A/pids/"hbase-*-master.pid 2>/dev/null; }
start_hb() {
  "$H/bin/start-hbase.sh"
  local i
  for i in $(seq 1 120); do
    grep -aq 'Master has completed initialization' "$(MLOG)" 2>/dev/null && { log "initialized after ${i}s"; return 0; }
    sleep 1
  done
  log "NOT initialized after 120s"; return 1
}
stop_hb() {
  local pid; pid=$(master_pid); log "stopping, master pid ${pid:-none}"
  timeout 150 "$H/bin/stop-hbase.sh"
  local i
  for i in $(seq 1 120); do
    [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null || { log "JVM gone after ${i}s"; return 0; }
    sleep 1
  done
  log "JVM $pid still alive -> hbase-daemon.sh stop master, then kill"
  timeout 60 "$H/bin/hbase-daemon.sh" stop master
  kill "$pid" 2>/dev/null; sleep 10; kill -9 "$pid" 2>/dev/null; sleep 2
  kill -0 "$pid" 2>/dev/null && log "STILL ALIVE $pid" || log "killed $pid"
}
addcase() { # peer L wait60(yes/no)
  local id=$1 L=$2
  snap "$id-pre"
  log "PeerPad add $id $L 60 $ZKPORT"
  pp add "$id" "$L" 60 "$ZKPORT" > "$A/client-$id.out" 2> "$A/client-$id.err"
  grep -E '^(PAD|RESULT)' "$A/client-$id.out" | tee -a "$RD"
  snap "$id-post"
  if [ "$3" = yes ]; then sleep 60; snap "$id-post60"; fi
  greps "$id"
  pp list > "$A/list-$id.out" 2> "$A/list-$id.err"; sed 's/^/  /' "$A/list-$id.out" | tee -a "$RD"
}

# ---- B3e step 1: fresh start
: > "$RD"
start_hb || { stop_hb; exit 1; }
PID=$(master_pid); log "master pid $PID"
ps -o args= -p "$PID" | grep -oE -- '-Xmx[^ ]+|-XX:\+Use[A-Za-z]+GC' | sort -u | tr '\n' ' ' | sed 's/^/HMASTER-FLAGS /' | tee -a "$RD"; echo
ss -ltnp 2>/dev/null | grep -E ":($ZKPORT|16000|16010|16020|16030)\b" | awk '{print $4}' | sed 's/^/  listen /'
pp list > "$A/list-start.out" 2> "$A/list-start.err"; sed 's/^/  /' "$A/list-start.out" | tee -a "$RD"
snap base

if [ "$ARM" = c16 ]; then
  addcase p1 8388608 no
  addcase p2 16777204 no
  addcase p4 16777217 yes
  addcase p5 33554432 yes
  addcase p3 16777216 no          # gap case last (B3e step 4)
  sleep 20; snap p3-post20; greps p3-post20
  # ---- B3e step 5: restart with the gap file on disk
  stop_hb
  snap restart-pre
  log "restart"
  cp "$(MLOG)" "$A/master-before-restart.log.copy" 2>/dev/null
  : > "$(MLOG)"   # truncate so the greps below see only the restart (copy kept)
  "$H/bin/start-hbase.sh"
  sleep 120
  RPID=$(master_pid); log "after 120 s: master pid ${RPID:-none}, alive=$(kill -0 "${RPID:-0}" 2>/dev/null && echo yes || echo no)"
  echo -e "RESTART\tinitialized=$(grep -ac 'Master has completed initialization' "$(MLOG)")\tabort=$(grep -acE 'ABORTING master|Master server abort|Failed to become active master|Unhandled exception' "$(MLOG)")" | tee -a "$RD"
  greps restart
  grep -anE 'Cannot get the list of peers|ABORTING|Failed to become active master|Unhandled exception' "$(MLOG)" | cut -c1-400 | head -20 | tee -a "$RD"
  snap restart-post
  stop_hb
else
  addcase q1 2097152 no
  addcase q2 4194292 no
  addcase q4 4194305 yes
  addcase q5 8388608 yes
  stop_hb
fi
log "== java left:"; ps -eo user,pid,comm | awk '$3=="java"'
ss -ltn | grep -E ":($ZKPORT|16000|16010|16020|16030)\b" || log "no HBase port listening"
log "== cluster-run $ARM end $(date '+%F %T %Z')"
