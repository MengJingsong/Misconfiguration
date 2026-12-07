#!/usr/bin/env bash
# Stage-4 cluster tier (B3, as amended 2026-11-25) for AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.
# Runs on pc72. Usage: cluster-run.sh setup|run|stop|teardown
#   setup:    stock + patched distribution copies, jar swap and constant check, configs, AclLoad compile, format
#   run:      B3e steps 1-7 (stock phases 1-2, patched control, stock reload), then stop all daemons
#   stop:     stop daemons of this run (idempotent)
#   teardown: stop, then delete bulk data (nn, dn, tmp, distribution copies, source copies, edits XML)
# Every command and its output goes to $LOGS/cluster-run.log (append).
set -uo pipefail
MODE=${1:?mode}
R=/mydata/jingsong-s4/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-run1
C=$R/cluster
H=$R/harness
LOGS=$R/logs/cluster
DIST=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
PJAR=$R/src-patched/hadoop-hdfs-project/hadoop-hdfs/target/hadoop-hdfs-3.4.2.jar
NN=hdfs://localhost:39320
D=10000
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_CONF_DIR=$C/conf HADOOP_LOG_DIR=$C/logs HADOOP_PID_DIR=$C/pids HADOOP_HEAPSIZE_MAX=512m
export HDFS_NAMENODE_OPTS="-Xms1g -Xmx1g -XX:+UseParallelGC"
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
mkdir -p "$LOGS"
exec > >(tee -a "$LOGS/cluster-run.log") 2>&1
run() { echo "+ $*  [$(date '+%F %T %Z')]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
home() { export HADOOP_HOME=$C/hadoop-$1; export PATH=$HADOOP_HOME/bin:$JAVA_HOME/bin:/usr/bin:/bin; echo "HADOOP_HOME=$HADOOP_HOME"; }
nnpid() { cat "$C/pids/hadoop-$USER-namenode.pid" 2>/dev/null; }
mine() { ps -u "$(id -un)" -o pid=,args= | awk -v c="$C" 'index($0, c) && /proc_(namenode|datanode|secondarynamenode)/ && !/awk/' | cut -c1-160; }
stopall() {
  for d in secondarynamenode datanode namenode; do hdfs --daemon stop $d 2>/dev/null; done; sleep 3
  local left; left=$(mine)
  if [ -n "$left" ]; then echo "  WARN daemons left:"; echo "$left"; echo "$left" | awk '{print $1}' | xargs -r kill; sleep 5; mine; else echo "  no daemon of this run left"; fi; }
die() { echo "STOP: $*"; stopall; exit 1; }
echo "=== cluster-run.sh $MODE start $(date '+%F %T %Z') host=$(hostname)"

prop() { echo "  <property><name>$1</name><value>$2</value></property>"; }
write_conf() {
  mkdir -p "$C/conf"
  cp -r "$DIST/etc/hadoop/." "$C/conf/"
  { echo '<?xml version="1.0"?><configuration>'
    prop fs.defaultFS $NN
    prop hadoop.tmp.dir "$C/tmp"
    echo '</configuration>'; } > "$C/conf/core-site.xml"
  { echo '<?xml version="1.0"?><configuration>'
    prop dfs.replication 1
    prop dfs.namenode.name.dir "$C/nn"
    prop dfs.datanode.data.dir "$C/dn"
    prop dfs.namenode.acls.enabled true
    prop dfs.namenode.checkpoint.period 86400
    prop dfs.namenode.http-address localhost:39370
    prop dfs.datanode.address localhost:39366
    prop dfs.datanode.http.address localhost:39364
    prop dfs.datanode.ipc.address localhost:39367
    prop dfs.namenode.secondary.http-address localhost:39368
    echo '</configuration>'; } > "$C/conf/hdfs-site.xml"
}
startall() {  # $1 = stock|patched
  home "$1"
  run hdfs --daemon start namenode || die "namenode start"
  run hdfs --daemon start datanode || die "datanode start"
  run hdfs --daemon start secondarynamenode || die "snn start"
  sleep 5; run jps
  run timeout 300 hdfs dfsadmin -safemode wait || die "safemode wait"
  echo "  NN pid $(nnpid): $(ps -o args= -p "$(nnpid)" | tr ' ' '\n' | grep -E '^-Xm[sx]|UseParallelGC' | tr '\n' ' ')"
  run hdfs version | head -1
}
histo() {  # $1 = label
  local f="$LOGS/histo-$1.txt"
  jmap -histo:live "$(nnpid)" > "$f" 2>&1
  local acl ints
  acl=$(awk '$4=="org.apache.hadoop.hdfs.server.namenode.AclFeature"{print $2","$3}' "$f")
  ints=$(awk '$4=="[I"{print $2","$3}' "$f")
  echo "HISTO label=$1 ts=$(date '+%F %T %Z') nnpid=$(nnpid) AclFeature=${acl:-0,0} intArr=${ints:-0,0} total=$(tail -1 "$f" | awk '{print $2","$3}')" | tee -a "$LOGS/histo.csv"
}
segs() { ls "$C/nn/current/" | grep -E '^edits_[0-9]+-[0-9]+$' | sort; }
roll() {  # $1 = label: roll, then measure the finalized segments not seen before
  run hdfs dfsadmin -rollEdits
  segs > "$LOGS/segs-$1.txt"
  local new; new=$(comm -13 "$LOGS/segs-seen.txt" "$LOGS/segs-$1.txt")
  local bytes=0 xmls=""
  for s in $new; do
    b=$(stat -c %s "$C/nn/current/$s"); bytes=$((bytes + b))
    hdfs oev -i "$C/nn/current/$s" -o "$C/oev-$s.xml" > /dev/null 2>&1
    xmls="$xmls $C/oev-$s.xml"
  done
  echo "EDITS label=$1 segments=$(echo $new | tr ' ' ',') bytes=$bytes" | tee -a "$LOGS/edits.csv"
  if [ -n "$xmls" ]; then python3 -I "$H/editstats.py" "$1" $xmls | tee -a "$LOGS/edits.csv"; rm -f $xmls; fi
  cp "$LOGS/segs-$1.txt" "$LOGS/segs-seen.txt"
}
savens() {  # $1 = label
  run hdfs dfsadmin -safemode enter
  run hdfs dfsadmin -saveNamespace
  run hdfs dfsadmin -safemode leave
  echo "FSIMAGE label=$1 $(ls -l "$C/nn/current/" | awk '/fsimage_[0-9]+$/{printf "%s=%s ", $9, $5}')" | tee -a "$LOGS/fsimage.csv"
}
load() { run java -cp "$C/cls:$(hadoop classpath)" o32.AclLoad "$@" 2>&1 | tee -a "$LOGS/aclload.log" | grep -E '^ACLLOAD|Exception' | head -5; }
facl() {  # $1 = label
  for p in /acl/d0 /acl/d9999; do
    hdfs dfs -getfacl $p > "$LOGS/getfacl-$1-$(basename $p).txt" 2>&1
    echo "GETFACL label=$1 path=$p accessNamed=$(grep -c '^user:[ux]' "$LOGS/getfacl-$1-$(basename $p).txt") defaultNamed=$(grep -c '^default:user:[ux]' "$LOGS/getfacl-$1-$(basename $p).txt") lines=$(grep -c . "$LOGS/getfacl-$1-$(basename $p).txt")" | tee -a "$LOGS/getfacl.csv"
  done
}

case "$MODE" in
setup)
  [ -x "$DIST/bin/hadoop" ] || die "no distribution"
  [ -f "$PJAR" ] || die "no patched jar $PJAR"
  rm -rf "$C"; mkdir -p "$C" "$LOGS"
  run cp -a "$DIST" "$C/hadoop-stock"
  run cp -a "$DIST" "$C/hadoop-patched"
  run cp "$PJAR" "$C/hadoop-patched/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar"
  for a in stock patched; do
    echo "--- $a: MAX_ENTRIES in shipped AclTransformation.class"
    javap -constants -p -cp "$C/hadoop-$a/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar" org.apache.hadoop.hdfs.server.namenode.AclTransformation | grep MAX_ENTRIES
  done
  echo "--- classes that differ between stock and patched hadoop-hdfs jars:"
  mkdir -p "$C/jarcmp/s" "$C/jarcmp/p"
  (cd "$C/jarcmp/s" && unzip -q "$C/hadoop-stock/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar")
  (cd "$C/jarcmp/p" && unzip -q "$C/hadoop-patched/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar")
  diff -rq "$C/jarcmp/s" "$C/jarcmp/p" | grep -v -E 'META-INF|webapps' | sed "s|$C/jarcmp/||g" | head -20
  echo "(count, excluding META-INF and webapps: $(diff -rq "$C/jarcmp/s" "$C/jarcmp/p" | grep -v -E 'META-INF|webapps' | wc -l))"
  rm -rf "$C/jarcmp"
  write_conf
  home stock
  mkdir -p "$C/cls"
  run javac -cp "$(hadoop classpath)" -d "$C/cls" "$H/AclLoad.java" || die "javac"
  run ss -ltn "( sport = :39320 or sport = :39370 or sport = :39366 or sport = :39364 or sport = :39367 or sport = :39368 )"
  run hdfs namenode -format -nonInteractive > "$LOGS/format.log" 2>&1 || die "format"
  grep -E "has been successfully formatted" "$LOGS/format.log" ;;
run)
  : > "$LOGS/segs-seen.txt"
  # Step 1
  startall stock
  # Step 2: directories, baseline
  load mkdirs $D /acl
  segs > "$LOGS/segs-seen.txt"; run hdfs dfsadmin -rollEdits; segs > "$LOGS/segs-seen.txt"
  for i in a b c; do histo H0$i; [ $i = c ] || sleep 30; done
  savens F0
  roll E0
  # Step 3: phase 1, at the cap
  load set $D 28 28 /acl
  roll E1; histo H1; savens F1; facl P1
  # Step 4: phase 2, past the cap
  load set $D 29 0 /acl
  load set $D 100 0 /acl
  load set $D 1000 0 /acl
  load modify $D /acl
  roll E2; histo H2; savens F2; facl P2
  # Step 5: patched control
  stopall
  startall patched
  histo H2r
  load set $D 1000 0 /acl
  roll E3; histo H3; savens F3; facl P3
  # Step 6: stock reload on the same name dir
  stopall
  startall stock
  echo "--- NN log lines mentioning ACL / exceptions since start:"
  grep -iE 'acl|exception|error' "$C/logs/hadoop-$USER-namenode-$(hostname).log" | grep -vE 'dfs.namenode.acls|acls.enabled' | tail -20
  histo H4; facl P4
  load set 5 29 0 /acl
  # Step 7
  stopall
  run jps ;;
stop) home stock; stopall ;;
teardown)
  home stock; stopall
  run du -sh "$C" "$R/src" "$R/src-patched"
  rm -rf "$C/nn" "$C/dn" "$C/tmp" "$C/hadoop-stock" "$C/hadoop-patched" "$C/cls" "$C"/oev-*.xml "$R/src" "$R/src-patched" "$R"/minidfs-*
  run du -sh "$R" ;;
esac
echo "=== cluster-run.sh $MODE end $(date '+%F %T %Z')"
