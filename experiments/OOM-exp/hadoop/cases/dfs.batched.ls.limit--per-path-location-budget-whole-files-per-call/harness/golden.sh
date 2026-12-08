#!/bin/bash
# B30 step G (design §2.5, once, diagnostic; adapted from S1's golden.sh): format, NN (4 GiB, build only) + DN (4 GiB),
# users, build d/f00 ... d/f99 (each 10,000 one-byte blocks = 1 + one concat of 9,999) and w/wide (10,000 blocks of
# 1 MiB, one ordinary output stream, no concat), verify, saveNamespace, clean stop. Keeps golden/name and golden/data.
# Writes golden/paths-d.txt (the 100 distinct paths). Log: golden/g.log. Env: P (64).
set -u
BASE=/mydata/jingsong-oom/B30; HN=$BASE/harness
P=${P:-64}
G=$BASE/golden
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
[ -e $G/name/current ] && { echo "$G exists"; exit 2; }
mkdir -p $G/{conf,logs,pids,tmp,name,data}
[ -e $G/hadoop ] || cp -a $BASE/dist-base $G/hadoop
HD=$G/hadoop
cp -r $HD/etc/hadoop/. $G/conf/
bash $HN/mkconf.sh $G/conf $H $G/name $G/data $G/tmp
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$G/conf HADOOP_LOG_DIR=$G/logs HADOOP_PID_DIR=$G/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
unset HADOOP_HEAPSIZE_MAX HADOOP_HEAPSIZE HADOOP_OPTS HDFS_NAMENODE_OPTS
log() { echo "$(date +%s.%N | cut -c1-14) $(date '+%F %T') $*" | tee -a $G/g.log; }
ulimit -n 65536
log "G start H=$H P=$P ulimit -n $(ulimit -n) hdfs jar $(sha256sum $HD/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar | cut -c1-16)"
hdfs namenode -format -nonInteractive > $G/format.log 2>&1 || { log "format failed"; exit 3; }
HADOOP_HEAPSIZE_MAX=4g HDFS_NAMENODE_OPTS="-Xloggc:$G/gc-nn.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps" hdfs --daemon start namenode
HADOOP_HEAPSIZE_MAX=4g hdfs --daemon start datanode
timeout 300 hdfs dfsadmin -safemode wait >> $G/g.log 2>&1
hdfs dfs -mkdir -p /user/attacker/d /user/attacker/w /user/victim /tmp
hdfs dfs -chown -R attacker /user/attacker; hdfs dfs -chown victim /user/victim; hdfs dfs -chmod 1777 /tmp
hdfs dfs -ls -R /user >> $G/g.log 2>&1
CP=$HN:$(hadoop classpath)
NAMES=$(for i in $(seq 0 99); do printf "f%02d," $i; done); NAMES=${NAMES%,}
for i in $(seq 0 99); do printf "/user/attacker/d/f%02d\n" $i; done > $G/paths-d.txt
log "build d/f00..f99 (10,000 blocks each = 1 + 9,999)"
HADOOP_USER_NAME=attacker java -Xmx4g -cp $CP BuildConcat hdfs://$H:8020 /user/attacker/d $NAMES 10000 9999 $P 3 > $G/build-d.jsonl 2> $G/build-d.err
log "build d exit $? : $(grep -c '"ev":"done"' $G/build-d.jsonl) done lines; concat errors $(grep -c concat_error $G/build-d.jsonl); last: $(tail -1 $G/build-d.jsonl)"
log "build w/wide (10,000 x 1 MiB, one stream)"
HADOOP_USER_NAME=attacker java -Xmx1g -cp $CP WriteWide hdfs://$H:8020 /user/attacker/w/wide 10000 1048576 > $G/build-w.jsonl 2> $G/build-w.err
log "build w exit $? : $(tail -1 $G/build-w.jsonl)"
hdfs dfs -ls -R /user > $G/ls.txt 2>&1
awk '$1 ~ /^-/ {print $5, $8}' $G/ls.txt | sort | uniq -c -w 12 > $G/lengths.txt
hdfs fsck /user/attacker/d/f00 -blocks > $G/fsck-f00.txt 2>&1
hdfs fsck /user/attacker/d/f99 > $G/fsck-f99.txt 2>&1
hdfs fsck /user/attacker/d > $G/fsck-d.txt 2>&1
hdfs fsck /user/attacker/w/wide -blocks > $G/fsck-wide.txt 2>&1
curl -s "http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystem" | grep -E '"(BlocksTotal|MissingBlocks|FilesTotal|CorruptBlocks|UnderReplicatedBlocks)"' > $G/fsn.txt
log "fsn: $(tr -s ' \n' ' ' < $G/fsn.txt)"
grep -c 'maximum number of blocks' $G/logs/hadoop-*-namenode-*.log > $G/limit-errors.txt
hdfs dfsadmin -safemode enter >> $G/g.log 2>&1
hdfs dfsadmin -saveNamespace >> $G/g.log 2>&1
hdfs dfsadmin -safemode leave >> $G/g.log 2>&1
hdfs --daemon stop datanode; hdfs --daemon stop namenode
sleep 3
rm -rf "${G:?}"/hadoop
log "G done; name $(du -sh $G/name | cut -f1) data $(du -sh $G/data | cut -f1); leftover $(ps -u $(id -un) -o args= | grep -c -E '[N]ameNode|[D]ataNode|[B]uildConcat|[W]riteWide')"
