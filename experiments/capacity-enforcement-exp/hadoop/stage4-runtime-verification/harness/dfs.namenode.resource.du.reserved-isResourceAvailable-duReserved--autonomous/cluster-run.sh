#!/usr/bin/env bash
# Stage-4 cluster tier (B3 as amended D1-6..D1-10) for dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved--autonomous
# (queue order 38, Jingsong), pseudo-distributed NN + DN on pc91. Usage: cluster-run.sh setup|all|teardown
# Attempt 2 (2026-11-25 15:00 MST): D2-1 metrics period 1 s; otherwise identical to cluster-run-attempt1.sh.
set -uo pipefail
MODE=${1:?mode}
RUNDIR=/mydata/jingsong-s4/dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved-run1
C=$RUNDIR/cluster; H=$RUNDIR/harness; LOGS=$RUNDIR/logs/cluster
DIST=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$C/hadoop HADOOP_CONF_DIR=$C/conf HADOOP_LOG_DIR=$C/logs HADOOP_PID_DIR=$C/pids HADOOP_HEAPSIZE_MAX=1g
export HADOOP_CLASSPATH=$C/hadoop/share/hadoop/hdfs/hadoop-hdfs-3.4.2-tests.jar:$C/hadoop/share/hadoop/common/hadoop-common-3.4.2-tests.jar
export PATH=$C/hadoop/bin:$JAVA_HOME/bin:$PATH
UF=146800640            # U_f = 140 MiB
MIB=1048576
mkdir -p "$LOGS"
exec > >(tee -a "$LOGS/cluster-run.log") 2>&1
ts() { date '+%F %T.%3N %Z'; }
run() { echo "+ $*  [$(ts)]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
note() { echo "## $*  [$(ts)] ms=$(date +%s%3N)"; }
setphase() { echo "$1" > "$C/phase"; note "phase=$1"; }
avail() { df -B1 --output=avail "$C/nnvol" | tail -1 | tr -d ' '; }
jmxf() { curl -s -m 3 "http://localhost:9870/jmx?qry=Hadoop:service=NameNode,name=$1" | python3 -I -c "import json,sys
try:
  b=json.load(sys.stdin)['beans']; print(b[0].get('$2','') if b else '')
except Exception: print('down')" 2>/dev/null; }
fsstate() { jmxf FSNamesystemState FSState; }
txid() { jmxf FSNamesystem LastWrittenTransactionId; }
vlen() { python3 -I "$H/validlen.py" "$C/nnvol/name/current"; }
elen() { ls -l "$C"/nnvol/name/current/ | awk '/edits_/{s+=$5} END{print s+0}'; }
state_line() { echo "  STATE avail=$(avail) E=$(elen) V=$(vlen) txid=$(txid) FSState=$(fsstate)"; ls -l "$C/nnvol/name/current/" | grep -E 'inprogress|fsimage_[0-9]+$' | sed 's/^/    /'; }

write_conf() { # R INTERVAL
  cat > "$C/conf/core-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
<property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property>
<property><name>hadoop.tmp.dir</name><value>$C/tmp</value></property>
</configuration>
XML
  cat > "$C/conf/hdfs-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
<property><name>dfs.namenode.name.dir</name><value>file://$C/nnvol/name</value></property>
<property><name>dfs.datanode.data.dir</name><value>file://$C/dn</value></property>
<property><name>dfs.replication</name><value>1</value></property>
<property><name>dfs.namenode.resource.check.interval</name><value>$2</value></property>
<property><name>dfs.namenode.resource.du.reserved</name><value>$1</value></property>
<property><name>dfs.namenode.fs-limits.min-block-size</name><value>16</value></property>
<property><name>dfs.namenode.checkpoint.txns</name><value>100000000</value></property>
<property><name>dfs.namenode.checkpoint.period</name><value>100000000</value></property>
</configuration>
XML
  note "conf: du.reserved=$1 check.interval=$2"; grep -E 'reserved|interval' "$C/conf/hdfs-site.xml"
}
nn_start() {
  run hdfs --daemon start namenode
  local i; for i in $(seq 1 300); do s=$(fsstate); [ -n "$s" ] && [ "$s" != down ] && { note "NN JMX up, FSState=$s"; return 0; }; sleep 1; done
  echo "STOP: NameNode JMX not up"; return 1
}
wait_operational() { local i; for i in $(seq 1 300); do [ "$(fsstate)" = Operational ] && { note "Operational"; return 0; }; sleep 1; done; echo "STOP: not Operational"; return 1; }
nn_stop() {
  run hdfs --daemon stop namenode
  local i; for i in $(seq 1 60); do ps -u "$(id -un)" -o args= | awk '/proc_namenode/ && !/awk/' | grep -q . || { note "NN stopped"; return 0; }; sleep 1; done
  echo "WARN: NameNode still running"
}
set_uf() {
  local k a cur new
  for k in 1 2 3; do
    sync; a=$(avail); cur=$(stat -c %s "$C/nnvol/filler" 2>/dev/null || echo 0)
    new=$(( (cur + a - UF) / 4096 * 4096 )); [ "$new" -lt 0 ] && new=0
    if [ "$new" -gt "$cur" ]; then fallocate -l "$new" "$C/nnvol/filler"; elif [ "$new" -lt "$cur" ]; then truncate -s "$new" "$C/nnvol/filler"; fi
  done
  sync; note "U_f set: avail=$(avail) (target $UF, diff $(( $(avail) - UF ))) filler=$(stat -c %s "$C/nnvol/filler")"
}
bench() { # TAG N BASEDIR -> sets STOPREASON
  local tag=$1 n=$2 base=$3 log=$LOGS/bench-$1.log
  note "bench $tag start N=$n base=$base txid=$(txid) avail=$(avail) E=$(elen) V=$(vlen)"
  hadoop org.apache.hadoop.hdfs.server.namenode.NNThroughputBenchmark -fs hdfs://localhost:9000 -op mkdirs \
    -threads 4 -dirs "$n" -dirsPerDir 1000 -baseDirName "$base" > "$log" 2>&1 &
  local bp=$! t0=$(date +%s) last tx lastchg nf
  echo "$bp" > "$LOGS/bench.pid"
  last=$(txid); lastchg=$t0; STOPREASON=""
  while :; do
    sleep 1
    if ! kill -0 "$bp" 2>/dev/null; then wait "$bp"; STOPREASON="completed rc=$?"; break; fi
    nf=$(grep -cE 'StatsDaemon [0-9]+ failed' "$log")
    if [ "$nf" -ge 4 ]; then STOPREASON="all-4-threads-failed"; kill "$bp"; break; fi
    tx=$(txid); [ "$tx" != "$last" ] && { last=$tx; lastchg=$(date +%s); }
    if [ $(( $(date +%s) - t0 )) -ge 20 ] && [ $(( $(date +%s) - lastchg )) -ge 15 ]; then STOPREASON="txid-flat-15s (failed threads: $nf)"; kill "$bp"; break; fi
    if [ $(( $(date +%s) - t0 )) -ge 1500 ]; then STOPREASON="timeout"; kill "$bp"; break; fi
  done
  sleep 1; kill -9 "$bp" 2>/dev/null; rm -f "$LOGS/bench.pid"
  note "bench $tag stop: $STOPREASON txid=$(txid) avail=$(avail) E=$(elen) V=$(vlen) FSState=$(fsstate)"
  grep -m1 -E 'SafeModeException' "$log" | cut -c1-400
  grep -cE 'StatsDaemon [0-9]+ failed' "$log" | sed 's/^/  failed-thread lines: /'
}
probes() { # TAG: 6 mkdir probes, one per 10 s
  local tag=$1 k t0 out rc
  for k in 1 2 3 4 5 6; do
    t0=$(date +%s%3N)
    out=$(hdfs dfs -mkdir "/probe-$tag-$k" 2>&1); rc=$?
    note "probe $tag-$k rc=$rc $(echo "$out" | grep -v WARN | head -1 | cut -c1-250)"
    sleep $(python3 -I -c "print(max(0,(10000-($(date +%s%3N)-$t0))/1000))")
  done
}
poll_state() { # SECONDS label
  local end=$(( $(date +%s%3N) + $1*1000 ))
  while [ "$(date +%s%3N)" -lt "$end" ]; do echo "  poll $2 ms=$(date +%s%3N) FSState=$(fsstate)"; sleep 0.2; done
}
manual_leave() { # TAG INTERVALms
  note "manual-leave probe $1"
  run hdfs dfsadmin -safemode leave
  poll_state $(( 3 * $2 / 1000 + 1 )) "manual-leave-$1"
}
savens() {
  note "saveNamespace probe: before avail=$(avail) du=$(du -sb "$C/nnvol/name/current" | cut -f1)"; state_line
  run hdfs dfsadmin -saveNamespace
  sync; note "saveNamespace probe: after avail=$(avail) du=$(du -sb "$C/nnvol/name/current" | cut -f1)"; state_line
}
recovery() { # TAG INTERVALms
  local t0 s
  run truncate -s 0 "$C/nnvol/filler"; sync; t0=$(date +%s%3N); note "filler freed: avail=$(avail)"
  while :; do s=$(fsstate); [ "$s" = Operational ] && break; [ $(( $(date +%s%3N) - t0 )) -gt $(( 3 * $2 + 2000 )) ] && break; sleep 0.2; done
  note "recovery $1: FSState=$s after $(( $(date +%s%3N) - t0 )) ms"
  out=$(hdfs dfs -mkdir "/after-$1" 2>&1); note "after-mkdir $1 rc=$? $(echo "$out" | grep -v WARN | head -1 | cut -c1-200)"
}
floor_run() { # TAG R INTERVAL BASEDIR
  local tag=$1 r=$2 iv=$3 base=$4
  setphase "$tag-restart"; nn_stop; write_conf "$r" "$iv"; set_uf; nn_start || exit 1; wait_operational || exit 1; set_uf
  [ "$(fsstate)" = Operational ] || { echo "STOP: not Operational before $tag"; exit 1; }
  state_line
  setphase "$tag-work"; bench "$tag" "$N" "$base"
  setphase "$tag-window"; probes "$tag"; state_line
}

case "$MODE" in
setup)
  [ -e "$C" ] && { echo "STOP: $C exists"; exit 1; }
  mkdir -p "$C"/{nnvol,dn,tmp,logs,pids}
  run cp -a "$DIST" "$C/hadoop" || exit 1
  run cp -r "$DIST/etc/hadoop" "$C/conf" || exit 1
  # D2-1 (runbook defect, 2026-11-25): the FSNamesystem metrics bean (LastWrittenTransactionId) is a metrics2 source whose JMX
  # view is cached for the metrics period (10 s by default, MetricsSourceAdapter.java:163-165); 1 s makes the sampler's txid fresh.
  run sed -i 's/^\*\.period=10$/*.period=1/' "$C/conf/hadoop-metrics2.properties"; grep -n '^\*\.period' "$C/conf/hadoop-metrics2.properties"
  run truncate -s 512M "$C/nn.img"
  run mkfs.ext4 -q -F -m 0 "$C/nn.img" || exit 1
  run sudo mount -o loop "$C/nn.img" "$C/nnvol" || exit 1
  run sudo chown "$(id -u):$(id -g)" "$C/nnvol"
  run df -B1 "$C/nnvol"; run stat -f "$C/nnvol"
  write_conf 0 1000
  run hdfs version | head -1
  run hdfs namenode -format -nonInteractive > "$LOGS/format.log" 2>&1; tail -3 "$LOGS/format.log"
  run ss -ltn
  echo "instrument check: benchmark class loads (usage text):"
  hadoop org.apache.hadoop.hdfs.server.namenode.NNThroughputBenchmark 2>&1 | head -3
  run python3 -I "$H/validlen.py" "$C/nnvol/name/current" ;;
all)
  rm -f "$C/sampler.stop"; setphase "start"
  nn_start || exit 1; run hdfs --daemon start datanode; wait_operational || exit 1
  U1=$(avail); note "U1=$U1"; state_line
  python3 -I "$H/sampler.py" "$C" "$LOGS/samples.csv" > "$LOGS/sampler.err" 2>&1 &
  echo $! > "$LOGS/sampler.pid"; note "sampler pid $(cat "$LOGS/sampler.pid")"
  set_uf; setphase cal
  TX0=$(txid); V0=$(vlen); E0=$(elen)
  bench cal 50000 /bcal
  TX1=$(txid); V1=$(vlen); E1=$(elen)
  B=$(python3 -I -c "print(($V1-$V0)/($TX1-$TX0))")
  N=$(python3 -I -c "import math; print(math.ceil(1.5*40*1048576/$B))")
  note "calibration: dtxid=$((TX1-TX0)) dV=$((V1-V0)) dE=$((E1-E0)) b=$B N=$N"
  floor_run r0 0 1000 /br00
  floor_run r100 100m 1000 /br10
  setphase r100-manual-leave; manual_leave r100 1000
  setphase r100-savens; savens
  setphase r100-recovery; recovery r100 1000; state_line
  floor_run r130 130m 1000 /br13
  setphase r130-manual-leave; manual_leave r130 1000
  setphase r130-recovery; recovery r130 1000; state_line
  floor_run r130s 130m 5000 /br5s
  # startup run: U_f established before the NameNode starts; fallback client loop (D1-7c), then probes
  setphase r200-restart; nn_stop; write_conf 200m 1000; set_uf; state_line
  setphase r200-start; nn_start || exit 1; state_line
  setphase r200-work
  for k in 1 2 3; do
    out=$(hdfs dfs -mkdir -p $(for d in $(seq 1 1000); do printf "/w/$k/d%d " $d; done) 2>&1); rc=$?
    note "fallback mkdir batch $k rc=$rc errors=$(echo "$out" | grep -c 'mkdir:') first: $(echo "$out" | grep -m1 'mkdir:' | cut -c1-250)"
  done
  setphase r200-window; probes r200; state_line
  setphase r200-recovery; recovery r200 1000; state_line
  setphase end; touch "$C/sampler.stop"; sleep 3; kill "$(cat "$LOGS/sampler.pid")" 2>/dev/null
  run hdfs --daemon stop datanode; nn_stop
  note "all done" ;;
teardown)
  touch "$C/sampler.stop"; [ -f "$LOGS/sampler.pid" ] && kill "$(cat "$LOGS/sampler.pid")" 2>/dev/null
  [ -f "$LOGS/bench.pid" ] && kill -9 "$(cat "$LOGS/bench.pid")" 2>/dev/null
  hdfs --daemon stop datanode; hdfs --daemon stop namenode; sleep 3
  ps -u "$(id -un)" -o pid=,args= | awk '/proc_namenode|proc_datanode|NNThroughputBenchmark|sampler.py/ && !/awk/'
  if mountpoint -q "$C/nnvol"; then run sudo umount "$C/nnvol"; fi
  losetup -a | grep "$C/nn.img" || echo "  no loop device on nn.img" ;;
esac
echo "=== cluster-run.sh $MODE end $(ts)"
