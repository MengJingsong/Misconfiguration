#!/usr/bin/env bash
# Cluster tier (B3, as amended A7-A10) for MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous. Runs ON pc75.
# Usage: cluster-run.sh <harness-dir>
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; unset HADOOP_HOME
export PATH=$JAVA_HOME/bin:$(echo "$PATH" | tr ':' '\n' | grep -v hadoop | paste -sd:)
HD=$1; RF=/mydata/jingsong-s4-hbase/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE-run1; H=$RF/hbase; C=$RF/cluster
export HBASE_CONF_DIR=$RF/conf HBASE_LOG_DIR=$RF/logs HBASE_PID_DIR=$RF/pids
echo "== $(date) (node clock) host $(hostname -s); which hadoop: $(command -v hadoop || echo none)"
grep -q 'o16' /mydata/s4/NODE-LOCK/owner || { echo "LOCK NOT o16"; exit 2; }
if [ "$(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)" != 0 ]; then echo "JAVA RUNNING"; ps -eo user,pid,cmd | grep '[j]ava' | cut -c1-200; exit 2; fi
if ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; then echo "PORTS BUSY"; exit 2; fi
mkdir -p $RF/{hbase-root,hbase-wal,hbase-tmp,zk,logs,pids} $C; df -h /mydata | tail -1
# step 2: configuration (B3a, A7)
cp "$HD/hbase-site.xml" $RF/conf/hbase-site.xml
cat "$HD/hbase-env.append.sh" >> $RF/conf/hbase-env.sh
cat "$HD/log4j2-server.append.properties" >> $RF/conf/log4j2.properties
cp "$HD/log4j2-client.properties" $RF/conf-client-log4j2.properties
md5sum $RF/conf/hbase-site.xml $RF/conf/hbase-env.sh $RF/conf/log4j2.properties $RF/bigchal/bigchal.jar
# step 3: start
t0=$(date +%s); $H/bin/start-hbase.sh
for i in $(seq 1 180); do grep -q 'Master has completed initialization' $RF/logs/*master*.log 2>/dev/null && break; sleep 1; done
MPID=$(cat $RF/pids/hbase-$USER-master.pid); echo "master pid $MPID; initialised after $(( $(date +%s) - t0 )) s: $(grep -c 'Master has completed initialization' $RF/logs/*master*.log)"
ps -o args= -p $MPID | tr ' ' '\n' | grep -E '^-Xm|^-XX:\+Use.*GC|MaxDirect' | sed 's/^/  master cmdline: /'
# step 4: preflight
echo "status" | $H/bin/hbase shell -n > $C/status.out 2>&1; echo "shell exit $?"; grep -E 'servers|active master' $C/status.out | head -5
echo "server SASL reads so far: $(grep -c 'Read input token of size' $RF/logs/*master*.log)"; grep -m3 'Read input token of size' $RF/logs/*master*.log | cut -c1-220
# step 5: probe command (A8: shaded-client classpath + bigchal.jar + log4j; A10: blocking arm direct ceiling)
CP="$(ls $H/lib/client-facing-thirdparty/log4j-*.jar | paste -sd:):$RF/bigchal/bigchal.jar:$($H/bin/hbase classpath)"
JBASE="-Xms512m -Xmx512m -XX:+UseG1GC -XX:G1HeapRegionSize=1m -Dorg.apache.hbase.thirdparty.io.netty.allocator.type=unpooled -Dlog4j2.configurationFile=$RF/conf-client-log4j2.properties"
probe() {
  local impl=$1; local dm=16m; [ "$impl" = blocking ] && dm=512m
  echo "RUN $(date +%T.%N | cut -c1-12) $* -XX:MaxDirectMemorySize=$dm"
  echo "=== RUN $(date +%T) $*" >> $C/probe.stderr
  timeout 300 $JAVA_HOME/bin/java $JBASE -XX:MaxDirectMemorySize=$dm -cp "$CP" bigchal.SaslProbe "$@" 2>>$C/probe.stderr | grep -aE '^(WARMUP|ENV|PROBE)' | cut -c1-3000
}
# step 6: matrix, 3 repetitions, >= 3 s between runs
for r in 1 2 3; do
  echo "REP $r"
  for n in 524288 1048576 1048577 8388608 134217728; do probe netty challenge $n; sleep 3; done
  for n in 1048577 8388608 134217728; do probe blocking challenge $n; sleep 3; done
  for m in 524288 1048577 8388608; do probe netty error $m; sleep 3; done
  probe blocking error 8388608; sleep 3
done 2>&1 | tee $C/cluster-readings.txt
# step 7: server-side record of what was sent (A9: grep -o instead of the awk field positions)
ls -la $RF/logs/ | tee $C/logs-ls.txt
cat $RF/logs/*master*.log* | grep -ao 'Will send token of size [0-9]*' | sort | uniq -c | tee $C/server-sent.txt
echo "SASL error entries: $(cat $RF/logs/*master*.log* | grep -ac 'Error when doing SASL handshade')" | tee $C/server-errors.txt
cat $RF/logs/*master*.log* | grep -ao 'SaslException: x*' | awk '{print length($2)}' | sort -n | uniq -c | tee -a $C/server-errors.txt
for p in 16010 16030; do curl -s "http://localhost:$p/jmx?qry=Hadoop:service=HBase,name=*,sub=IPC" | grep -iE '"authentication(successes|failures|fallbacks)"' | sed "s/^/  jmx $p /"; done | tee $C/jmx-auth.txt
du -sh $RF/logs | tee -a $C/server-errors.txt
# step 8: stop and check
$H/bin/stop-hbase.sh > $C/stop.out 2>&1
for i in $(seq 1 120); do kill -0 $MPID 2>/dev/null || break; sleep 1; done
sleep 2
echo "== after stop: java of all users: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); ports: $(ss -ltn | grep -cE ':(2181|16000|16010|16020|16030)\b')"
echo "== done $(date)"
