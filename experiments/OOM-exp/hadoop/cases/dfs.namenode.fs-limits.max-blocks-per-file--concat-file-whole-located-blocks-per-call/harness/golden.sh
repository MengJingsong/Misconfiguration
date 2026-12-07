#!/bin/bash
# B9 step G (design §2.5, once, diagnostic): format, NN (8 GiB, build only) + DN, users, build big (2^20 one-byte blocks)
# and legal (10,000), verify (RESUME=1: daemons already up, continue the builds; the builder resumes from the file length)
#, saveNamespace, clean stop. Keeps golden/name and golden/data. Log: golden/g.log
set -u
BASE=/mydata/jingsong-oom/B9; HN=$BASE/harness; G=$BASE/golden
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
TOTAL=${TOTAL:-1048576}; P=${P:-128}
mkdir -p $G/{conf,logs,pids,tmp,name,data}
[ -e $G/hadoop ] || cp -a $BASE/dist-base $G/hadoop
HD=$G/hadoop
cp -r $HD/etc/hadoop/. $G/conf/
bash $HN/mkconf.sh $G/conf $H $G/name $G/data $G/tmp
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$G/conf HADOOP_LOG_DIR=$G/logs HADOOP_PID_DIR=$G/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
log() { echo "$(date +%s.%N | cut -c1-14) $(date '+%F %T') $*" | tee -a $G/g.log; }
ulimit -n 65536
log "G start H=$H TOTAL=$TOTAL P=$P ulimit -n $(ulimit -n)"
RESUME=${RESUME:-0}
if [ $RESUME = 0 ]; then
hdfs namenode -format -nonInteractive > $G/format.log 2>&1 || { log "format failed"; exit 3; }
HADOOP_HEAPSIZE_MAX=8g HDFS_NAMENODE_OPTS="-Xloggc:$G/gc-nn.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps" hdfs --daemon start namenode
HADOOP_HEAPSIZE_MAX=4g hdfs --daemon start datanode
timeout 300 hdfs dfsadmin -safemode wait >> $G/g.log 2>&1
hdfs dfs -mkdir -p /user/attacker/b /user/attacker/c /user/victim /tmp
hdfs dfs -chown -R attacker /user/attacker; hdfs dfs -chown victim /user/victim; hdfs dfs -chmod 1777 /tmp
hdfs dfs -ls -R /user >> $G/g.log 2>&1
fi
CP=$HN:$(hadoop classpath)
log "build big"
HADOOP_USER_NAME=attacker java -Xmx8g -cp $CP BuildConcat hdfs://$H:8020 /user/attacker/b big $TOTAL 10000 $P 3 >> $G/build-big.jsonl 2>> $G/build-big.err
log "build big exit $? : $(tail -1 $G/build-big.jsonl)"
log "build legal"
HADOOP_USER_NAME=attacker java -Xmx2g -cp $CP BuildConcat hdfs://$H:8020 /user/attacker/c legal 10000 1000 $P 3 > $G/build-legal.jsonl 2> $G/build-legal.err
log "build legal exit $? : $(tail -1 $G/build-legal.jsonl)"
hdfs dfs -ls -R /user > $G/ls.txt 2>&1
hdfs fsck /user/attacker/c/legal > $G/fsck-legal.txt 2>&1
curl -s "http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystem" | grep -E '"(BlocksTotal|MissingBlocks|FilesTotal|CorruptBlocks|UnderReplicatedBlocks)"' > $G/fsn.txt
log "fsn: $(tr -s ' \n' ' ' < $G/fsn.txt)"
hdfs dfsadmin -safemode enter >> $G/g.log 2>&1
hdfs dfsadmin -saveNamespace >> $G/g.log 2>&1
hdfs dfsadmin -safemode leave >> $G/g.log 2>&1
hdfs --daemon stop datanode; hdfs --daemon stop namenode
sleep 3
log "G done; name $(du -sh $G/name | cut -f1) data $(du -sh $G/data | cut -f1); leftover $(ps -u $(id -un) -o args= | grep -c -E '[N]ameNode|[D]ataNode|[B]uildConcat')"
