#!/usr/bin/env bash
# daemon_check_hbase.sh NODE : measure-lib against a real HBase 2.6.7 RegionServer (pseudo-distributed, JDK 8) with a
# known answer. Under the node lock; data in /mydata/jingsong-measure/hb (deleted at the end); nothing left running.
# Known answer: after `create 't','cf'` the single RegionServer hosts exactly 3 regions (hbase:meta, hbase:namespace, t):
# live org.apache.hadoop.hbase.regionserver.HRegion instances = 3 and JMX regionCount = 3.
set -uo pipefail
N=$1
LIBT=$(cd "$(dirname "$0")" && pwd); LIB=$(dirname "$LIBT")
OUT=$LIBT/results/$N-$(date +%F); mkdir -p "$OUT"
ssh "$N" "mkdir /mydata/s4/NODE-LOCK && echo 'jingsong measure-lib hbase daemon check $(date)' > /mydata/s4/NODE-LOCK/owner" || exit 1
trap 'ssh "$N" "rm -rf /mydata/s4/NODE-LOCK"' EXIT
ssh "$N" "bash -s" > "$OUT/daemon-hbase-regionserver.txt" 2>&1 <<REMOTE
set -u
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; unset HADOOP_HOME
if ss -ltn | grep -qE ':(2181|16000|16010|16020|16030)\b'; then echo "PORTS BUSY"; exit 1; fi
sudo mkdir -p /mydata/jingsong-measure; sudo chown \$USER /mydata/jingsong-measure
R=/mydata/jingsong-measure/hb; rm -rf "\${R:?}"; mkdir -p \$R
H=/mydata/jingsong-s4-hbase/hbase-2.6.7; cp -r \$H/conf \$R/conf
sed -i "s#<value>./tmp</value>#<value>\$R/tmp</value>#; /hbase.cluster.distributed/{n;s#<value>false</value>#<value>true</value>#}" \$R/conf/hbase-site.xml
export HBASE_CONF_DIR=\$R/conf HBASE_LOG_DIR=\$R/logs HBASE_PID_DIR=\$R/pids
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:NativeMemoryTracking=summary"
for d in zookeeper master regionserver; do \$H/bin/hbase-daemon.sh start \$d > /dev/null; done
echo "ready master: \$(python3 $LIB/jvm.py ready hbase master --timeout 180 | tr -d '\n ')"
echo "ready regionserver: \$(python3 $LIB/jvm.py ready hbase regionserver --timeout 180 | tr -d '\n ')"
python3 $LIB/jvm.py wait-log \$R/logs/hbase-\$USER-master-\$(hostname).log 'Master has completed initialization' --timeout 180 | tr -d '\n '; echo
RS=\$(python3 -c "import sys;sys.path.insert(0,'$LIB');import jvm;print(jvm.pids('regionserver.HRegionServer')[0])")
echo "rs pid \$RS (pid file \$(cat \$R/pids/hbase-\$USER-regionserver.pid))"
python3 $LIB/jvm.py direct \$RS > /dev/null   # warm-up: local agent
python3 $LIB/jvm.py poll \$RS 1000 60 'Hadoop:service=HBase,name=RegionServer,sub=Server#regionCount' > \$R/poll.tsv &
PP=\$!
printf "create 't','cf'\nput 't','r1','cf:q','v1'\nget 't','r1'\n" | \$H/bin/hbase shell -n > \$R/shell.out 2>&1; echo "shell exit \$?"
wait \$PP
echo "--- poll regionCount 1 s x 60 s (create issued at the start)"; cat \$R/poll.tsv
echo "--- jmx get"; python3 $LIB/jvm.py jmx \$RS 'Hadoop:service=HBase,name=RegionServer,sub=Server' regionCount | tr -d '\n '; echo
echo "--- http-jmx regionCount"; python3 $LIB/jvm.py http-jmx 'http://localhost:16030/jmx' 'Hadoop:service=HBase,name=RegionServer,sub=Server' | python3 -c "import json,sys;print(json.load(sys.stdin)['beans'][0]['regionCount'])"
echo "--- snapshot"; python3 $LIB/jvm.py snapshot \$RS --classes org.apache.hadoop.hbase.regionserver.HRegion,org.apache.hadoop.hbase.regionserver.HStore | python3 -c "
import json,sys;d=json.load(sys.stdin);c=d['heap']['classes']
print('live_bytes',d['heap']['live_bytes'],'HRegion',c['org.apache.hadoop.hbase.regionserver.HRegion']['instances'],
 'HStore',c['org.apache.hadoop.hbase.regionserver.HStore']['instances'],
 'nmt_internal',d['direct']['nmt'].get('Internal',{}).get('committed'),'bufferpool_direct',d['direct']['bufferpool_direct'].get('MemoryUsed'),
 'RssAnon',d['proc']['RssAnon'],'hist_s',d['heap']['seconds'])"
MP=\$(cat \$R/pids/hbase-\$USER-master.pid); ZP=\$(cat \$R/pids/hbase-\$USER-zookeeper.pid)
\$H/bin/hbase master stop --shutDownCluster > \$R/stop.out 2>&1
echo "wait-exit master: \$(python3 $LIB/jvm.py wait-exit \$MP --timeout 180 | tr -d '\n ')"
echo "wait-exit regionserver: \$(python3 $LIB/jvm.py wait-exit \$RS --timeout 180 | tr -d '\n ')"
\$H/bin/hbase-daemon.sh stop zookeeper > /dev/null
echo "wait-exit zookeeper: \$(python3 $LIB/jvm.py wait-exit \$ZP --timeout 120 | tr -d '\n ')"
echo "--- leftovers (not piped)"; python3 $LIB/jvm.py leftovers --ports 2181,16000,16010,16020,16030 > /mydata/jingsong-measure/leftovers.json; echo "exit \$?"; cat /mydata/jingsong-measure/leftovers.json
rm -rf "\${R:?}"; sudo rm -rf /mydata/jingsong-measure
REMOTE
cat "$OUT/daemon-hbase-regionserver.txt"
