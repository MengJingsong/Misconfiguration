#!/bin/bash
# S1 step G (design §2.5, once, diagnostic; adapted from B9's golden.sh): format, NN (4 GiB, build only) + DN (2 GiB),
# users, build big (N = 49,152 one-byte blocks: 1 + 4 x 10,000 + 9,151) and legal (10,000: 1 + 9,999), verify,
# saveNamespace, clean stop. Keeps <GNAME>/name and <GNAME>/data. Log: <GNAME>/g.log
# Env: GNAME (golden) DIST (base) BIGBATCH (10000) TOTAL (49152) P (64). Arm I2: GNAME=golden-i2 DIST=i2 BIGBATCH=9999.
set -u
BASE=/mydata/jingsong-oom/S1; HN=$BASE/harness
GNAME=${GNAME:-golden}; DIST=${DIST:-base}; BIGBATCH=${BIGBATCH:-10000}; TOTAL=${TOTAL:-49152}; P=${P:-64}
G=$BASE/$GNAME
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
[ -e $G/name/current ] && { echo "$G exists"; exit 2; }
mkdir -p $G/{conf,logs,pids,tmp,name,data}
[ -e $G/hadoop ] || cp -a $BASE/dist-$DIST $G/hadoop
HD=$G/hadoop
cp -r $HD/etc/hadoop/. $G/conf/
bash $HN/mkconf.sh $G/conf $H $G/name $G/data $G/tmp
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$G/conf HADOOP_LOG_DIR=$G/logs HADOOP_PID_DIR=$G/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
log() { echo "$(date +%s.%N | cut -c1-14) $(date '+%F %T') $*" | tee -a $G/g.log; }
ulimit -n 65536
log "G start GNAME=$GNAME DIST=$DIST H=$H TOTAL=$TOTAL BIGBATCH=$BIGBATCH P=$P ulimit -n $(ulimit -n) hdfs jar $(sha256sum $HD/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar | cut -c1-16)"
hdfs namenode -format -nonInteractive > $G/format.log 2>&1 || { log "format failed"; exit 3; }
HADOOP_HEAPSIZE_MAX=4g HDFS_NAMENODE_OPTS="-Xloggc:$G/gc-nn.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps" hdfs --daemon start namenode
HADOOP_HEAPSIZE_MAX=2g hdfs --daemon start datanode
timeout 300 hdfs dfsadmin -safemode wait >> $G/g.log 2>&1
hdfs dfs -mkdir -p /user/attacker/b /user/attacker/c /user/victim /tmp
hdfs dfs -chown -R attacker /user/attacker; hdfs dfs -chown victim /user/victim; hdfs dfs -chmod 1777 /tmp
hdfs dfs -ls -R /user >> $G/g.log 2>&1
CP=$HN:$(hadoop classpath)
log "build big"
HADOOP_USER_NAME=attacker java -Xmx4g -cp $CP BuildConcat hdfs://$H:8020 /user/attacker/b big $TOTAL $BIGBATCH $P 3 > $G/build-big.jsonl 2> $G/build-big.err
log "build big exit $? : $(tail -1 $G/build-big.jsonl)"
log "build legal"
HADOOP_USER_NAME=attacker java -Xmx2g -cp $CP BuildConcat hdfs://$H:8020 /user/attacker/c legal 10000 9999 $P 3 > $G/build-legal.jsonl 2> $G/build-legal.err
log "build legal exit $? : $(tail -1 $G/build-legal.jsonl)"
hdfs dfs -ls -R /user > $G/ls.txt 2>&1
hdfs fsck /user/attacker/c/legal > $G/fsck-legal.txt 2>&1
hdfs fsck /user/attacker/b/big > $G/fsck-big.txt 2>&1
curl -s "http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystem" | grep -E '"(BlocksTotal|MissingBlocks|FilesTotal|CorruptBlocks|UnderReplicatedBlocks)"' > $G/fsn.txt
log "fsn: $(tr -s ' \n' ' ' < $G/fsn.txt)"
grep -c 'maximum number of blocks\|DIAG-I2' $G/logs/hadoop-*-namenode-*.log > $G/limit-errors.txt
hdfs dfsadmin -safemode enter >> $G/g.log 2>&1
hdfs dfsadmin -saveNamespace >> $G/g.log 2>&1
hdfs dfsadmin -safemode leave >> $G/g.log 2>&1
hdfs --daemon stop datanode; hdfs --daemon stop namenode
sleep 3
rm -rf "${G:?}"/hadoop
log "G done; name $(du -sh $G/name | cut -f1) data $(du -sh $G/data | cut -f1); leftover $(ps -u $(id -un) -o args= | grep -c -E '[N]ameNode|[D]ataNode|[B]uildConcat')"
