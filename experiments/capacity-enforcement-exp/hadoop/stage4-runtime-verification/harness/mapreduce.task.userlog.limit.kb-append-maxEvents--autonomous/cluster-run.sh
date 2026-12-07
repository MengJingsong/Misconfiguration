#!/bin/bash
# cluster-run.sh — case B3 + A3/A4 (order 57). Runs on pc75.
set -u
R=/mydata/jingsong-s4/mapreduce.task.userlog.limit.kb-append-maxEvents-run1
H=$R/harness; C=$R/cluster
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$R/hadoop HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$HADOOP_HOME/bin:$PATH
ulimit -n 65536
mkdir -p $C $R/logs $R/pids $R/tmp
exec > >(tee -a $C/cluster-run.log) 2>&1
log(){ echo "[$(date '+%F %T %Z')] $*"; }
run(){ log "+ $*"; "$@"; local rc=$?; log "  rc=$rc"; return $rc; }
TS='^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9:]{8},[0-9]{3} '
NML=$R/nm-logs

teardown(){
  log "teardown"
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 3
  ps -eo pid,args | grep -E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[Y]arnChild|[M]RAppMaster' | grep -F "$R" > $C/leftover-after-stop.txt
  if [ -s $C/leftover-after-stop.txt ]; then log "leftovers:"; cat $C/leftover-after-stop.txt; awk '{print $1}' $C/leftover-after-stop.txt | xargs -r kill -9; fi
  log "teardown done; leftovers=$(wc -l < $C/leftover-after-stop.txt)"
}
trap teardown EXIT

log "cluster-run start host=$(hostname)"
[ -d $HADOOP_HOME ] || run cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $HADOOP_HOME
rm -rf $R/conf; cp -r $HADOOP_HOME/etc/hadoop $R/conf
echo "export JAVA_HOME=$JAVA_HOME" >> $R/conf/hadoop-env.sh
p(){ echo "<property><name>$1</name><value>$2</value></property>"; }
{ echo '<configuration>'; p fs.defaultFS hdfs://localhost:9000; p hadoop.tmp.dir $R/tmp; echo '</configuration>'; } > $R/conf/core-site.xml
{ echo '<configuration>'; p dfs.replication 1; p dfs.namenode.name.dir $R/nn; p dfs.datanode.data.dir $R/dn; echo '</configuration>'; } > $R/conf/hdfs-site.xml
{ echo '<configuration>'; p yarn.nodemanager.aux-services mapreduce_shuffle; p yarn.nodemanager.aux-services.mapreduce_shuffle.class org.apache.hadoop.mapred.ShuffleHandler
  p yarn.nodemanager.local-dirs $R/nm-local; p yarn.nodemanager.log-dirs $NML; p yarn.log-aggregation-enable false
  p yarn.nodemanager.delete.debug-delay-sec 3600; p yarn.nodemanager.resource.memory-mb 4096; p yarn.nodemanager.vmem-check-enabled false
  echo '</configuration>'; } > $R/conf/yarn-site.xml
{ echo '<configuration>'; p mapreduce.framework.name yarn; p yarn.app.mapreduce.am.env HADOOP_MAPRED_HOME=$HADOOP_HOME
  p mapreduce.map.env HADOOP_MAPRED_HOME=$HADOOP_HOME; p mapreduce.reduce.env HADOOP_MAPRED_HOME=$HADOOP_HOME; echo '</configuration>'; } > $R/conf/mapred-site.xml
cat $R/conf/*-site.xml

run hdfs namenode -format -nonInteractive > $C/format.log 2>&1 || exit 1
run hdfs --daemon start namenode
run hdfs --daemon start datanode
run timeout 120 hdfs dfsadmin -safemode wait
ok=0; for i in $(seq 60); do hdfs dfsadmin -report 2>/dev/null | grep -q 'Live datanodes (1)' && { ok=1; break; }; sleep 2; done
log "datanode live=$ok"; [ $ok = 1 ] || exit 1
run yarn --daemon start resourcemanager
run yarn --daemon start nodemanager
ok=0; for i in $(seq 60); do yarn node -list 2>/dev/null | awk -F'\t' '{s=$2; gsub(/ /,"",s); if(s=="RUNNING") f=1} END{exit !f}' && { ok=1; break; }; sleep 2; done
log "nodemanager RUNNING=$ok"; yarn node -list 2>&1 | cat -A | head; [ $ok = 1 ] || exit 1

echo x > $R/one.txt
run hdfs dfs -mkdir -p /in; run hdfs dfs -put -f $R/one.txt /in/
mkdir -p $R/logspam; cp $H/LogSpam.java $R/logspam/
( cd $R/logspam && javac -cp "$(hadoop classpath)" LogSpam.java && jar cf logspam.jar *.class ) || { log "compile FAILED"; exit 1; }
ls -l $R/logspam
echo "tag,L,m,app,job_ok,map_containers,ps_filesize,ps_logger,sleep_ok,size_sleep,le_inst,le_bytes,bytes,lines,E,F,user,first,last,consecutive,stdout,stderr" > $C/readings.csv

row(){
  local L=$1 m=$2 tag=L$1_m$2 APP= PID= S= i
  log "ROW $tag start"
  hadoop jar $R/logspam/logspam.jar LogSpam -Dmapreduce.task.userlog.limit.kb=$L -Dlogspam.msgbytes=$m -Dlogspam.events=200000 -Dlogspam.sleep.sec=60 /in > $C/$tag.client.log 2>&1 &
  local JP=$!
  for i in $(seq 120); do APP=$(grep -o -m1 'application_[0-9]*_[0-9]*' $C/$tag.client.log); [ -n "$APP" ] && break; sleep 1; done
  log "$tag app=$APP"
  for i in $(seq 120); do PID=$(ps -eo pid,args | awk -v a="$APP" '$2 ~ /\/java$/ && /org\.apache\.hadoop\.mapred\.YarnChild/ && index($0,a) {print $1; exit}'); [ -n "$PID" ] && break; sleep 1; done
  log "$tag yarnchild pid=$PID"
  local sleep_ok=0 PSL= FS= LG= SZ=NA LEI=NA LEB=NA
  if [ -n "$PID" ]; then
    PSL=$(ps -o args= -p $PID); echo "$PSL" > $C/$tag.ps.txt
    S=$(echo "$PSL" | grep -o -- '-Dyarn.app.container.log.dir=[^ ]*' | cut -d= -f2)
    FS=$(echo "$PSL" | grep -o -- '-Dyarn.app.container.log.filesize=[^ ]*' | cut -d= -f2)
    LG=$(echo "$PSL" | grep -o -- '-Dhadoop.root.logger=[^ ]*' | cut -d= -f2)
    log "$tag container=$S filesize=$FS logger=$LG"
    for i in $(seq 50); do
      jstack $PID 2>/dev/null | awk '/^"main"/{f=1} f&&/^$/{exit} f' > $C/$tag.jstack-main.txt
      grep -q 'java.lang.Thread.sleep' $C/$tag.jstack-main.txt && grep -qF 'LogSpam$M.setup' $C/$tag.jstack-main.txt && { sleep_ok=1; break; }
      sleep 1
    done
    log "$tag main sleeping=$sleep_ok"; cat $C/$tag.jstack-main.txt | head -8
    SZ=$(stat -c %s $S/syslog); log "$tag syslog size during sleep=$SZ"
    jmap -histo:live $PID > $C/$tag.histo.txt 2>&1
    read LEI LEB < <(awk '$4=="org.apache.log4j.spi.LoggingEvent"{print $2, $3}' $C/$tag.histo.txt); LEI=${LEI:-0}; LEB=${LEB:-0}
    log "$tag LoggingEvent live instances=$LEI bytes=$LEB"
    for i in $(seq 120); do kill -0 $PID 2>/dev/null || break; sleep 1; done
    log "$tag yarnchild exited=$(kill -0 $PID 2>/dev/null && echo no || echo yes)"
  fi
  for i in $(seq 180); do kill -0 $JP 2>/dev/null || break; sleep 1; done
  if kill -0 $JP 2>/dev/null; then log "$tag client still running after timeout; killing"; kill $JP; fi
  wait $JP; local JRC=$?
  local JOK=$(grep -q "Job job_.* completed successfully" $C/$tag.client.log && echo 1 || echo 0)
  log "$tag client rc=$JRC job_ok=$JOK"
  local NC=$(ls -d $NML/$APP/container_* 2>/dev/null | grep -vc '_000001$')
  ls -l $NML/$APP/*/ > $C/$tag.containers.txt 2>&1
  [ -z "$S" ] && S=$(ls -d $NML/$APP/container_* | grep -v '_000001$' | head -1)
  local f=$S/syslog
  local B=$(stat -c %s $f) LN=$(wc -l < $f) E=$(grep -cE "$TS" $f)
  local FF=$(sed -n '/LOGSPAM-END/,$p' $f | grep -cE "$TS")
  local U=$(grep -cE ' LogSpam: [0-9]{8}' $f)
  grep -oE ' LogSpam: [0-9]{8}' $f | awk '{print $2}' > $C/$tag.userix.txt
  local FI=$(head -1 $C/$tag.userix.txt) LA=$(tail -1 $C/$tag.userix.txt)
  local CO=$(awk 'NR>1 && $1+0 != p+1 {bad=1} {p=$1+0} END{print bad?0:1}' $C/$tag.userix.txt)
  local SO=$(stat -c %s $S/stdout) SE=$(stat -c %s $S/stderr)
  sed -n '/LOGSPAM-END/,$p' $f > $C/$tag.syslog-after-marker.txt
  if [ $B -le 200000 ]; then cp $f $C/$tag.syslog.txt; else { head -20 $f; echo '[...]'; grep -n -m3 -E ' LogSpam: [0-9]{8}' $f; } > $C/$tag.syslog-head.txt; fi
  echo "$tag,$L,$m,$APP,$JOK,$NC,$FS,$LG,$sleep_ok,$SZ,$LEI,$LEB,$B,$LN,$E,$FF,$U,$FI,$LA,$CO,$SO,$SE" | tee -a $C/readings.csv
  rm -f $C/$tag.userix.txt
  log "ROW $tag end"
}

row 0 54
row 10 54
row 100 54
row 1000 54
row 100 954
row 100000 54
log "cluster-run rows done"
