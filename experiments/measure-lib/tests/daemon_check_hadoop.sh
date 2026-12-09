#!/usr/bin/env bash
# daemon_check_hadoop.sh NODE : measure-lib against a real Hadoop 3.4.2 NameNode (JDK 8) with a known answer.
# Under the node lock; data in /mydata/jingsong-measure/nn (deleted at the end); nothing left running.
# Known answer: after format + mkdir /t + 100 empty files, FSNamesystem FilesTotal = 102 (root, /t, 100 files).
set -uo pipefail
N=$1
LIBT=$(cd "$(dirname "$0")" && pwd); LIB=$(dirname "$LIBT")
OUT=$LIBT/results/$N-$(date +%F); mkdir -p "$OUT"
ssh "$N" "mkdir /mydata/s4/NODE-LOCK && echo 'jingsong measure-lib daemon check $(date)' > /mydata/s4/NODE-LOCK/owner" || exit 1
trap 'ssh "$N" "rm -rf /mydata/s4/NODE-LOCK"' EXIT
ssh "$N" "bash -s" > "$OUT/daemon-hadoop-namenode.txt" 2>&1 <<REMOTE
set -u
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; unset HADOOP_HOME
R=/mydata/jingsong-measure/nn; sudo mkdir -p /mydata/jingsong-measure; sudo chown \$USER /mydata/jingsong-measure
rm -rf "\${R:?}"; mkdir -p \$R/conf \$R/logs \$R/pids \$R/name
cp -r /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 \$R/hadoop
H=\$R/hadoop; cp \$H/etc/hadoop/* \$R/conf/ 2>/dev/null
cat > \$R/conf/core-site.xml <<X
<configuration><property><name>fs.defaultFS</name><value>hdfs://localhost:8020</value></property></configuration>
X
cat > \$R/conf/hdfs-site.xml <<X
<configuration><property><name>dfs.namenode.name.dir</name><value>file://\$R/name</value></property></configuration>
X
export HADOOP_CONF_DIR=\$R/conf HADOOP_LOG_DIR=\$R/logs HADOOP_PID_DIR=\$R/pids
export HDFS_NAMENODE_OPTS="-Xms1g -Xmx1g -XX:NativeMemoryTracking=summary"
\$H/bin/hdfs namenode -format -nonInteractive > \$R/logs/format.out 2>&1; echo "format exit \$?"
\$H/bin/hdfs --daemon start namenode
echo "ready: \$(python3 $LIB/jvm.py ready hadoop namenode --timeout 120 | tr -d '\n ')"
PID=\$(python3 -c "import sys;sys.path.insert(0,'$LIB');import jvm;print(jvm.pids('server.namenode.NameNode')[0])")
echo "pid \$PID (pid file \$(cat \$R/pids/*namenode.pid))"
python3 $LIB/jvm.py direct \$PID > /dev/null   # warm-up: local agent
\$H/bin/hdfs dfs -mkdir /t && \$H/bin/hdfs dfs -touchz \$(for i in \$(seq 1 100); do printf '/t/f%d ' \$i; done); echo "client exit \$?"
echo "--- poll FilesTotal 1 s x 15 s (metrics2 cache: expect a step to 102 within ~10 s)"
python3 $LIB/jvm.py poll \$PID 1000 15 'Hadoop:service=NameNode,name=FSNamesystem#FilesTotal' 'java.lang:type=Memory#HeapMemoryUsage.used'
echo "--- jmx get"; python3 $LIB/jvm.py jmx \$PID 'Hadoop:service=NameNode,name=FSNamesystem' FilesTotal | tr -d '\n '; echo
echo "--- http-jmx FilesTotal"; python3 $LIB/jvm.py http-jmx 'http://localhost:9870/jmx' 'Hadoop:service=NameNode,name=FSNamesystem' | python3 -c "import json,sys;print(json.load(sys.stdin)['beans'][0]['FilesTotal'])"
echo "--- snapshot"; python3 $LIB/jvm.py snapshot \$PID --classes org.apache.hadoop.hdfs.server.namenode.INodeFile | python3 -c "
import json,sys;d=json.load(sys.stdin)
print('live_bytes',d['heap']['live_bytes'],'INodeFile',d['heap']['classes']['org.apache.hadoop.hdfs.server.namenode.INodeFile']['instances'],
 'nmt_internal',d['direct']['nmt'].get('Internal',{}).get('committed'),'bufferpool_direct',d['direct']['bufferpool_direct'].get('MemoryUsed'),
 'RssAnon',d['proc']['RssAnon'],'hist_s',d['heap']['seconds'])"
\$H/bin/hdfs --daemon stop namenode
echo "wait-exit: \$(python3 $LIB/jvm.py wait-exit \$PID --timeout 120 | tr -d '\n ')"
echo "--- leftovers (not piped: pipeline siblings would be reported)"; python3 $LIB/jvm.py leftovers --ports 8020,9870 > \$R/../leftovers.json; echo "exit \$?"; cat \$R/../leftovers.json
rm -rf "\${R:?}"; sudo rm -rf /mydata/jingsong-measure
REMOTE
cat "$OUT/daemon-hadoop-namenode.txt"
