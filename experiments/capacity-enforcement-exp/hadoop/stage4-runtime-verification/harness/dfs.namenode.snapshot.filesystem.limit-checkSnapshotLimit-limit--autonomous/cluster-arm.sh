#!/usr/bin/env bash
# Stage-4 cluster tier (B3, amended 2026-11-25) for dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit--autonomous.
# One arm = one one-node HDFS cluster (NameNode + DataNode, no SNN, no YARN) on pc72.
# Usage: cluster-arm.sh <A|B|C|D>     (A also runs E after its step 6)
# Logs every command and its output to <arm>/out/arm.log. Stops its own daemons at the end (also on failure).
set -uo pipefail
ARM=${1:?A|B|C|D}
R=/mydata/jingsong-s4/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit-run1
A=$R/cluster/$ARM
case "$ARM" in
  A) FS=1000; MAX=1000; K=1 ;;
  B) FS=200;  MAX=200;  K=2 ;;
  C) FS="";   MAX="";   K=3 ;;
  D) FS="";   MAX=100;  K=4 ;;
  *) echo "bad arm"; exit 1 ;;
esac
P=$((20000 + 100*K)); NNHTTP=$((P+70))
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$R/hadoop PATH=$R/hadoop/bin:$JAVA_HOME/bin:/usr/bin:/bin
export HADOOP_CONF_DIR=$A/conf HADOOP_LOG_DIR=$A/logs HADOOP_PID_DIR=$A/pid
mkdir -p "$A/out"
exec > >(tee -a "$A/out/arm.log") 2>&1
U=$(whoami)
run() { echo "+ $*  [$(date '+%F %T %Z')]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
die() { echo "STOP: $*  [$(date '+%F %T %Z')]"; stopall; exit 1; }
stopall() {
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 2
  ps -u "$U" -o pid=,args= | awk -v a="$A/logs" 'index($0,a) && /java/ && !/awk/' | tee "$A/out/left-after-stop.txt"
}
prop() { printf '  <property><name>%s</name><value>%s</value></property>\n' "$1" "$2"; }
write_hdfs_site() {  # $1 = fs limit or "", $2 = per-dir limit or ""
  { echo '<?xml version="1.0"?>'; echo '<configuration>'
    prop dfs.replication 1
    prop dfs.namenode.name.dir "file://$A/nn"
    prop dfs.datanode.data.dir "file://$A/dn"
    prop dfs.namenode.enable.retrycache false
    prop dfs.namenode.http-address "localhost:$NNHTTP"
    prop dfs.namenode.https-address "localhost:$((P+71))"
    prop dfs.datanode.address "localhost:$((P+66))"
    prop dfs.datanode.http.address "localhost:$((P+64))"
    prop dfs.datanode.https.address "localhost:$((P+65))"
    prop dfs.datanode.ipc.address "localhost:$((P+67))"
    [ -n "$1" ] && prop dfs.namenode.snapshot.filesystem.limit "$1"
    [ -n "$2" ] && prop dfs.namenode.snapshot.max.limit "$2"
    echo '</configuration>'; } > "$A/conf/hdfs-site.xml"
  cat "$A/conf/hdfs-site.xml"
}
nnpid() { cat "$A/pid/hadoop-$U-namenode.pid"; }
start_daemons() {
  run hdfs --daemon start namenode || die "namenode start"
  for i in $(seq 1 120); do ss -ltn | grep -q ":$P " && break; sleep 1; done
  ss -ltn | grep -q ":$P " || die "NameNode RPC port $P not listening after 120 s"
  run hdfs --daemon start datanode || die "datanode start"
  run hdfs dfsadmin -safemode wait || die "safemode wait"
  NNPID=$(nnpid); echo "NNPID=$NNPID"; ps -o args= -p "$NNPID" | tr ' ' '\n' | grep -E '^-Xm[sx]|^-XX:\+Use.*GC'
}
sample() {  # $1 = round label
  local r=$1 J="$A/out/jmx" HI="$A/out/hist"; mkdir -p "$J" "$HI"
  curl -s "http://localhost:$NNHTTP/jmx?qry=Hadoop:service=NameNode,name=FSNamesystem" > "$J/r$r-fsn.json"
  curl -s "http://localhost:$NNHTTP/jmx?qry=Hadoop:service=NameNode,name=NameNodeActivity" > "$J/r$r-act.json"
  jcmd "$NNPID" GC.class_histogram > "$HI/r$r.txt"
  jstat -gc "$NNPID" > "$HI/r$r-jstat.txt"
  { echo "round $r $(date '+%F %T %Z')"
    grep -E '"Snapshots"|"LastWrittenTransactionId"' "$J/r$r-fsn.json"
    grep '"CreateSnapshotOps"' "$J/r$r-act.json"
    grep -E 'namenode\.snapshot\.(Snapshot|Snapshot\$Root|FileDiff|DirectoryWithSnapshotFeature\$DirectoryDiff)$|INodeFileAttributes\$SnapshotCopy$' "$HI/r$r.txt"
    grep -E '^Total' "$HI/r$r.txt"
    cat "$HI/r$r-jstat.txt"; } >> "$A/out/samples.txt"
  tail -1 "$A/out/samples.txt" >/dev/null
  gzip -f "$HI/r$r.txt"
}

echo "=== cluster-arm.sh $ARM start $(date '+%F %T %Z') host=$(hostname) FS=${FS:-unset} MAX=${MAX:-unset} P=$P"
[ -x "$R/hadoop/bin/hdfs" ] || die "no distribution copy $R/hadoop"
run rm -rf "$A/nn" "$A/dn" "$A/tmp" "$A/logs" "$A/pid" "$A/conf"
mkdir -p "$A/conf" "$A/logs" "$A/pid" "$A/tmp"
run cp -r "$R/hadoop/etc/hadoop/." "$A/conf/"
{ echo '<?xml version="1.0"?>'; echo '<configuration>'
  prop fs.defaultFS "hdfs://localhost:$P"; prop hadoop.tmp.dir "$A/tmp"; echo '</configuration>'; } > "$A/conf/core-site.xml"
cat "$A/conf/core-site.xml"
cat >> "$A/conf/hadoop-env.sh" <<ENV
export JAVA_HOME=$JAVA_HOME
export HADOOP_LOG_DIR=$A/logs
export HADOOP_PID_DIR=$A/pid
export HDFS_NAMENODE_OPTS="-Xms2g -Xmx2g"
export HDFS_DATANODE_OPTS="-Xmx512m"
ENV
write_hdfs_site "$FS" "$MAX"
for port in $P $NNHTTP $((P+71)) $((P+64)) $((P+65)) $((P+66)) $((P+67)); do
  ss -ltn | grep -q ":$port " && die "port $port in use"; done

# B3e step 1-2
run hdfs namenode -format -nonInteractive > "$A/out/format.log" 2>&1 || die "format"
start_daemons
run grep -h "maxSnapshotFSLimit" "$A"/logs/hadoop-*-namenode-*.log

# B3e step 3: setup
for d in $(seq 0 9); do
  hdfs dfs -mkdir -p /snaptest/d$d || die "mkdir d$d"
  hdfs dfs -touchz $(seq -f "/snaptest/d$d/f%g" 0 999) || die "touchz d$d"
  hdfs dfsadmin -allowSnapshot /snaptest/d$d || die "allowSnapshot d$d"
done
run hdfs dfs -count /snaptest

# B3e step 4: baseline
sample -1

# B3e step 5: rounds
: > "$A/out/creates.tsv"
for r in $(seq 0 199); do
  echo "round $r start $(date '+%T')" >> "$A/out/rounds.log"
  for d in $(seq 0 9); do
    code=$(curl -s -o "$A/out/resp.json" -w '%{http_code}' -X PUT \
      "http://localhost:$NNHTTP/webhdfs/v1/snaptest/d$d?op=CREATESNAPSHOT&snapshotname=s$r&user.name=$U")
    printf '%s\t%s\t%s\t%s\n' "$r" "$d" "$code" "$(tr -d '\n' < "$A/out/resp.json")" >> "$A/out/creates.tsv"
  done
  m=$([ $((r % 2)) -eq 0 ] && echo 600 || echo 644)
  hdfs dfs -chmod $m '/snaptest/d*/f*' || echo "chmod round $r rc=$?"
  if [ $(( (r + 1) % 10 )) -eq 0 ]; then sample "$r"; fi
done
echo "rounds done $(date '+%F %T %Z')"

# B3e step 6: save namespace, fsimage size, lsSnapshottableDir
run hdfs dfsadmin -safemode enter
run hdfs dfsadmin -saveNamespace
run hdfs dfsadmin -safemode leave
run ls -l "$A/nn/current/"
F=$(ls "$A"/nn/current/fsimage_[0-9]* | grep -v md5 | sort | tail -1)
echo "FSIMAGE $F $(stat -c %s "$F")" | tee "$A/out/fsimage.txt"
run hdfs lsSnapshottableDir > "$A/out/lsSnapshottableDir.txt" 2>&1; cat "$A/out/lsSnapshottableDir.txt"

# B3e step 7: E (A only)
if [ "$ARM" = A ]; then
  echo "=== E: restart with filesystem.limit=500 max.limit=50 $(date '+%F %T %Z')"
  run hdfs --daemon stop datanode; run hdfs --daemon stop namenode; sleep 3
  NL=$(ls "$A"/logs/hadoop-*-namenode-*.log); LINES_BEFORE=$(wc -l < "$NL"); echo "namenode log lines before restart: $LINES_BEFORE"
  write_hdfs_site 500 50
  start_daemons
  run grep -h "maxSnapshotFSLimit" "$NL"
  sample E
  echo "E replay ERROR fs-500 lines: $(tail -n +$((LINES_BEFORE+1)) "$NL" | grep -c 'ERROR.*file system snapshot limit is 500')" | tee "$A/out/E-replay.txt"
  echo "E replay ERROR dir-50 lines: $(tail -n +$((LINES_BEFORE+1)) "$NL" | grep -c 'ERROR.*per directory snapshot limit is 50')" | tee -a "$A/out/E-replay.txt"
  code=$(curl -s -o "$A/out/resp.json" -w '%{http_code}' -X PUT \
    "http://localhost:$NNHTTP/webhdfs/v1/snaptest/d0?op=CREATESNAPSHOT&snapshotname=sE&user.name=$U")
  printf 'E\t0\t%s\t%s\n' "$code" "$(tr -d '\n' < "$A/out/resp.json")" | tee "$A/out/E-create.tsv"
fi

# B3e step 8: stop, keep logs, remove bulk data
stopall
[ -s "$A/out/left-after-stop.txt" ] && echo "WARNING: processes left" || echo "no daemon of arm $ARM left"
run du -sh "$A/nn" "$A/dn" "$A/logs"
run rm -rf "$A/nn" "$A/dn" "$A/tmp"
gzip -f "$A"/logs/*.log* 2>/dev/null
echo "=== cluster-arm.sh $ARM end $(date '+%F %T %Z')"
