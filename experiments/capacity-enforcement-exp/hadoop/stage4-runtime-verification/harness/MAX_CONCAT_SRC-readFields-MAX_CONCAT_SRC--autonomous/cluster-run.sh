#!/usr/bin/env bash
# Stage-4 cluster tier (B3, amended A4-A7) for MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous. Runs on pc91.
# Usage: cluster-run.sh setup                       distributions (stock, no-check jar swap), conf, input files
#        cluster-run.sh case <name> <stock|nocheck> <base|count|full> <N>
#        cluster-run.sh all                         the A7 order
#        cluster-run.sh stop | teardown
# Every command and its output goes to $LOGS/cluster-run.log (append).
set -uo pipefail
MODE=${1:?mode}
R=/mydata/jingsong-s4/MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC-run1
C=$R/cluster
H=$R/harness
LOGS=$R/logs/cluster
DIST=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
NJAR=$R/src-nocheck/hadoop-hdfs-project/hadoop-hdfs/target/hadoop-hdfs-3.4.2.jar
export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64
export HADOOP_CONF_DIR=$C/conf HADOOP_PID_DIR=$C/pids HADOOP_CLIENT_OPTS=-Xmx4g HADOOP_LOG_DIR=$R/logs/cluster/misc
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
mkdir -p "$LOGS"
exec > >(tee -a "$LOGS/cluster-run.log") 2>&1
run() { echo "+ $*  [$(date '+%F %T %Z')]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
home() { export HADOOP_HOME=$C/hadoop-$1; export PATH=$HADOOP_HOME/bin:$JAVA_HOME/bin:/usr/bin:/bin; echo "HADOOP_HOME=$HADOOP_HOME"; }
nnpid() { cat "$C/pids/hadoop-$USER-namenode.pid" 2>/dev/null; }
mine() { ps -u "$(id -un)" -o pid=,args= | awk -v c="$C" 'index($0, c) && /proc_(namenode|datanode)/ && !/awk/' | cut -c1-160; }
stopall() {
  for d in datanode namenode; do hdfs --daemon stop $d 2>/dev/null; done; sleep 2
  local left; left=$(mine)
  if [ -n "$left" ]; then echo "  WARN daemons left:"; echo "$left"; echo "$left" | awk '{print $1}' | xargs -r kill; sleep 5; mine; else echo "  no daemon of this run left"; fi; }
die() { echo "STOP: $*"; stopall; exit 1; }
nnopts() {  # $1 = log dir, $2 = jfr name
  export HDFS_NAMENODE_OPTS="-Xms1g -Xmx1g -XX:+UseCompressedOops -Xlog:gc*:file=$1/nn-gc.log:time,uptime -XX:StartFlightRecording=filename=$1/$2,settings=profile,dumponexit=true"
}
echo "=== cluster-run.sh $* start $(date '+%F %T %Z') host=$(hostname)"

prop() { echo "  <property><name>$1</name><value>$2</value></property>"; }
write_conf() {
  mkdir -p "$C/conf"
  cp -r "$DIST/etc/hadoop/." "$C/conf/"
  { echo '<?xml version="1.0"?><configuration>'
    prop fs.defaultFS hdfs://localhost:9000
    prop hadoop.tmp.dir "$C/tmp"
    echo '</configuration>'; } > "$C/conf/core-site.xml"
  { echo '<?xml version="1.0"?><configuration>'
    prop dfs.replication 1
    prop dfs.namenode.name.dir "$C/name"
    prop dfs.datanode.data.dir "$C/data"
    prop dfs.namenode.max.op.size 52428800
    echo '</configuration>'; } > "$C/conf/hdfs-site.xml"
}

onecase() {  # name dist kind N
  local NAME=$1 D=$2 KIND=$3 N=$4 CL=$LOGS/$1
  echo "################ CASE $NAME dist=$D kind=$KIND N=$N $(date '+%F %T %Z')"
  home stock; stopall
  rm -rf "$C/name" "$C/data" "$C/tmp" "$CL"; mkdir -p "$CL/prep" "$CL/replay"
  home "$D"
  # B3c step 1: format, start NN + DN
  export HADOOP_LOG_DIR=$CL/prep; nnopts "$CL/prep" nn-prep.jfr
  run hdfs namenode -format -force -nonInteractive > "$CL/prep/format.log" 2>&1 || die "format"
  run hdfs --daemon start namenode || die "nn start"
  run hdfs --daemon start datanode || die "dn start"
  run timeout 120 hdfs dfsadmin -safemode wait || die "safemode"
  for i in $(seq 1 60); do hdfs dfsadmin -report 2>/dev/null | grep -q 'Live datanodes (1)' && break; sleep 2; done
  hdfs dfsadmin -report 2>/dev/null | grep 'Live datanodes'
  # B3c step 2: one OP_CONCAT_DELETE with 3 sources
  run hdfs dfs -mkdir /c || die mkdir
  for i in 1 2 3 4; do run hdfs dfs -put "$C/in/f$i" /c/f$i || die put; done
  run hdfs dfs -concat /c/f1 /c/f2 /c/f3 /c/f4 || die concat
  run hdfs dfs -ls /c
  # B3c step 3: roll, stop (DataNode stopped before forging, A7)
  run hdfs dfsadmin -rollEdits
  run hdfs --daemon stop datanode; run hdfs --daemon stop namenode; sleep 2
  [ -z "$(mine)" ] || die "daemons left after prep"
  # B3c step 4: locate the segment
  local SEG=""
  for f in "$C"/name/current/edits_0*-0*; do
    hdfs oev -i "$f" -o "$f.xml" -p xml > /dev/null 2>&1
    if grep -q OP_CONCAT_DELETE "$f.xml"; then SEG=$f; fi
  done
  [ -n "$SEG" ] || die "no segment with OP_CONCAT_DELETE"
  echo "SEG=$SEG size=$(stat -c %s "$SEG")"; ls -l "$C/name/current/"
  grep -A12 'OP_CONCAT_DELETE' "$SEG.xml" | head -20
  run cp "$SEG" "$CL/seg.orig"
  # B3c step 5: forge
  case "$KIND" in
  base) echo "no forgery (base)";;
  count)
    run python3 -I "$H/forge-count.py" "$CL/seg.orig" "$SEG" "$N" | tee "$CL/forge.txt"
    local co cr; co=$(awk '/^FIELDS/{split($2,a,"=");print a[2]}' "$CL/forge.txt"); cr=$(awk '/^FIELDS/{split($3,a,"=");print a[2]}' "$CL/forge.txt")
    cmp -l "$CL/seg.orig" "$SEG" > "$CL/cmp.txt"; echo "cmp -l: $(wc -l < "$CL/cmp.txt") bytes differ"; cat "$CL/cmp.txt"
    local bad; bad=$(awk -v co="$co" -v cr="$cr" '{o=$1-1; if (!((o>=co && o<co+4) || (o>=cr && o<cr+4))) print}' "$CL/cmp.txt" | wc -l)
    local nb; nb=$(wc -l < "$CL/cmp.txt")
    echo "SANITY cmp: differing=$nb outside_count_crc=$bad"
    { [ "$nb" -le 8 ] && [ "$bad" -eq 0 ]; } || die "A5 cmp check failed" ;;
  full)
    run python3 -I "$H/forge-full.py" "$SEG.xml" "$CL/forged.xml" "$N" | tee "$CL/forge.txt"
    home stock
    run hdfs oev -i "$CL/forged.xml" -o "$SEG" -p binary > "$CL/oev-binary.log" 2>&1 || { tail -20 "$CL/oev-binary.log"; die "oev binary"; }
    home "$D"
    echo "forged SEG size=$(stat -c %s "$SEG")"
    rm -f "$CL/forged.xml" ;;
  esac
  rm -f "$C"/name/current/*.xml
  # sanity: oev -p stats with the stock reader
  home stock
  hdfs oev -i "$SEG" -o "$CL/oev-stats.txt" -p stats > "$CL/oev-stats.log" 2>&1; echo "SANITY oev-stats rc=$?"
  grep -m3 -oE 'can have at most[^.]*\.[^.]*\.|EOFException[^\n]{0,120}|Tried to read[^\n]{0,80}|ChecksumException[^\n]{0,80}|maxOpSize[^\n]{0,60}|OutOfMemoryError[^\n]{0,80}' "$CL/oev-stats.log" | head -3
  grep -m1 -E 'OP_CONCAT_DELETE' "$CL/oev-stats.txt" 2>/dev/null
  home "$D"
  # B3c step 6 / B3e steps 3-4: start only the NameNode; poll up to 120 s
  export HADOOP_LOG_DIR=$CL/replay; nnopts "$CL/replay" "nn-$NAME.jfr"
  run hdfs --daemon start namenode
  local p; p=$(nnpid); echo "replay NN pid=$p args: $(ps -o args= -p "$p" | tr ' ' '\n' | grep -E '^-Xm[sx]|Compressed|^-XX:Start' | tr '\n' ' ')"
  local t=0; while kill -0 "$p" 2>/dev/null && [ $t -lt 120 ]; do sleep 2; t=$((t+2)); done
  if kill -0 "$p" 2>/dev/null; then
    echo "OUTCOME NN still running after ${t}s"
    run hdfs dfs -ls /c
    run hdfs --daemon stop namenode; sleep 3
  else echo "OUTCOME NN exited after ~${t}s"; fi
  stopall
  # B3e step 5: extract outcome, JFR, GC
  local L; L=$(ls "$CL"/replay/hadoop-*-namenode-*.log)
  echo "--- NN log key lines ($NAME):"
  grep -nE 'can have at most|Error replaying edit log|Encountered exception on operation|Tried to read|EOFException|OutOfMemoryError|got unexpected exception|Failed to start namenode|Exception in namenode join|Loading edits|Start loading edits file|Loaded [0-9]+ edits|NameNode RPC up|IPC Server listener on 8020|Edits file .* of size|Planning to load' "$L" | cut -c1-400 | head -40 | tee "$CL/nn-key-lines.txt"
  grep -cE 'can have at most 1048576 sources' "$L" | sed 's/^/COUNT can-have-at-most lines: /'
  [ -f "$CL/replay/nn-$NAME.jfr" ] || echo "WARN no JFR file"
  jfr print --json --stack-depth 64 --events jdk.ObjectAllocationOutsideTLAB "$CL/replay/nn-$NAME.jfr" > "$CL/jfr-outside.json" 2> "$CL/jfr-print.err"
  python3 -I "$H/jfr-read.py" "$CL/jfr-outside.json" "$NAME" | tee "$CL/jfr-arrays.txt"
  echo "--- GC pauses ($NAME):"; grep -E 'Pause|Humongous regions|Heap region size|Using G1|Full GC|To-space exhausted' "$CL/replay/nn-gc.log" | cut -c1-200 | head -30 | tee "$CL/gc-pauses.txt"
  echo "--- NN .out tail:"; tail -5 "$CL"/replay/hadoop-*-namenode-*.out
  rm -f "$CL/jfr-outside.json" "$CL/prep/nn-prep.jfr"
  echo "################ END CASE $NAME $(date '+%F %T %Z')"
}

case "$MODE" in
setup)
  [ -x "$DIST/bin/hadoop" ] || die "no distribution"
  [ -f "$NJAR" ] || die "no no-check jar $NJAR"
  rm -rf "$C"; mkdir -p "$C" "$C/in" "$LOGS"
  run cp -a "$DIST" "$C/hadoop-stock"
  run cp -a "$DIST" "$C/hadoop-nocheck"
  run cp "$NJAR" "$C/hadoop-nocheck/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar"
  for a in stock nocheck; do
    echo "--- $a: 'can have at most' strings in shipped ConcatDeleteOp: $(javap -c -p -constants -cp "$C/hadoop-$a/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar" 'org.apache.hadoop.hdfs.server.namenode.FSEditLogOp$ConcatDeleteOp' | grep -c 'can have at most')"
  done
  mkdir -p "$C/jarcmp/s" "$C/jarcmp/n"
  (cd "$C/jarcmp/s" && unzip -q "$C/hadoop-stock/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar")
  (cd "$C/jarcmp/n" && unzip -q "$C/hadoop-nocheck/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar")
  echo "--- classes that differ between stock and no-check hadoop-hdfs jars (excluding META-INF, webapps):"
  diff -rq "$C/jarcmp/s" "$C/jarcmp/n" | grep -v -E 'META-INF|webapps' | sed "s|$C/jarcmp/||g" | head -20
  rm -rf "$C/jarcmp"
  write_conf
  for i in 1 2 3 4; do head -c 1048576 /dev/urandom > "$C/in/f$i"; done; ls -l "$C/in"
  run ss -ltn "( sport = :9000 or sport = :9870 or sport = :9866 or sport = :9864 or sport = :9867 or sport = :8020 )"
  home stock; run hdfs version | head -1; run java -version ;;
case) onecase "$2" "$3" "$4" "$5" ;;
all)
  onecase base stock base 3
  onecase count-1048576 stock count 1048576
  onecase count-1048577 stock count 1048577
  onecase count-200000000 stock count 200000000
  onecase count-2000000000 stock count 2000000000
  onecase full-1048576 stock full 1048576
  onecase full-1048577 stock full 1048577
  onecase cf-count-200000000 nocheck count 200000000
  onecase cf-count-2000000000 nocheck count 2000000000 ;;
stop) home stock; stopall ;;
teardown)
  home stock; stopall
  run du -sh "$C" "$R/src" "$R/src-nocheck"
  rm -rf "$C/name" "$C/data" "$C/tmp" "$C/hadoop-stock" "$C/hadoop-nocheck" "$C/in" "$R/src" "$R/src-nocheck" "$R"/tmp-*
  find "$LOGS" -name '*.jfr' -delete
  run du -sh "$R" ;;
esac
echo "=== cluster-run.sh $MODE end $(date '+%F %T %Z')"
