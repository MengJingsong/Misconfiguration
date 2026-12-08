#!/bin/bash
# B3d sampler as amended by A6: RUN from the environment, JDK 8 jcmd, two loops (histogram ~1 s, JMX every 2 s).
# usage: RUN=... JAVA_HOME=... sample.sh <clientpid> <run-id>
PID=$1; RUN_ID=$2; OUT=$RUN/out
JCMD=$JAVA_HOME/bin/jcmd
jmxloop() {
  while kill -0 $PID 2>/dev/null; do
    ts=$(date +%s.%N)
    curl -s 'http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC' \
     | python3 -I -c 'import sys,json;b=json.load(sys.stdin)["beans"][0];print(b["RequestSize_max"],b["RequestSize_num_ops"],b["receivedBytes"],b["ProcessCallTime_max"],b["QueueCallTime_max"])' \
     | sed "s/^/$ts /" >> $OUT/$RUN_ID.jmx
    sleep 2
  done
}
jmxloop &
JP=$!
while kill -0 $PID 2>/dev/null; do
  ts=$(date +%s.%N)
  n=$($JCMD $PID GC.class_histogram 2>/dev/null | awk '$4=="org.apache.hadoop.hbase.client.Put"{print $2}')
  echo "$ts ${n:-0}" >> $OUT/$RUN_ID.puts
  sleep 1
done
wait $JP
