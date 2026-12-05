#!/usr/bin/env bash
# Order 63 cluster tier (B3 + A5-A9), on pc72: pseudo-distributed HDFS + YARN from a copy of the built distribution,
# DistributedShell logger container, arms E50, E100, E1G (default limit), C (monitor disabled).
R=/mydata/jingsong-s4/yarn.nodemanager.container-log-monitor.dir-size-limit-bytes-run-logDirSizeLimit-run1
RUN=$R/cluster
DIST=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$RUN/hadoop HADOOP_CONF_DIR=$RUN/conf HADOOP_LOG_DIR=$RUN/logs HADOOP_PID_DIR=$RUN/pids HADOOP_HEAPSIZE_MAX=1g
export PATH=$JAVA_HOME/bin:$RUN/hadoop/bin:$PATH
mkdir -p $RUN/logs $RUN/arms
exec >> $R/logs/cluster-run.log 2>&1
log() { echo "[$(date '+%F %T %Z') $(date +%s)] $*"; }
run() { log "+ $*"; "$@"; local rc=$?; log "rc=$rc"; return $rc; }
NMLOG=$RUN/logs/hadoop-$USER-nodemanager-$(hostname).log
JAR=$RUN/hadoop/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar
die() { log "FATAL: $*"; stop_all; exit 1; }
stop_all() {
  for p in $(cat $RUN/sampler.pids 2>/dev/null); do kill $p 2>/dev/null; done
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 5
  ps -eo pid,args | grep -E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[l]ogger.sh' | grep "$RUN" > $RUN/leftover-after-stop.txt
  log "leftover after stop: $(wc -l < $RUN/leftover-after-stop.txt) lines"
}
log "cluster-run start pid $$ host $(hostname)"
for p in 9000 9870 9864 9866 9867 8088 8030 8031 8032 8033 8040 8042; do
  ss -ltn | awk '{print $4}' | grep -q ":$p\$" && { log "port $p busy"; exit 1; }
done
log "ports free"
[ -d $RUN/hadoop ] || run cp -a $DIST $RUN/hadoop || exit 1
rm -rf $RUN/conf; run cp -r $RUN/hadoop/etc/hadoop $RUN/conf
cat > $RUN/conf/core-site.xml <<X
<?xml version="1.0"?><configuration>
<property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property>
<property><name>hadoop.tmp.dir</name><value>$RUN/tmp</value></property>
</configuration>
X
cat > $RUN/conf/hdfs-site.xml <<X
<?xml version="1.0"?><configuration>
<property><name>dfs.replication</name><value>1</value></property>
<property><name>dfs.namenode.name.dir</name><value>$RUN/nn</value></property>
<property><name>dfs.datanode.data.dir</name><value>$RUN/dn</value></property>
</configuration>
X
yarn_site() { # $1 = enable (true/false), $2 = dir limit or empty (key left out)
  { echo '<?xml version="1.0"?><configuration>'
    p() { echo "<property><name>$1</name><value>$2</value></property>"; }
    p yarn.nodemanager.aux-services mapreduce_shuffle
    p yarn.nodemanager.local-dirs $RUN/nm-local
    p yarn.nodemanager.log-dirs $RUN/nm-logs
    p yarn.nodemanager.resource.memory-mb 4096
    p yarn.log-aggregation-enable false
    p yarn.nodemanager.log.retain-seconds 86400
    p yarn.nodemanager.pmem-check-enabled false
    p yarn.nodemanager.vmem-check-enabled false
    p yarn.nodemanager.container-log-monitor.enable $1
    [ -n "$2" ] && p yarn.nodemanager.container-log-monitor.dir-size-limit-bytes $2
    p yarn.nodemanager.container-log-monitor.total-size-limit-bytes 1000000000000
    p yarn.nodemanager.container-log-monitor.interval-ms 2000
    echo '</configuration>'; } > $RUN/conf/yarn-site.xml
}
cat > $RUN/logger.sh <<'X'
#!/bin/bash
N=${1:-300}
for i in $(seq 1 $N); do head -c 1048576 /dev/zero | tr '\0' 'x'; echo; sleep 1; done
X
chmod +x $RUN/logger.sh
yarn_site true 50000000
run hdfs namenode -format -nonInteractive > $RUN/logs/format.out 2>&1 || die format
run hdfs --daemon start namenode; run hdfs --daemon start datanode
run yarn --daemon start resourcemanager
run timeout 120 hdfs dfsadmin -safemode wait || die safemode
run hdfs dfs -mkdir -p /user/$USER
jps > $RUN/jps-start.txt; cat $RUN/jps-start.txt

arm() { # name enable limit iterations cap_s
  local A=$1 EN=$2 L=$3 IT=$4 CAP=$5 D=$RUN/arms/$1
  mkdir -p $D
  log "=== arm $A enable=$EN limit=${L:-<default>} iterations=$IT"
  yarn_site $EN "$L"; cp $RUN/conf/yarn-site.xml $D/yarn-site.xml
  yarn --daemon stop nodemanager >/dev/null 2>&1; sleep 3
  local N0=$( [ -f $NMLOG ] && wc -l < $NMLOG || echo 0 )
  echo $N0 > $D/nmlog-start-line.txt
  run yarn --daemon start nodemanager
  local ok=0
  for i in $(seq 1 60); do
    tail -n +$((N0+1)) $NMLOG 2>/dev/null | grep -q "Container Log Monitor Enabled: $EN" && \
      yarn node -list 2>/dev/null | grep -q RUNNING && { ok=1; break; }
    sleep 2
  done
  tail -n +$((N0+1)) $NMLOG | grep 'Container Log Monitor Enabled' | tee $D/monitor-enabled.txt
  [ $ok = 1 ] || die "NM not ready for $A"
  log "submit DS ($A)"
  yarn jar $JAR org.apache.hadoop.yarn.applications.distributedshell.Client -jar $JAR \
    -shell_script $RUN/logger.sh -shell_args $IT -num_containers 1 -container_memory 256 -master_memory 512 \
    -timeout 1800000 > $D/client.log 2>&1 &
  local CPID=$!
  local APP=""
  for i in $(seq 1 120); do
    APP=$(grep -o 'application_[0-9]*_[0-9]*' $D/client.log | head -1); [ -n "$APP" ] && break; sleep 1
  done
  [ -n "$APP" ] || die "no app id for $A"
  echo $APP > $D/appid.txt; log "$A app $APP"
  ( while true; do
      C=$(ls -d $RUN/nm-logs/$APP/container_*_000002 2>/dev/null | head -1)
      if [ -n "$C" ]; then
        F=$(find $C -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}')
        echo "$(date +%s.%N),$F,$(du -sb $C | cut -f1),$(du -sB1 $C | cut -f1),$(stat -c %s $C/stdout 2>/dev/null || echo -1)"
      else echo "$(date +%s.%N),-1,-1,-1,-1"; fi
      sleep 1
    done > $D/sampler.csv ) &
  local SP=$!
  ( while true; do echo "$(date +%s) $(df -B1 --output=used,avail $RUN | tail -1)"; sleep 10; done > $D/df.txt ) &
  local DP=$!
  echo "$SP $DP" > $RUN/sampler.pids
  local ST=""
  for i in $(seq 1 $((CAP/10))); do
    sleep 10
    ST=$(yarn application -status $APP 2>/dev/null | grep -E '^\s*State :' | awk '{print $3}')
    case "$ST" in FINISHED|FAILED|KILLED) break;; esac
  done
  log "$A state $ST"
  sleep 10
  kill $SP $DP; rm -f $RUN/sampler.pids
  wait $CPID; log "$A client rc=$?"
  yarn application -status $APP > $D/app-status.txt 2>&1
  local C=$(ls -d $RUN/nm-logs/$APP/container_*_000002 2>/dev/null | head -1)
  echo "$C" > $D/container-dir.txt
  echo "D_final_files=$(find $C -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}') du_sb=$(du -sb $C | cut -f1) du_sB1=$(du -sB1 $C | cut -f1) stdout=$(stat -c %s $C/stdout)" | tee $D/final.txt
  ls -la --time-style=full-iso $C > $D/container-ls.txt
  for f in stderr prelaunch.out prelaunch.err directory.info launch_container.sh; do cp $C/$f $D/ 2>/dev/null; done
  cp $RUN/nm-logs/$APP/container_*_000001/AppMaster.stderr $D/ 2>/dev/null
  grep -h 'exitStatus=' $D/AppMaster.stderr > $D/am-exitstatus.txt 2>/dev/null
  tail -n +$((N0+1)) $NMLOG > $D/nm-section.log
  grep -A2 'is logging beyond' $D/nm-section.log > $D/kill-lines.txt
  grep -E 'container_[0-9_]*_000002' $D/nm-section.log | grep -E 'transitioned|exit|Exit|KILL|Killing|Removed ProcessTree' > $D/container-lines.txt
  log "$A kill lines: $(grep -c 'is logging beyond' $D/kill-lines.txt)"; cat $D/kill-lines.txt
}
arm E50 true 50000000 300 600
arm E100 true 100000000 300 600
arm E1G true "" 1100 1500
arm C false "" 300 600
run hdfs dfs -du -s / 
stop_all
log "cluster-run end"
