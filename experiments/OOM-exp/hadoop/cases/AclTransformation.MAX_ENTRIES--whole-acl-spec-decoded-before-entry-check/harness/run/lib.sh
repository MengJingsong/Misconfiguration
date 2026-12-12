# B40 stage-2 helpers (sourced). Paths are under /tmp/yang-oom/runs/B40 (outside the repository).
. /tmp/yang-oom/env.sh
B40=/tmp/yang-oom/runs/B40
export HADOOP_HOME=$B40/dist
export PATH=$HADOOP_HOME/bin:$PATH
export HADOOP_HEAPSIZE_MAX=
unset HADOOP_HEAPSIZE HADOOP_CLASSPATH HADOOP_USER_CLASSPATH_FIRST
CP="$(hadoop classpath 2>/dev/null)"
# nn_start RUN XMX|default ACLS(true|false) OVERLAY(0|1) EXTRA_PROPS("k=v;k=v") DUMP(0|1)
nn_start() {
  local run=$1 xmx=$2 acls=$3 overlay=$4 extra=$5 dump=$6
  local R=$B40/runs/$run; rm -rf "$R"; mkdir -p $R/conf $R/name $R/logs
  cp -R $HADOOP_HOME/etc/hadoop/. $R/conf/
  local hsite="<property><name>dfs.namenode.name.dir</name><value>$R/name</value></property><property><name>dfs.namenode.http-address</name><value>localhost:9870</value></property><property><name>dfs.namenode.acls.enabled</name><value>$acls</value></property>"
  local IFS=';'; for kv in $extra; do [ -n "$kv" ] && hsite="$hsite<property><name>${kv%%=*}</name><value>${kv#*=}</value></property>"; done; unset IFS
  cat > $R/conf/core-site.xml <<X
<?xml version="1.0"?><configuration>
<property><name>fs.defaultFS</name><value>hdfs://localhost:8020</value></property>
<property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
X
  cat > $R/conf/hdfs-site.xml <<X
<?xml version="1.0"?><configuration>$hsite</configuration>
X
  export HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R
  local opts=""
  [ "$xmx" != default ] && opts="-Xmx$xmx"
  opts="$opts -Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
  [ "$dump" = 1 ] && opts="$opts -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
  export HADOOP_NAMENODE_OPTS="$opts"
  if [ "$overlay" = 1 ]; then export HADOOP_CLASSPATH=$B40/i1/oc127-i1.jar HADOOP_USER_CLASSPATH_FIRST=true; else unset HADOOP_CLASSPATH HADOOP_USER_CLASSPATH_FIRST; fi
  echo "$R" > $B40/runs/.current
  hdfs namenode -format -force -nonInteractive > $R/format.out 2>&1 || { echo "FORMAT FAILED"; return 1; }
  hdfs --daemon start namenode || { echo "START FAILED"; return 1; }
  # wait for safemode exit and RPC
  for i in $(seq 1 60); do hdfs dfsadmin -safemode get 2>/dev/null | grep -q OFF && break; sleep 1; done
  HADOOP_USER_NAME=$USER hdfs dfs -mkdir -p /user/mallory /user/victim && HADOOP_USER_NAME=$USER hdfs dfs -chown mallory /user/mallory && HADOOP_USER_NAME=$USER hdfs dfs -chown victim /user/victim
  for k in ipc.maximum.data.length ipc.server.read.threadpool.size ipc.server.handler.queue.size ipc.server.max.connections ipc.backoff.enable dfs.namenode.handler.count dfs.namenode.acls.enabled hadoop.security.authentication hadoop.security.authorization dfs.namenode.write-lock-reporting-threshold-ms; do echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/effective-conf.txt
  local pid; pid=$(cat $R/hadoop-$USER-namenode.pid 2>/dev/null); echo "$pid" > $R/nn.pid
  echo "NN pid $pid; flags: $($JAVA_HOME/bin/jcmd $pid VM.flags 2>/dev/null | tr ' ' '\n' | grep -E '^-XX:(\+|-)?(UseParallelGC|UseSerialGC|UseG1GC|MaxHeapSize|MaxNewSize)|^-Xmx' | tr '\n' ' ')" | tee $R/vmflags.txt
  # samplers (killed by nn_stop)
  ( while :; do date +%s; ps -o rss= -p $pid; sleep 1; done > $R/rss.txt 2>/dev/null ) &  echo $! > $R/s_rss.pid
  ( exec $JAVA_HOME/bin/jstat -gc $pid 1000 > $R/jstat.txt 2>/dev/null ) & echo $! > $R/s_jstat.pid
  ( while :; do date +%s; curl -s --max-time 3 'http://localhost:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020'; echo; sleep 5; done > $R/rpc.jsonl 2>/dev/null ) & echo $! > $R/s_rpc.pid
  ( while :; do date +%s; vm_stat | egrep 'Swapins|Swapouts|Pages free|Pages inactive|compressor|Pageouts'; sysctl vm.swapusage; sleep 10; done > $R/vm.txt 2>/dev/null ) & echo $! > $R/s_vm.pid
  echo started
}
# nn_stop RUN : stops samplers and NameNode, checks nothing left
nn_stop() {
  local R=$B40/runs/$1
  for f in $R/s_*.pid; do [ -f $f ] && kill $(cat $f) 2>/dev/null; done
  export HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R
  hdfs --daemon stop namenode 2>/dev/null
  sleep 3
  local left=$(ps -axo command | grep -E "java .*(namenode\.NameNode)" | grep -v grep | wc -l | tr -d " ")
  echo "after stop: NameNode processes=$left; jps: $(jps -l | grep -v Jps | tr '\n' ' ')"
}
# attacker/probe helpers
# probe_start RUN : NnProbe as user victim, -Xmx256m, writes probe.log
probe_start() { local R=$B40/runs/$1; ( HADOOP_USER_NAME=victim exec java -Xmx256m -cp $B40/build:$CP NnProbe hdfs://localhost:8020 > $R/probe.log 2>$R/probe.err ) & echo $! > $R/s_probe.pid; }
probe_stop() { local R=$B40/runs/$1; [ -f $R/s_probe.pid ] && kill $(cat $R/s_probe.pid) 2>/dev/null; true; }
# attack RUN ARGS... : AclFlood as mallory, -Xmx512m, output attacker.jsonl (blocking)
attack() { local R=$B40/runs/$1; shift; HADOOP_USER_NAME=mallory java -Xmx512m -cp $B40/build:$CP AclFlood --host localhost --port 8020 --user mallory --path /user/mallory "$@" > $R/attacker.jsonl 2> $R/attacker.err; }
