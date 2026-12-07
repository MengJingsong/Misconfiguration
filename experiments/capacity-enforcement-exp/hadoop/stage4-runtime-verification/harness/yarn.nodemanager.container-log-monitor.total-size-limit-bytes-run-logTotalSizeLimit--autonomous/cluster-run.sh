#!/usr/bin/env bash
# Cluster tier of order 64 (case file B3 + A5-A8). Run on pc72 after the unit tier.
# Arms OFF, L50, L100, L200, DEF; RM up once, NM restarted per arm; one DS app per arm.
set -uo pipefail
R=/mydata/jingsong-s4/yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit-run1
DIST=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
export HADOOP_HOME=$R/hadoop HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/daemon-logs HADOOP_PID_DIR=$R/pids
export HADOOP_HEAPSIZE_MAX=1g HADOOP_CLIENT_OPTS="-Duser.home=$R/dshome"
OUT=$R/cluster; mkdir -p $OUT $R/arms $R/daemon-logs $R/pids $R/dshome $R/tmp $R/nm-local $R/nm-logs1 $R/nm-logs2
LOG=$OUT/cluster-run.log
log() { echo "[$(date '+%F %T %Z')] $*" | tee -a $LOG; }
run() { log "\$ $*"; "$@" 2>&1 | tee -a $LOG; local rc=${PIPESTATUS[0]}; log "rc=$rc"; return $rc; }
die() { log "FATAL: $*"; teardown; exit 1; }
YARN=$R/hadoop/bin/yarn
DSJAR=$R/hadoop/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar
ulimit -n 65536

teardown() {
  log "teardown"
  $YARN --daemon stop nodemanager 2>&1 | tee -a $LOG
  $YARN --daemon stop resourcemanager 2>&1 | tee -a $LOG
  sleep 3
  ps -u $(id -un) -o pid=,args= | awk -v r="$R" 'index($0, r) && /java|fill|sampler/ && !/awk/' > $OUT/leftover-after-stop.txt
  log "leftover: $(wc -l < $OUT/leftover-after-stop.txt) process(es)"; cat $OUT/leftover-after-stop.txt | tee -a $LOG
}

# --- setup (A5) ---
if [ ! -d $R/hadoop ]; then run cp -a $DIST $R/hadoop || exit 1; fi
if [ ! -d $R/conf ]; then run cp -r $R/hadoop/etc/hadoop $R/conf || exit 1; fi
cp $R/harness/fill.sh $R/harness/fill-big.sh $R/harness/sampler.py $R/ && chmod +x $R/fill.sh $R/fill-big.sh
echo "export JAVA_HOME=$JAVA_HOME" >> $R/conf/hadoop-env.sh
cat > $R/conf/core-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
  <property><name>fs.defaultFS</name><value>file:///</value></property>
  <property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
EOF
log "ports in use before start: $(ss -ltn | awk '{print $4}' | grep -cE ':(8030|8031|8032|8033|8088|8040|8042)$')"

yarn_site() { # $1 = enable, $2 = total limit or "" (unset), $3 = dir limit or "" (unset)
  {
    echo '<?xml version="1.0"?><configuration>'
    p() { echo "  <property><name>$1</name><value>$2</value></property>"; }
    p yarn.resourcemanager.hostname localhost
    p yarn.nodemanager.aux-services ""
    p yarn.nodemanager.resource.memory-mb 4096
    p yarn.nodemanager.vmem-check-enabled false
    p yarn.nodemanager.local-dirs $R/nm-local
    p yarn.nodemanager.log-dirs $R/nm-logs1,$R/nm-logs2
    p yarn.log-aggregation-enable false
    p yarn.nodemanager.log.retain-seconds 3600
    p yarn.nodemanager.container-log-monitor.enable $1
    p yarn.nodemanager.container-log-monitor.interval-ms 1000
    [ -n "$3" ] && p yarn.nodemanager.container-log-monitor.dir-size-limit-bytes $3
    [ -n "$2" ] && p yarn.nodemanager.container-log-monitor.total-size-limit-bytes $2
    echo '</configuration>'
  } > $R/conf/yarn-site.xml
}

NMLOG() { ls $R/daemon-logs/*nodemanager*.log 2>/dev/null | head -1; }

start_nm() { # $1 = expected "true"/"false"
  if [ -f $R/pids/*nodemanager.pid ] 2>/dev/null; then
    run $YARN --daemon stop nodemanager
  fi
  for i in $(seq 1 60); do
    ps -u $(id -un) -o args= | grep -q '[N]odeManager' || break; sleep 1
  done
  ps -u $(id -un) -o args= | grep -q '[N]odeManager' && die "old NM still running"
  NMSTART=$( [ -n "$(NMLOG)" ] && wc -l < $(NMLOG) || echo 0 )
  run $YARN --daemon start nodemanager || die "NM start failed"
  for i in $(seq 1 120); do
    n=$($YARN node -list 2>/dev/null | grep -c 'RUNNING')
    if [ "$n" = 1 ] && tail -n +$((NMSTART+1)) $(NMLOG) | grep -q "Container Log Monitor Enabled: $1"; then
      log "NM registered after ${i} s; $(tail -n +$((NMSTART+1)) $(NMLOG) | grep -m1 'Container Log Monitor Enabled')"
      return 0
    fi
    sleep 1
  done
  die "NM not registered / monitor line missing"
}

run_arm() { # $1 = arm, $2 = script
  local arm=$1 script=$2 A=$R/arms/$1
  mkdir -p $A; cp $R/conf/yarn-site.xml $A/yarn-site.xml
  rm -f $A/stop
  python3 -I $R/sampler.py $A/samples.csv $A/stop $R/nm-logs1 $R/nm-logs2 &
  local SP=$!
  log "arm $arm: sampler PID $SP; client start"
  timeout 900 $YARN jar $DSJAR -jar $DSJAR -shell_script $script -num_containers 1 \
    -container_memory 256 -master_memory 512 -timeout 1800000 > $A/client.log 2>&1
  local rc=$?
  log "arm $arm: client rc=$rc; $(grep -E 'Application (completed|did finished)|Application failed|timed out' $A/client.log | tail -2 | tr '\n' ' ')"
  sleep 10
  touch $A/stop; wait $SP
  python3 -I $R/sampler.py --once $R/nm-logs1 $R/nm-logs2 > $A/final.csv
  log "arm $arm: final (epoch,utc,container,dir1,dir2,total) $(cat $A/final.csv)"
  log "arm $arm: max sampled total $(awk -F, 'NR>1 && $NF>m {m=$NF} END {print m+0}' $A/samples.csv), samples $(($(wc -l < $A/samples.csv)-1))"
  tail -n +$((NMSTART+1)) $(NMLOG) > $A/nm.log
  grep -n -A2 'is logging beyond' $A/nm.log > $A/nm-kill.txt
  log "arm $arm: kill lines:"; cat $A/nm-kill.txt | tee -a $LOG
  grep -E 'container_[0-9_]+_000002 transitioned|Container Log Monitor Enabled|Starting resource-monitoring|exit code|exitCode' $A/nm.log > $A/nm-container.txt
  (cd $R && find nm-logs1 nm-logs2 -path '*application_*' -printf '%s %y %p\n' | sort -k3) > $A/files.txt
  (cd $R && find nm-logs1 nm-logs2 -path '*application_*' -type f ! -name fill.log -size -2M) | while read f; do
    mkdir -p $A/logs/$(dirname $f); cp $R/$f $A/logs/$f; done
  grep -h 'Got container status' $(find $A/logs -name AppMaster.stderr) > $A/am-status.txt 2>/dev/null
  log "arm $arm: AM status: $(cat $A/am-status.txt | tr '\n' ' ')"
  rm -rf $R/nm-logs1/application_* $R/nm-logs2/application_*
}

log "cluster tier start"
yarn_site false 50000000 1000000000
run $YARN --daemon start resourcemanager || die "RM start failed"
for i in $(seq 1 60); do curl -s -o /dev/null http://localhost:8088/ws/v1/cluster/info && break; sleep 1; done
log "RM up after ${i} s"

yarn_site false 50000000 1000000000;   start_nm false; run_arm OFF  $R/fill.sh
yarn_site true  50000000 1000000000;   start_nm true;  run_arm L50  $R/fill.sh
yarn_site true  100000000 1000000000;  start_nm true;  run_arm L100 $R/fill.sh
yarn_site true  200000000 1000000000;  start_nm true;  run_arm L200 $R/fill.sh
yarn_site true  "" "";                 start_nm true;  run_arm DEF  $R/fill-big.sh
teardown
log "cluster tier done"
