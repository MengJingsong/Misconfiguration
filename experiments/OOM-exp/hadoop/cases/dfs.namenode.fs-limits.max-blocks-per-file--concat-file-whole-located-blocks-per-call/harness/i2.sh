#!/bin/bash
# B9 I2 (design §2.8, supporting; amendment A1.4): diagnostic build 2 (concat checks max-blocks-per-file). Fresh format,
# NN 8 GiB + DN, the builder as G (batches of 10,000) -> the first concat past 10,000 blocks must fail with DIAG-I2;
# then the NN restarted at 2 GiB and --op loc --c 10 --n <file length> for 300 s with the probe.
set -u
BASE=/mydata/jingsong-oom/B9; HN=$BASE/harness; R=$BASE/runs/i2
J8=/usr/lib/jvm/java-8-openjdk-amd64; H=$(hostname -f)
[ -e $R ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,name,data}
cp -a $BASE/dist-i2 $R/hadoop; HD=$R/hadoop
cp -r $HD/etc/hadoop/. $R/conf/
bash $HN/mkconf.sh $R/conf $H $R/name $R/data $R/tmp
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
ulimit -n 65536
log() { echo "$(date +%s.%N | cut -c1-14) $*" | tee -a $R/run.log; }
sha256sum $HD/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar | cut -c1-16 > $R/hdfs-jar.sha
log "I2 start (build 2, jar $(cat $R/hdfs-jar.sha))"
hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "format failed"; exit 3; }
HADOOP_HEAPSIZE_MAX=8g hdfs --daemon start namenode
HADOOP_HEAPSIZE_MAX=4g hdfs --daemon start datanode
timeout 300 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
hdfs dfs -mkdir -p /user/attacker/b /user/victim; hdfs dfs -chown -R attacker /user/attacker; hdfs dfs -chown victim /user/victim
CP=$HN:$(hadoop classpath)
HADOOP_USER_NAME=attacker java -Xmx2g -cp $CP BuildConcat hdfs://$H:8020 /user/attacker/b big 30001 10000 128 3 > $R/build.jsonl 2> $R/build.err
log "builder exit $?: $(grep -E 'batch|stop' $R/build.jsonl | cut -c1-400 | tr '\n' ' ')"
hdfs dfs -ls /user/attacker/b > $R/ls.txt 2>&1
LEN=$(hdfs dfs -stat %b /user/attacker/b/big)
log "big length (= blocks) $LEN; DIAG-I2 lines in NN log: $(grep -c DIAG-I2 $R/logs/hadoop-*-namenode-*.log)"
hdfs dfs -rm -r -skipTrash '/user/attacker/b/s*' > /dev/null 2>&1
hdfs dfsadmin -safemode enter > /dev/null 2>&1; hdfs dfsadmin -saveNamespace > /dev/null 2>&1; hdfs dfsadmin -safemode leave > /dev/null 2>&1
hdfs --daemon stop namenode; sleep 3
HADOOP_HEAPSIZE_MAX=2g HDFS_NAMENODE_OPTS="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime" hdfs --daemon start namenode
sleep 3; PID=$(cat $R/pids/hadoop-*-namenode.pid)
timeout 300 hdfs dfsadmin -safemode wait >> $R/safemode.log 2>&1
NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log); NNOUT=${NNLOG%.log}.out
HADOOP_USER_NAME=victim java -Xmx256m -cp $CP NnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
sleep 30
log "attacker start: --op loc --c 10 --n $LEN, 300 s, NN heap 2 GiB (pid $PID)"
java -Xmx2g -cp $CP LocFlood --host $H --port 8020 --op loc --path /user/attacker/b/big --c 10 --n $LEN --duration 300 > $R/attack-main.jsonl 2> $R/attack-main.err
log "attacker done: calls $(grep -c '"call"' $R/attack-main.jsonl), non-SUCCESS $(grep '"call"' $R/attack-main.jsonl | grep -vc SUCCESS), first: $(grep -m1 decoded $R/attack-main.jsonl | cut -c1-200)"
sleep 10
log "OOM in NN log/.out: $(grep -c OutOfMemoryError $NNLOG) / $(grep -c OutOfMemoryError $NNOUT); NN alive: $([ -e /proc/$PID ] && echo yes || echo no)"
timeout 60 jcmd $PID GC.class_histogram > $R/histo-end.txt 2>&1; log "histo-end $(tail -1 $R/histo-end.txt)"
kill $PROBE $JST 2>/dev/null
log "probe: $(awk '{print $3}' $R/probe.log | sort | uniq -c | tr '\n' ' ')"
grep -m3 -n DIAG-I2 $NNLOG | cut -c1-300 > $R/diag-i2.txt
hdfs --daemon stop datanode; hdfs --daemon stop namenode; sleep 3
pkill -9 -f "$R/conf" 2>/dev/null
python3 -I $HN/gcstw.py $R > $R/gcstw.txt 2>&1
rm -rf $R/hadoop $R/name $R/data $R/tmp
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[N]nProbe|[L]ocFlood' | grep -c .)"
