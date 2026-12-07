#!/usr/bin/env bash
# o49 cluster tier (B3 + A5-A7): pseudo-distributed HDFS + YARN from the built distribution, wordcount with -files arms.
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous-run1
DIST=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$R/hadoop/bin:$PATH
export HADOOP_HOME=$R/hadoop HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs/hadoop HADOOP_PID_DIR=$R/pids
export YARN_LOG_DIR=$R/logs/hadoop YARN_PID_DIR=$R/pids HADOOP_HEAPSIZE_MAX=1g
ulimit -n 65536
C=$R/logs/cluster; mkdir -p $C $R/logs/hadoop $R/pids
L=$C/cluster-run.log
log(){ echo "[$(date '+%F %T %Z')] $*" | tee -a $L; }
run(){ log "+ $*"; "$@" >> $L 2>&1; local rc=$?; log "  rc=$rc"; return $rc; }
die(){ log "STOP: $*"; exit 1; }
mydaemons(){ ps -eo pid,cmd | grep -E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[M]RAppMaster|[Y]arnChild' | grep -F "$R" | grep -v -E 'cluster-run|driver.sh' ; }
teardown(){
  log "teardown"
  for d in nodemanager resourcemanager; do yarn --daemon stop $d >> $L 2>&1; done
  for d in datanode namenode; do hdfs --daemon stop $d >> $L 2>&1; done
  for i in $(seq 1 30); do [ -z "$(mydaemons)" ] && break; sleep 2; done
  mydaemons > $C/leftover-after-stop.txt
  if [ -s $C/leftover-after-stop.txt ]; then log "leftovers, killing: $(cat $C/leftover-after-stop.txt)"; awk '{print $1}' $C/leftover-after-stop.txt | xargs -r kill; sleep 5; awk '{print $1}' $C/leftover-after-stop.txt | xargs -r kill -9 2>/dev/null; fi
  log "after teardown: [$(mydaemons | wc -l) daemons]"
}

# ---- setup (A5) ----
[ -e $R/hadoop ] || run cp -a $DIST $R/hadoop || die "copy dist"
rm -rf $R/conf; cp -r $R/hadoop/etc/hadoop $R/conf
cat > $R/conf/core-site.xml <<X
<configuration>
<property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property>
<property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
X
cat > $R/conf/hdfs-site.xml <<X
<configuration>
<property><name>dfs.replication</name><value>1</value></property>
<property><name>dfs.namenode.name.dir</name><value>$R/nn</value></property>
<property><name>dfs.datanode.data.dir</name><value>$R/dn</value></property>
</configuration>
X
cat > $R/conf/yarn-site.xml <<X
<configuration>
<property><name>yarn.nodemanager.aux-services</name><value>mapreduce_shuffle</value></property>
<property><name>yarn.nodemanager.aux-services.mapreduce_shuffle.class</name><value>org.apache.hadoop.mapred.ShuffleHandler</value></property>
<property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
<property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
<property><name>yarn.nodemanager.resource.memory-mb</name><value>4096</value></property>
<property><name>yarn.scheduler.minimum-allocation-mb</name><value>256</value></property>
<property><name>yarn.nodemanager.vmem-check-enabled</name><value>false</value></property>
<property><name>yarn.nodemanager.delete.debug-delay-sec</name><value>3600</value></property>
</configuration>
X
cat > $R/conf/mapred-site.xml <<X
<configuration>
<property><name>mapreduce.framework.name</name><value>yarn</value></property>
<property><name>yarn.app.mapreduce.am.resource.mb</name><value>1024</value></property>
<property><name>mapreduce.map.memory.mb</name><value>512</value></property>
<property><name>mapreduce.reduce.memory.mb</name><value>512</value></property>
<property><name>mapreduce.client.submit.file.replication</name><value>1</value></property>
<property><name>yarn.app.mapreduce.am.env</name><value>HADOOP_MAPRED_HOME=$R/hadoop</value></property>
<property><name>mapreduce.map.env</name><value>HADOOP_MAPRED_HOME=$R/hadoop</value></property>
<property><name>mapreduce.reduce.env</name><value>HADOOP_MAPRED_HOME=$R/hadoop</value></property>
</configuration>
X
cp $R/conf/*-site.xml $C/
ss -ltn | grep -E ':(9000|9870|9866|9864|9867|8088|8030|8031|8032|8033|8040|8042|13562) ' > $C/ports-before.txt
[ -s $C/ports-before.txt ] && die "ports busy: $(cat $C/ports-before.txt)"
[ -z "$(ps -eo cmd | grep -E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager')" ] || die "a Hadoop daemon is already running"
trap teardown EXIT
run hdfs namenode -format -nonInteractive || die format
run hdfs --daemon start namenode || die nn
run hdfs --daemon start datanode || die dn
run timeout 180 hdfs dfsadmin -safemode wait || die safemode
ok=0; for i in $(seq 1 60); do n=$(hdfs dfsadmin -report 2>/dev/null | grep -c '^Name:'); [ "$n" = 1 ] && { ok=1; break; }; sleep 2; done
[ $ok = 1 ] || die "datanode not registered"
run yarn --daemon start resourcemanager || die rm
run yarn --daemon start nodemanager || die nm
ok=0; for i in $(seq 1 60); do yarn node -list 2>/dev/null | grep -q 'RUNNING' && { ok=1; break; }; sleep 3; done
[ $ok = 1 ] || die "nodemanager not RUNNING"
yarn node -list -all 2>&1 | tee -a $L
for d in NameNode DataNode ResourceManager NodeManager; do mydaemons | grep -q "$d" || die "$d not up"; done
log "daemons: $(mydaemons | awk '{print $1, $NF}' | tr '\n' ' ')"

# ---- workload (B3c) ----
S=$R/res; mkdir -p $S
EX=$R/hadoop/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar
J=$(stat -c %s $EX); log "J=$J"
[ $J -lt 15728640 ] || die "J too large"
for f in f1 f2 f3; do head -c 16777216 /dev/urandom > $S/$f; done
head -c $((16777216 - J)) /dev/urandom > $S/fA
head -c $((16777216 - J + 1)) /dev/urandom > $S/fO
head -c 209715200 /dev/zero > $S/zeros.bin; (cd $S && tar czf z.tgz zeros.bin); rm -f $S/zeros.bin
Zc=$(stat -c %s $S/z.tgz)
stat -c '%n %s' $S/* | tee $C/resources.txt | tee -a $L
echo "J $J" >> $C/resources.txt; echo "Zc $Zc" >> $C/resources.txt
run hdfs dfs -mkdir -p /in /tmp || die mkdir
echo "a b c a" > $R/small.txt; run hdfs dfs -put $R/small.txt /in/small.txt || die put
ST=/tmp/hadoop-yarn/staging/$USER/.staging
apps(){ yarn application -list -appStates ALL 2>/dev/null | grep -c '^application_'; }
nmfiles(){ find $R/nm-local -printf '%y %s %p\n' 2>/dev/null | sort; }
hdu(){ hdfs dfs -du -s / 2>/dev/null | awk '{print $1}'; }
echo -e "arm\tL\texit\tlimit_msg\tjob\tapps_before\tapps_after\tnew_staging\tstaged_counted_res\tstaged_jar\tstaged_dir_total\tnm_counted\tnm_new_jobjar_dirs_bytes\tnm_du_before\tnm_du_after\thdfs_before\thdfs_after" > $C/readings.tsv

arm(){  # arm name, L, resource option, list, names
  local a=$1 Lmb=$2 opt=$3 list=$4 names=$5
  log "=== arm $a L=$Lmb $opt $list"
  local ab=$(apps) hb=$(hdu) nb=$(du -sb $R/nm-local | cut -f1)
  hdfs dfs -ls -C $ST 2>/dev/null | sort > $C/$a.staging-before
  nmfiles > $C/$a.nm-before
  ( cd $C && timeout 300 yarn jar $EX wordcount -Dmapreduce.job.cache.limit.max-resources-mb=$Lmb \
      -Dmapreduce.task.files.preserve.failedtasks=true $opt $list /in/small.txt /out/$a-L$Lmb > $C/$a.client.log 2>&1 )
  local rc=$?
  log "  client rc=$rc"
  local msg=$(grep -c 'exceeded the maximum size of submitted resources' $C/$a.client.log)
  local job=$(grep -o 'job_[0-9]*_[0-9]*' $C/$a.client.log | head -1)
  sleep 3
  local aa=$(apps) ha=$(hdu) na=$(du -sb $R/nm-local | cut -f1)
  hdfs dfs -ls -C $ST 2>/dev/null | sort > $C/$a.staging-after
  comm -13 $C/$a.staging-before $C/$a.staging-after > $C/$a.staging-new
  local nnew=$(wc -l < $C/$a.staging-new) sres=0 sjar=0 sdir=0
  for d in $(cat $C/$a.staging-new); do
    hdfs dfs -ls -R $d >> $C/$a.staging-ls.txt 2>&1
    local x=$(hdfs dfs -du -s $d/files $d/archives 2>/dev/null | awk '{s+=$1} END{print s+0}')
    local y=$(hdfs dfs -stat %b $d/job.jar 2>/dev/null || echo 0)
    local z=$(hdfs dfs -du -s $d | awk '{print $1}')
    sres=$((sres + x)); sjar=$((sjar + y)); sdir=$((sdir + z))
  done
  nmfiles > $C/$a.nm-after
  comm -13 $C/$a.nm-before $C/$a.nm-after > $C/$a.nm-new
  local nmc=$(awk -v names=" $names " '$1=="f"{n=split($3,p,"/"); if (index(names, " " p[n] " ")) s+=$2} END{print s+0}' $C/$a.nm-new)
  local jd=0
  for d in $(awk '$1=="d"{n=split($3,p,"/"); if (p[n]=="job.jar") print $3}' $C/$a.nm-new); do jd=$((jd + $(du -sb $d | cut -f1))); done
  echo -e "$a\t$Lmb\t$rc\t$msg\t$job\t$ab\t$aa\t$nnew\t$sres\t$sjar\t$sdir\t$nmc\t$jd\t$nb\t$na\t$hb\t$ha" | tee -a $C/readings.tsv | tee -a $L
  grep -h 'exceeded the maximum\|Exception' $C/$a.client.log | head -3 | tee -a $L
}
F="file://$S"
arm U64  64 -files "$F/f1,$F/f2,$F/f3" "f1 f2 f3"
arm A64  64 -files "$F/f1,$F/f2,$F/f3,$F/fA" "f1 f2 f3 fA"
arm O64  64 -files "$F/f1,$F/f2,$F/f3,$F/fO" "f1 f2 f3 fO"
arm O64r 64 -files "$F/fO,$F/f1,$F/f2,$F/f3" "fO f1 f2 f3"
arm A32  32 -files "$F/f1,$F/fA" "f1 fA"
arm O32  32 -files "$F/f1,$F/fO" "f1 fO"
arm O0   0  -files "$F/f1,$F/f2,$F/f3,$F/fO" "f1 f2 f3 fO"
arm Z64  64 -archives "$F/z.tgz" "zeros.bin"
yarn application -list -appStates ALL > $C/apps-final.txt 2>&1
hdfs dfs -ls -R /tmp/hadoop-yarn/staging > $C/staging-final.txt 2>&1
hdfs dfsadmin -report > $C/dfsadmin-report-final.txt 2>&1
find $R/nm-local -printf '%y %s %p\n' | sort > $C/nm-local-final.txt
log "arms done"
