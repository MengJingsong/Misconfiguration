#!/usr/bin/env bash
# HBase stage-4 smoke test on one node (environment.md §4): standalone, then pseudo-distributed (local-FS rootdir), each
# with the shipped conf/ except hbase.tmp.dir (and hbase.cluster.distributed=true for the second); create a table,
# put/get one row with `hbase shell -n`, record the resolved heap, stop, check no java is left. Takes the node lock.
# Usage (from the session node): ssh pcNN bash -s < smoke-test.sh      Output dir on the node: /mydata/jingsong-s4-hbase/smoke
set -euo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
R=/mydata/jingsong-s4-hbase; H=$R/hbase-2.6.7; S=$R/smoke; LOCK=/mydata/s4/NODE-LOCK
mkdir "$LOCK" || { echo "LOCK HELD: $(cat $LOCK/owner)"; exit 2; }
trap 'rm -rf "$LOCK"' EXIT
echo "jingsong-hbase-s4-smoke $(date)" > "$LOCK/owner"
echo "node $(hostname -s); which hadoop: $(command -v hadoop || echo none)"
if ss -ltn | grep -E ':(2181|16000|16010|16020|16030|16100)\b'; then echo "PORTS BUSY"; exit 1; fi
rm -rf "$S"; mkdir -p "$S"
OPS="create 'smoke','cf'
put 'smoke','r1','cf:q','v1'
get 'smoke','r1'
scan 'smoke'"
wait_gone() { for i in $(seq 1 120); do kill -0 "$1" 2>/dev/null || return 0; sleep 1; done; echo "pid $1 still alive"; return 1; }
heap() { local p=$1 n=$2
  ps -o args= -p "$p" | tr ' ' '\n' | grep -E '^-Xm|^-XX:\+Use.*GC' | sed "s/^/  $n cmdline: /" || echo "  $n cmdline: no -Xmx/-Xms/GC flag"
  $JAVA_HOME/bin/jinfo -flag MaxHeapSize "$p" | sed "s/^/  $n /"
  $JAVA_HOME/bin/jcmd "$p" VM.flags | tail -n +2 | tr ' ' '\n' | grep -E 'MaxHeapSize|InitialHeapSize|Use.*GC|MaxDirect' | sed "s/^/  $n VM.flags /"; }

echo "=== standalone"
M=$S/standalone; cp -r "$H/conf" "$M-conf"
sed -i "s#<value>./tmp</value>#<value>$M/tmp</value>#" "$M-conf/hbase-site.xml"
grep -A1 'hbase.tmp.dir\|cluster.distributed' "$M-conf/hbase-site.xml" | grep value | sed 's/^ */  site: /'
export HBASE_CONF_DIR=$M-conf HBASE_LOG_DIR=$M/logs HBASE_PID_DIR=$M/pids
t0=$(date +%s); "$H/bin/start-hbase.sh"
pid=$(cat "$M/pids/hbase-$USER-master.pid")
for i in $(seq 1 120); do grep -q 'Master has completed initialization' "$M"/logs/*master*.log 2>/dev/null && break; sleep 1; done
echo "  master pid $pid initialised after $(( $(date +%s) - t0 )) s"; heap "$pid" master
echo "$OPS" | "$H/bin/hbase" shell -n > "$M/shell.out" 2>&1 && echo "  shell exit 0" || { echo "  SHELL FAILED"; tail -20 "$M/shell.out"; }
grep -E 'value=v1|row\(s\)|Created table' "$M/shell.out" | sed 's/^/  shell: /'
"$H/bin/stop-hbase.sh" > "$M/stop.out" 2>&1; wait_gone "$pid"
echo "  java left: $(pgrep -u "$USER" -c java || true)"

echo "=== pseudo-distributed (local FS rootdir)"
P=$S/pseudo; cp -r "$H/conf" "$P-conf"
sed -i "s#<value>./tmp</value>#<value>$P/tmp</value>#; /hbase.cluster.distributed/{n;s#<value>false</value>#<value>true</value>#}" "$P-conf/hbase-site.xml"
grep -A1 'hbase.tmp.dir\|cluster.distributed' "$P-conf/hbase-site.xml" | grep value | sed 's/^ */  site: /'
export HBASE_CONF_DIR=$P-conf HBASE_LOG_DIR=$P/logs HBASE_PID_DIR=$P/pids
t0=$(date +%s)
for d in zookeeper master regionserver; do "$H/bin/hbase-daemon.sh" start $d; done
for i in $(seq 1 180); do grep -q 'Master has completed initialization' "$P"/logs/*master*.log 2>/dev/null && break; sleep 1; done
echo "  initialised after $(( $(date +%s) - t0 )) s"
for d in zookeeper master regionserver; do p=$(cat "$P/pids/hbase-$USER-$d.pid"); echo "  $d pid $p"; heap "$p" $d; done
echo "$OPS" | "$H/bin/hbase" shell -n > "$P/shell.out" 2>&1 && echo "  shell exit 0" || { echo "  SHELL FAILED"; tail -20 "$P/shell.out"; }
grep -E 'value=v1|row\(s\)|Created table' "$P/shell.out" | sed 's/^/  shell: /'
mp=$(cat "$P/pids/hbase-$USER-master.pid"); rp=$(cat "$P/pids/hbase-$USER-regionserver.pid"); zp=$(cat "$P/pids/hbase-$USER-zookeeper.pid")
"$H/bin/hbase" master stop --shutDownCluster > "$P/stop.out" 2>&1; wait_gone "$mp"; wait_gone "$rp"
"$H/bin/hbase-daemon.sh" stop zookeeper; wait_gone "$zp"
sleep 2
echo "=== after: java processes of $USER: $(pgrep -u "$USER" -c java || true); ports: $(ss -ltn | grep -cE ':(2181|16000|16010|16020|16030)\b' || true)"
du -sh "$R"/hbase-base "$R"/hbase-2.6.7 "$S" ~/.m2/repository/org/apache/hbase 2>/dev/null
