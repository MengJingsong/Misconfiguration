#!/bin/bash
# U31 step G (design §2.5, once, diagnostic; adapted from S1's golden.sh): format, NN (4 GiB, build only) + DN (2 GiB),
# users, build c/legal (10,000 one-byte blocks: 1 + one concat of 9,999, S1's BuildConcat) and w/wide (10,000 x 1 MiB,
# one output stream, no concat; B30's WriteWide), verify, saveNamespace, clean stop. Keeps golden/name and golden/data.
set -u
BASE=/mydata/jingsong-oom/U31; HN=$BASE/harness; P=${P:-64}
G=$BASE/golden
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
[ -e $G/name/current ] && { echo "$G exists"; exit 2; }
mkdir -p $G/{conf,logs,pids,tmp,name,data}
cp -a $BASE/dist-base $G/hadoop
HD=$G/hadoop
cp -r $HD/etc/hadoop/. $G/conf/
bash $HN/mkconf.sh $G/conf $H $G/name $G/data $G/tmp
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$G/conf HADOOP_LOG_DIR=$G/logs HADOOP_PID_DIR=$G/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
log() { echo "$(date +%s.%N | cut -c1-14) $(date '+%F %T') $*" | tee -a $G/g.log; }
ulimit -n 65536
log "G start H=$H P=$P ulimit -n $(ulimit -n) java $(java -version 2>&1 | head -1) hdfs jar $(sha256sum $HD/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar | cut -c1-16) common jar $(sha256sum $HD/share/hadoop/common/hadoop-common-3.4.2.jar | cut -c1-16)"
hdfs namenode -format -nonInteractive > $G/format.log 2>&1 || { log "format failed"; exit 3; }
HADOOP_HEAPSIZE_MAX=4g HDFS_NAMENODE_OPTS="-Xloggc:$G/gc-nn.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps" hdfs --daemon start namenode
HADOOP_HEAPSIZE_MAX=2g hdfs --daemon start datanode
timeout 300 hdfs dfsadmin -safemode wait >> $G/g.log 2>&1
hdfs dfs -mkdir -p /user/attacker/c /user/attacker/w /user/victim /tmp
hdfs dfs -chown -R attacker /user/attacker; hdfs dfs -chown victim /user/victim; hdfs dfs -chmod 1777 /tmp
hdfs dfs -ls -R /user >> $G/g.log 2>&1
CP=$HN:$(hadoop classpath)
log "build c/legal"
HADOOP_USER_NAME=attacker java -Xmx2g -cp $CP BuildConcat hdfs://$H:8020 /user/attacker/c legal 10000 9999 $P 3 > $G/build-legal.jsonl 2> $G/build-legal.err
log "build legal exit $? : $(tail -1 $G/build-legal.jsonl)"
log "build w/wide (10,000 x 1 MiB, one stream)"
HADOOP_USER_NAME=attacker java -Xmx1g -cp $CP WriteWide hdfs://$H:8020 /user/attacker/w/wide 10000 1048576 > $G/build-w.jsonl 2> $G/build-w.err
log "build wide exit $? : $(tail -1 $G/build-w.jsonl)"
hdfs dfs -ls -R /user > $G/ls.txt 2>&1
hdfs fsck /user/attacker/c/legal > $G/fsck-legal.txt 2>&1
hdfs fsck /user/attacker/w/wide > $G/fsck-wide.txt 2>&1
log "fsck legal: $(grep -E 'Status|Total blocks' $G/fsck-legal.txt | tr -s ' \n' ' ') wide: $(grep -E 'Status|Total blocks' $G/fsck-wide.txt | tr -s ' \n' ' ')"
curl -s "http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystem" | grep -E '"(BlocksTotal|MissingBlocks|FilesTotal|CorruptBlocks|UnderReplicatedBlocks)"' > $G/fsn.txt
log "fsn: $(tr -s ' \n' ' ' < $G/fsn.txt)"
log "limit errors in NN log: $(grep -c 'maximum number of blocks' $G/logs/hadoop-*-namenode-*.log)"
hdfs dfsadmin -safemode enter >> $G/g.log 2>&1
hdfs dfsadmin -saveNamespace >> $G/g.log 2>&1
hdfs dfsadmin -safemode leave >> $G/g.log 2>&1
hdfs --daemon stop datanode; hdfs --daemon stop namenode
sleep 3
rm -rf "${G:?}"/hadoop
log "G done; name $(du -sh $G/name | cut -f1) data $(du -sh $G/data | cut -f1); leftover $(ps -u $(id -un) -o args= | grep -c -E '[N]ameNode|[D]ataNode|[B]uildConcat|[W]riteWide')"
