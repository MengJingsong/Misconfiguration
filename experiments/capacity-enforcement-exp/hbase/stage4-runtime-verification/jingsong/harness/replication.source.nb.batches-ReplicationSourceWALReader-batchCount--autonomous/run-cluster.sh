#!/usr/bin/env bash
# Cluster tier (B3 as amended A4-A6, 2026-12-10) on pc82, queue order 105.
# Two standalone HBase 2.6.7 instances from one distribution copy (A = measured source, B = sink/peer), each one JVM
# (HMaster + RS + ZK) started with hbase-daemon.sh; local FS; FSHLog WAL. Stall: table absent on B.
# Instruments: A RS /jmx gauge (gauge-poll.py, 1 s), measure-lib (live-heap class histogram, wait-log, wait-exit, leftovers),
# JDK 8 jstack, A's RS log (reader init line, quota WARN, DEBUG batch lines).
# On the node: setsid -f bash "$R/harness/run-cluster.sh" <instcheck|run> > "$R/logs/run-cluster-<mode>.out" 2>&1
set -uo pipefail
MODE=${1:-run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME HBASE_HOME HBASE_CONF_DIR
R="/mydata/jingsong-s4-hbase/replication.source.nb.batches-ReplicationSourceWALReader-batchCount-run1"
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
H="$R/hbase"
OUTD="$R/cluster/$MODE"
PORTS='2281,2282,16200,16210,16220,16230,16300,16310,16320,16330'
CLASSES='org.apache.hadoop.hbase.wal.WAL$Entry,org.apache.hadoop.hbase.KeyValue,org.apache.hadoop.hbase.replication.regionserver.WALEntryBatch,[B'
JSTACK=/usr/lib/jvm/java-8-openjdk-amd64/bin/jstack
POLLER=""
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC') / $(date +%s)] $*"; }
rd() { echo "$*" >> "$RD"; log "READ $*"; }

# ---------------------------------------------------------------- per-cluster environment
env_for() { # $1 = a|b
  local c=$1
  export HBASE_CONF_DIR="$R/$c/conf" HBASE_LOG_DIR="$R/$c/logs" HBASE_PID_DIR="$R/$c/pids" HBASE_IDENT_STRING="$USER-$c"
}
shell_on() { # $1 = a|b ; stdin = commands
  ( env_for "$1"; export HBASE_HEAPSIZE=1g HBASE_LOG_DIR="$R/logs/client"; unset HBASE_OPTS
    "$H/bin/hbase" --config "$R/$1/conf" shell -n 2>&1 )
}
master_pid() { cat "$R/$1/pids/hbase-$USER-$1-master.pid" 2>/dev/null; }
start_cluster() { # $1 = a|b ; $2 = heap ; $3 = gc log tag
  ( env_for "$1"; export HBASE_HEAPSIZE="$2"
    export HBASE_OPTS="-XX:+UseG1GC -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$R/$1/logs/gc-$3.log"
    "$H/bin/hbase-daemon.sh" --config "$R/$1/conf" start master 2>&1 | tail -2 )
  local mlog="$R/$1/logs/hbase-$USER-$1-master-$(hostname).log"
  python3 -I "$LIB/jvm.py" wait-log "$mlog" 'Master has completed initialization' --timeout 180 > /dev/null || return 1
  log "cluster $1 up, pid $(master_pid "$1")"
}
stop_cluster() { # $1 = a|b
  local p; p=$(master_pid "$1")
  [ -z "$p" ] && return 0
  ( env_for "$1"; timeout 150 "$H/bin/hbase-daemon.sh" --config "$R/$1/conf" stop master 2>&1 | tail -1 )
  python3 -I "$LIB/jvm.py" wait-exit "$p" --timeout 150 > /dev/null 2>&1 || { log "kill -9 $1 master $p"; kill -9 "$p" 2>/dev/null; }
  log "cluster $1 stopped (pid $p)"
}
stop_poller() {
  [ -n "$POLLER" ] && { kill "$POLLER" 2>/dev/null; wait "$POLLER" 2>/dev/null; POLLER=""; }
  for p in $(ps -eo pid,args | awk '/[J]mxAttach|[g]auge-poll.py poll/{print $1}'); do kill "$p" 2>/dev/null; done
}
teardown() {
  log "teardown"
  stop_poller
  for p in $(ps -eo pid,args | awk '/[P]erformanceEvaluation/{print $1}'); do kill -9 "$p" 2>/dev/null; done
  stop_cluster a; stop_cluster b
  for p in $(ps -eo pid,args | awk '/[o]rg.apache.hadoop.hbase.master.HMaster/{print $1}'); do log "kill -9 leftover $p"; kill -9 "$p"; done
  sleep 2
  log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
  python3 -I "$LIB/jvm.py" leftovers --ports "$PORTS" --ignore 'jingsong-oom-hbase/B3/batch[.]log|^sleep 10' > "$OUTD/leftovers.json" 2>&1; log "leftovers exit $? ($(tr -d '\n ' < "$OUTD/leftovers.json" | cut -c1-200))"
}
die() { log "FATAL $*"; teardown; exit 1; }

write_site() { # $1 = a|b ; $2 = quota bytes or "" (absent)
  local c=$1 zk mp
  if [ "$c" = a ]; then zk=2281; mp=162; else zk=2282; mp=163; fi
  rm -rf "${R:?}/$c/conf"; cp -r "$H/conf" "$R/$c/conf"
  python3 -I - "$R/$c/conf/hbase-site.xml" "$R/$c" "$zk" "$mp" "$c" "$2" <<'PY'
import sys
f, D, zk, mp, c, quota = sys.argv[1:7]
props = [("hbase.cluster.distributed", "false"), ("hbase.rootdir", "file://%s/root" % D),
         ("hbase.tmp.dir", "%s/tmp" % D), ("hbase.zookeeper.quorum", "localhost"),
         ("hbase.zookeeper.property.clientPort", zk), ("hbase.zookeeper.property.dataDir", "%s/zk" % D),
         ("hbase.master.port", mp + "00"), ("hbase.master.info.port", mp + "10"),
         ("hbase.regionserver.port", mp + "20"), ("hbase.regionserver.info.port", mp + "30"),
         ("hbase.unsafe.stream.capability.enforce", "false"), ("hbase.wal.provider", "filesystem")]
if c == "a":
    props += [("hbase.regionserver.hlog.blocksize", "1073741824"), ("hbase.hstore.compactionThreshold", "100")]
    if quota:
        props.append(("replication.total.buffer.quota", quota))
body = "".join("  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n" % p for p in props)
open(f, "w").write('<?xml version="1.0"?>\n<configuration>\n%s</configuration>\n' % body)
PY
  if [ "$c" = a ]; then
    cat >> "$R/$c/conf/log4j2.properties" <<'EOF'

logger.NbbReader.name = org.apache.hadoop.hbase.replication.regionserver.ReplicationSourceWALReader
logger.NbbReader.level = DEBUG
logger.NbbShipper.name = org.apache.hadoop.hbase.replication.regionserver.ReplicationSourceShipper
logger.NbbShipper.level = DEBUG
EOF
  fi
}

gauge() { python3 -I "$R/harness/gauge-poll.py" once; }   # A5: RS /jmx servlet, not attach (see gauge-poll.py)
# wait until the last W samples of the poll TSV are equal, numeric and (want=pos) > 0 or (want=zero) == 0
wait_stable() { # $1 tsv $2 W $3 pos|zero $4 timeout-s
  local t0; t0=$(date +%s)
  while :; do
    if python3 -I - "$1" "$2" "$3" <<'PY'
import sys
f, w, want = sys.argv[1], int(sys.argv[2]), sys.argv[3]
vals = [l.rstrip("\n").split("\t")[-1] for l in open(f) if l.strip()][1:]
last = vals[-w:]
ok = len(last) == w and all(v == last[0] for v in last) and last[0] not in ("NA", "")
if ok:
    x = float(last[0]); ok = (x > 0) if want == "pos" else (x == 0)
sys.exit(0 if ok else 1)
PY
    then return 0; fi
    [ $(( $(date +%s) - t0 )) -ge "$4" ] && return 1
    sleep 2
  done
}

run_one() { # $1 name  $2 N ("" = no peer CONFIG)  $3 C bytes ("" = none)  $4 quota ("" = key absent)  $5 rows
  local RUN=$1 N=$2 CAP=$3 Q=$4 ROWS=$5
  RD="$OUTD/$RUN.readings.txt"; : > "$RD"
  local ALOG="$R/a/logs/hbase-$USER-a-master-$(hostname).log"
  log "===== run $RUN: N=${N:-default} C=${CAP:-default} quota=${Q:-absent} rows=$ROWS"
  rd "RUN name=$RUN n=${N:-default} c=${CAP:-default} quota=${Q:-absent} rows=$ROWS"
  # 1 clean start of A
  rm -rf "${R:?}/a/root" "${R:?}/a/tmp" "${R:?}/a/zk" "${R:?}/a/logs" "${R:?}/a/pids"; mkdir -p "$R/a/logs" "$R/a/pids"
  write_site a "$Q"
  grep -A1 'total.buffer.quota\|hlog.blocksize\|compactionThreshold' "$R/a/conf/hbase-site.xml" | tr -d ' \n'; echo
  start_cluster a 3g "$RUN" || die "A did not start ($RUN)"
  local AP; AP=$(master_pid a); rd "APID $AP"
  python3 -I "$LIB/jvm.py" jmx "$AP" java.lang:type=Memory HeapMemoryUsage > /dev/null 2>&1   # warm-up: start the local JMX agent
  # 2 table on A only; 3 peer, disabled
  local cfg=""
  [ -n "$N" ] && cfg=", CONFIG => { \"replication.source.nb.batches\" => \"$N\", \"replication.source.size.capacity\" => \"$CAP\" }"
  shell_on a <<EOF | tee "$OUTD/$RUN.shellA1.log" | grep -v '^$' | tail -8
create 'TestTable', {NAME => 'info0', REPLICATION_SCOPE => 1}
add_peer 'p1', CLUSTER_KEY => "localhost:2282:/hbase", STATE => "DISABLED"$cfg
list_peers
EOF
  shell_on b <<'EOF' | tee "$OUTD/$RUN.shellB1.log" | grep -i 'true\|false' | tail -2
exists 'TestTable'
EOF
  rd "B_EXISTS_BEFORE $(grep -c 'does exist' "$OUTD/$RUN.shellB1.log") $(grep -c 'does not exist' "$OUTD/$RUN.shellB1.log")"
  python3 -I "$LIB/jvm.py" wait-log "$ALOG" 'replicationBatchQueueCapacity=' --timeout 120 > /dev/null || die "reader init line missing ($RUN)"
  rd "INIT $(grep -o 'ReplicationSourceWALReaderThread : .*replicationBatchQueueCapacity=[0-9]*' "$ALOG" | tail -1)"
  # 4 backlog with the peer disabled, flush, wait
  ( env_for a; export HBASE_HEAPSIZE=2g HBASE_LOG_DIR="$R/logs/client"; unset HBASE_OPTS
    "$H/bin/hbase" --config "$R/a/conf" pe --nomapred --oneCon=true --autoFlush=true --valueSize=65536 \
      --rows="$ROWS" sequentialWrite 1 > "$OUTD/$RUN.pe.log" 2>&1 )
  log "PE exit $?: $(grep -o 'Finished class.*' "$OUTD/$RUN.pe.log" | tail -1)"
  shell_on a <<'EOF' > "$OUTD/$RUN.shellA2.log"
flush 'TestTable'
EOF
  sleep 30
  # 5 baseline
  rd "GAUGE phase=base value=$(gauge)"
  python3 -I "$LIB/jvm.py" live-heap "$AP" --classes "$CLASSES" > "$OUTD/$RUN.base.json" 2>&1
  rd "HEAP phase=base $(tr -d '\n' < "$OUTD/$RUN.base.json")"
  rd "WALDISK $(du -sb "$R/a/root/WALs" 2>/dev/null | cut -f1) files $(find "$R/a/root/WALs" -type f | wc -l)"
  # 6 start the reader
  local enableTs; enableTs=$(date +%s)
  python3 -I "$R/harness/gauge-poll.py" poll 900 "$OUTD/$RUN.poll.tsv" > "$OUTD/$RUN.poll.err" 2>&1 &
  POLLER=$!
  shell_on a <<'EOF' > "$OUTD/$RUN.shellA3.log"
enable_peer 'p1'
EOF
  rd "ENABLED epoch=$enableTs"
  if wait_stable "$OUTD/$RUN.poll.tsv" 30 pos 300; then rd "PLATEAU reached=1 after_s=$(( $(date +%s) - enableTs ))"
  else rd "PLATEAU reached=0 after_s=$(( $(date +%s) - enableTs ))"; fi
  # 7 at plateau
  rd "GAUGE phase=plateau value=$(gauge)"
  python3 -I "$LIB/jvm.py" live-heap "$AP" --classes "$CLASSES" > "$OUTD/$RUN.plateau.json" 2>&1
  rd "HEAP phase=plateau $(tr -d '\n' < "$OUTD/$RUN.plateau.json")"
  rd "GAUGE phase=plateau2 value=$(gauge)"
  "$JSTACK" "$AP" > "$OUTD/$RUN.jstack.txt" 2>&1
  python3 -I - "$OUTD/$RUN.jstack.txt" <<'PY' >> "$RD"
import sys, re
txt = open(sys.argv[1], errors="replace").read()
blocks = [b for b in txt.split("\n\n") if "wal-reader" in b.split("\n")[0]]
for b in blocks:
    head = b.split("\n")[0]
    state = re.search(r"java.lang.Thread.State: (\S+)", b)
    input_ = ("java.util.concurrent.LinkedBlockingQueue.put" in b and "ReplicationSourceWALReader.run" in b)
    insleep = "Threads.sleep" in b or "java.lang.Thread.sleep" in b
    print("JSTACK reader=%s state=%s inPut=%d inSleep=%d" % (head.split('"')[1].replace(" ", "_"), state.group(1) if state else "NA", input_, insleep))
if not blocks:
    print("JSTACK reader=NA state=NA inPut=0 inSleep=0")
PY
  log "$(tail -1 "$RD")"
  rd "QUOTAWARN $(awk -v t="$enableTs" 'index($0,"can'"'"'t read more edits from WAL as buffer usage")' "$ALOG" | wc -l)"
  rd "DEBUGBATCH $(grep -o 'Read [0-9]* WAL entries eligible for replication' "$ALOG" | awk '{print $2}' | sort -n | uniq -c | tr '\n' ' ')"
  rd "SHIPGOT $(grep -c 'got entry batch from reader' "$ALOG")"
  rd "SINKERR $(grep -c 'Peer encountered RemoteException\|Can.t replicate because' "$ALOG")"
  # 8 drain control
  shell_on b <<'EOF' > "$OUTD/$RUN.shellB2.log"
create 'TestTable', {NAME => 'info0'}
EOF
  local drainTs; drainTs=$(date +%s)
  rd "DRAINSTART epoch=$drainTs"
  if wait_stable "$OUTD/$RUN.poll.tsv" 25 zero 420; then rd "DRAINED reached=1 after_s=$(( $(date +%s) - drainTs ))"
  else rd "DRAINED reached=0 after_s=$(( $(date +%s) - drainTs ))"; fi
  rd "GAUGE phase=drain value=$(gauge)"
  python3 -I "$LIB/jvm.py" live-heap "$AP" --classes "$CLASSES" > "$OUTD/$RUN.drain.json" 2>&1
  rd "HEAP phase=drain $(tr -d '\n' < "$OUTD/$RUN.drain.json")"
  stop_poller
  rd "SHIPGOT_END $(grep -c 'got entry batch from reader' "$ALOG")"
  shell_on b <<'EOF' > "$OUTD/$RUN.shellB3.log"
count 'TestTable', INTERVAL => 100000
EOF
  rd "B_ROWS $(grep -o '^[0-9]* row(s)' "$OUTD/$RUN.shellB3.log" | tail -1)"
  shell_on a <<'EOF' > "$OUTD/$RUN.shellA4.log"
disable_peer 'p1'
remove_peer 'p1'
EOF
  shell_on b <<'EOF' > "$OUTD/$RUN.shellB4.log"
disable 'TestTable'
drop 'TestTable'
exists 'TestTable'
EOF
  # 9 stop A, keep its logs
  stop_cluster a
  mkdir -p "$OUTD/$RUN.alogs"; cp -a "$R/a/logs/." "$OUTD/$RUN.alogs/"
  rd "END run=$RUN"
}

# ---------------------------------------------------------------- main
mkdir -p "$OUTD" "$R/logs/client" "$R/a" "$R/b"
log "mode $MODE; node $(hostname -s) ($(hostname -f)); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); uname: $(uname -r)"
java -version 2>&1
python3 -I "$LIB/jvm.py" version | tr -d '\n '; echo
[ "$(ps -u "$USER" -o comm | grep -c '^java$')" = 0 ] || die "java of $USER already running"
ss -ltn | grep -E ':(2281|2282|162[0-3]0|163[0-3]0) ' && die "ports busy"
if [ ! -x "$H/bin/hbase" ]; then cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H" || die "copy dist"; fi
# 0 start B once
rm -rf "${R:?}/b/root" "${R:?}/b/tmp" "${R:?}/b/zk" "${R:?}/b/logs" "${R:?}/b/pids"; mkdir -p "$R/b/logs" "$R/b/pids"
write_site b ""
start_cluster b 2g "b-$MODE" || die "B did not start"
if [ "$MODE" = instcheck ]; then
  run_one I1 2 16777216 1073741824 1600
  run_one I2 6 16777216 41943040 1600
else
  run_one P1N1 1 16777216 1073741824 6400
  run_one P1N3 3 16777216 1073741824 6400
  run_one P1N6 6 16777216 1073741824 6400
  run_one P2Q40 6 16777216 41943040 6400
  run_one P3DEF "" "" "" 6400
fi
teardown
mkdir -p "$OUTD/blogs"; cp -a "$R/b/logs/." "$OUTD/blogs/"
python3 -I "$R/harness/check-cluster.py" "$OUTD" | tee "$OUTD/check-cluster.out"
log "done"
