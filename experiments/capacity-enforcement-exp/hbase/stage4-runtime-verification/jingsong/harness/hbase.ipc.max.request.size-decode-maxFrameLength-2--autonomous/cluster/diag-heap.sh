#!/usr/bin/env bash
# Stage-4 o56, diagnostic after the aborted cluster attempt 1 (recorded only, no band): reproduce the M = 128 MiB W1
# n_under = 96 put on a fresh cluster with the filed RS heap (-Xms2g -Xmx2g) plus a GC log and a non-live class
# histogram (jmap -histo, no forced GC) every ~1 s, to see what fills the RegionServer heap. Runs ON pc72.
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
JVM="python3 $LIB/jvm.py"
R=/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-2-run1
HS=$R/harness/cluster; C=$R/cluster; HB=$C/hbase-2.6.7; D=$C/diag
mkdir -p "$D/histo"
exec > >(tee -a "$D/diag.log") 2>&1
echo "=== diag-heap start $(date '+%F %T %Z') epoch $(date +%s)"
grep -q ' o56 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o56"; exit 3; }
rm -rf "$C/conf-diag"; cp -r "$HB/conf" "$C/conf-diag"
sed -i "s#^export HBASE_REGIONSERVER_OPTS=.*#export HBASE_REGIONSERVER_OPTS=\"-Xms2g -Xmx2g -XX:MaxDirectMemorySize=1536m -XX:NativeMemoryTracking=summary -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$D/rs-gc.log\"#" "$C/conf-diag/hbase-env.sh"
sed -i "s#<property><name>hbase.ipc.max.request.size</name><value>[0-9]*</value></property>#<property><name>hbase.ipc.max.request.size</name><value>134217728</value></property>#" "$C/conf-diag/hbase-site.xml"
grep -q 'hbase.ipc.max.request.size' "$C/conf-diag/hbase-site.xml" || sed -i 's#</configuration>#  <property><name>hbase.ipc.max.request.size</name><value>134217728</value></property>\n</configuration>#' "$C/conf-diag/hbase-site.xml"
export HBASE_CONF_DIR=$C/conf-diag
grep -E 'REGIONSERVER_OPTS' "$HBASE_CONF_DIR/hbase-env.sh"; grep max.request "$HBASE_CONF_DIR/hbase-site.xml"
for d in zookeeper master regionserver; do "$HB/bin/hbase-daemon.sh" start $d; sleep 2; done
for i in $(seq 1 90); do st=$(echo status | "$HB/bin/hbase" shell -n 2>/dev/null); grep -q '1 servers' <<< "$st" && break; sleep 2; done
RS=$(cat "$C"/pids/hbase-$USER-regionserver.pid); echo "RS=$RS"
echo "create 'o56', {NAME => 'f'}, {SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy', COMPACTION_ENABLED => false}" | "$HB/bin/hbase" shell -n 2>&1 | tail -2
sleep 10
( i=0; while kill -0 "$RS" 2>/dev/null && [ ! -e "$D/stop" ]; do i=$((i+1)); { echo "ms=$(date +%s%3N)"; $JAVA_HOME/bin/jmap -histo "$RS" 2>&1 | head -12; } > "$D/histo/h-$(printf %03d $i).txt"; sleep 1; done ) &
HP=$!
for k in 1 2 3; do
  echo "put $k start $(date +%s%3N)"
  (cd "$D" && NCELLS=96 timeout 240 "$HB/bin/hbase" shell -n "$HS/put_big.rb" > "$D/put-$k.out" 2>&1); echo "put $k end $(date +%s%3N) rc=$?"
  grep -h '^RESULT' "$D/put-$k.out" | cut -c1-300
  kill -0 "$RS" 2>/dev/null || { echo "RS $RS gone after put $k"; break; }
done
sleep 5; touch "$D/stop"; wait $HP
tail -3 "$C"/logs/hbase-*-regionserver-*.out
"$HB/bin/hbase" master stop --shutDownCluster > /dev/null 2>&1
kill -0 "$RS" 2>/dev/null && { $JVM wait-exit "$RS" --timeout 120 >/dev/null || kill -9 "$RS"; }
MP=$(cat "$C"/pids/hbase-$USER-master.pid 2>/dev/null); [ -n "$MP" ] && { $JVM wait-exit "$MP" --timeout 60 >/dev/null || { "$HB/bin/hbase-daemon.sh" stop master; kill "$MP"; }; }
"$HB/bin/hbase-daemon.sh" stop zookeeper
sleep 3; ps -u "$USER" -o pid,args | grep -E '[p]roc_|[j]map' ; echo "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
mkdir -p "$D/logs"; mv "$C"/logs/* "$D/logs/"; rm -rf "${C:?}"/root "${C:?}"/wal "${C:?}"/tmp "${C:?}"/zk "${C:?}"/pids; mkdir -p "$C"/{root,wal,tmp,zk,pids,logs}
echo "=== diag-heap end $(date '+%F %T %Z') epoch $(date +%s)"
