#!/bin/bash
# Cluster tier (B3 + A5-A8). Usage: cluster-run.sh [--setup-check]
set -u
R=/mydata/jingsong-s4/mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$R/hadoop HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs/daemons HADOOP_PID_DIR=$R/pids HADOOP_HEAPSIZE_MAX=1g
export YARN_LOG_DIR=$R/logs/daemons YARN_PID_DIR=$R/pids
export PATH=$JAVA_HOME/bin:$HADOOP_HOME/bin:$PATH
L_DIR=$R/logs/cluster; mkdir -p $L_DIR $R/logs/daemons $R/pids
LOG=$L_DIR/cluster-run.log
exec > >(tee -a $LOG) 2>&1
ulimit -n 65536 || ulimit -n $(ulimit -Hn)
echo "== $(date '+%F %T %Z') cluster-run.sh $* (ulimit -n $(ulimit -n))"
U=jason92
TJ=$HADOOP_HOME/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar
KEY=mapreduce.job.cache.limit.max-single-resource-mb
STG=/tmp/hadoop-yarn/staging/$U/.staging
RES=$R/res
READ=$L_DIR/readings.csv

prop() { echo "  <property><name>$1</name><value>$2</value></property>"; }
site() { local f=$1; shift; { echo '<?xml version="1.0"?>'; echo '<configuration>'; while [ $# -gt 1 ]; do prop "$1" "$2"; shift 2; done; echo '</configuration>'; } > $R/conf/$f; }
write_mapred() {  # $1 = L
  site mapred-site.xml mapreduce.framework.name yarn yarn.app.mapreduce.am.resource.mb 1024 \
    yarn.app.mapreduce.am.command-opts -Xmx768m mapreduce.map.memory.mb 512 mapreduce.reduce.memory.mb 512 \
    mapreduce.client.submit.file.replication 1 yarn.app.mapreduce.am.env HADOOP_MAPRED_HOME=$R/hadoop \
    mapreduce.map.env HADOOP_MAPRED_HOME=$R/hadoop mapreduce.reduce.env HADOOP_MAPRED_HOME=$R/hadoop \
    $KEY "$1"
  echo "mapred-site: $KEY=$(grep -o "$KEY</name><value>[0-9]*" $R/conf/mapred-site.xml | sed 's/.*<value>//')"
}
stop_all() {
  echo "== stop daemons $(date '+%T')"
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 3
  ps -eo pid,cmd | grep -E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[M]RAppMaster|[Y]arnChild' | grep "$R" > $L_DIR/leftover-after-stop.txt
  if [ -s $L_DIR/leftover-after-stop.txt ]; then echo "leftover:"; cat $L_DIR/leftover-after-stop.txt; awk '{print $1}' $L_DIR/leftover-after-stop.txt | xargs -r kill -9; fi
}

if [ ! -d $R/hadoop ]; then cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop || exit 1; fi
if [ ! -d $R/conf ]; then cp -r $R/hadoop/etc/hadoop $R/conf || exit 1; fi
site core-site.xml fs.defaultFS hdfs://localhost:9000 hadoop.tmp.dir $R/tmp
site hdfs-site.xml dfs.replication 1 dfs.namenode.name.dir $R/nn dfs.datanode.data.dir $R/dn
site yarn-site.xml yarn.nodemanager.aux-services mapreduce_shuffle yarn.nodemanager.local-dirs $R/nm-local \
  yarn.nodemanager.log-dirs $R/nm-logs yarn.nodemanager.resource.memory-mb 4096 yarn.scheduler.minimum-allocation-mb 512 \
  yarn.nodemanager.vmem-check-enabled false yarn.nodemanager.localizer.cache.target-size-mb 10240 \
  yarn.nodemanager.delete.debug-delay-sec 3600
write_mapred 0
for f in core-site hdfs-site yarn-site mapred-site; do echo "--- $f"; cat $R/conf/$f.xml; done
if [ "${1:-}" = --setup-check ]; then hadoop version | head -1; ls -l $TJ; exit 0; fi

busy=$(ss -ltn | grep -E ':(9000|9870|9864|9866|9867|8030|8031|8032|8033|8040|8042|8088|13562) ')
[ -z "$busy" ] || { echo "FAIL ports busy: $busy"; exit 1; }
trap stop_all EXIT
echo "+ hdfs namenode -format"; hdfs namenode -format -nonInteractive > $L_DIR/format.log 2>&1 || { echo FAIL format; exit 1; }
hdfs --daemon start namenode; hdfs --daemon start datanode
yarn --daemon start resourcemanager; yarn --daemon start nodemanager
timeout 120 hdfs dfsadmin -safemode wait || { echo "FAIL safemode"; exit 1; }
ok=0; for i in $(seq 1 60); do n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && { ok=1; break; }; sleep 2; done
[ $ok = 1 ] || { echo "FAIL NM not RUNNING"; exit 1; }
jps | grep -vw Jps | tee $L_DIR/jps-after-start.txt
hdfs dfs -mkdir -p /user/$U

# Workload (B3c + A6)
mkdir -p $RES/dir48
head -c 66060288 /dev/urandom > $RES/f63; head -c 67108864 /dev/urandom > $RES/f64
head -c 67108865 /dev/urandom > $RES/f64p1; head -c 268435456 /dev/urandom > $RES/f256
for i in 0 1 2 3; do head -c 50331648 /dev/urandom > $RES/dir48/f$i; done
( cd $RES && head -c 536870912 /dev/zero > z.bin && python3 -I -c "import zipfile; zipfile.ZipFile('zeros.zip','w',zipfile.ZIP_DEFLATED,compresslevel=9).write('z.bin','z.bin')" && rm z.bin )
ls -l $RES $RES/dir48 | tee $L_DIR/res-ls.txt
P=$(stat -c %s $RES/zeros.zip); echo "P(zeros.zip)=$P"

apps_json() { curl -s --max-time 10 http://localhost:8088/ws/v1/cluster/apps; }
apps_list() { apps_json | python3 -I -c 'import sys,json; d=json.load(sys.stdin); [print(a["id"],a["state"],a["finalStatus"]) for a in ((d.get("apps") or {}).get("app") or [])]'; }
wait_idle() {
  for i in $(seq 1 150); do
    if ! apps_list | grep -qE ' (NEW|NEW_SAVING|SUBMITTED|ACCEPTED|RUNNING) '; then return 0; fi; sleep 2; done
  echo "WARN RM not idle after 300 s"; return 1
}
sampler() {  # $1 = out file, $2 = stop file
  local n=0
  while [ ! -e "$2" ] && [ $n -lt 1200 ]; do
    v=$(curl -s --max-time 2 "http://localhost:9870/webhdfs/v1$STG?op=GETCONTENTSUMMARY&user.name=$U" | grep -o '"length":[0-9]*' | head -1 | cut -d: -f2)
    echo -e "$(date +%s%3N)\t${v:-0}" >> "$1"; n=$((n+1)); sleep 0.5
  done
}
nmdu() { du -sb $R/nm-local 2>/dev/null | cut -f1; }
nmsub() { for d in usercache/$U/filecache usercache/$U/appcache filecache; do echo -n "$(du -sb $R/nm-local/$d 2>/dev/null | cut -f1 || echo 0) "; done; }
echo "case,L,rc,apps_before,apps_after,dapps,newapp,finalStatus,max_staging,nsamples,nm_before,nm_after,dNM,sub_before,sub_after,dfsused_before,dfsused_after,errline" > $READ

run_case() {  # $1 name, $2 L (site), rest: sleep args before -m
  local name=$1 L=$2; shift 2
  wait_idle
  write_mapred $L
  local before=$(apps_list | awk '{print $1}' | sort); local nb=$(echo -n "$before" | grep -c .)
  local nm0=$(nmdu) sub0=$(nmsub) du0=$(hdfs dfsadmin -report 2>/dev/null | grep -m1 'DFS Used:' | awk '{print $3}')
  local sf=$L_DIR/$name.staging.tsv stop=$L_DIR/$name.stop; rm -f $sf $stop
  sampler $sf $stop & local sp=$!
  echo "+ [$name $(date '+%T')] yarn jar tests.jar sleep $* -m 1 -r 0 -mt 30000"
  timeout 600 yarn jar $TJ sleep "$@" -m 1 -r 0 -mt 30000 > $L_DIR/$name.out 2> $L_DIR/$name.err; local rc=$?
  sleep 1; touch $stop; wait $sp
  local after=$(apps_list | sort); local na=$(echo -n "$after" | grep -c .)
  local newapp=$(comm -13 <(echo "$before") <(echo "$after" | awk '{print $1}') | head -1)
  local fs=$(echo "$after" | awk -v a="$newapp" '$1==a{print $2"/"$3}')
  local mx=$(cut -f2 $sf | sort -n | tail -1) ns=$(wc -l < $sf)
  local nm1=$(nmdu) sub1=$(nmsub) du1=$(hdfs dfsadmin -report 2>/dev/null | grep -m1 'DFS Used:' | awk '{print $3}')
  local el=$(grep -m1 -o 'exceeded the maximum[^)]*)' $L_DIR/$name.err | tr ',' ';')
  echo "$name,$L,$rc,$nb,$na,$((na-nb)),${newapp:-none},${fs:-none},$mx,$ns,$nm0,$nm1,$((nm1-nm0)),${sub0// /;},${sub1// /;},$du0,$du1,$el" | tee -a $READ
}

run_case warmup 0
run_case C1 64 -files $RES/f63
run_case C2 64 -files $RES/f64
run_case C3 64 -files $RES/f64p1
run_case C4 64 -files $RES/f256
run_case C5 0 -files $RES/f256
run_case C6 64 -files $RES/dir48
run_case C7 64 -D $KEY=0 -files $RES/f256
run_case C8 64 -archives file://$RES/zeros.zip#z
run_case C9 256 -files $RES/f256
run_case C10 255 -files $RES/f256
wait_idle
apps_json > $L_DIR/rm-apps-final.json
ls -laR $R/nm-local/usercache/$U/filecache > $L_DIR/nm-filecache-ls.txt 2>&1
du -sb $R/nm-local/usercache/$U/appcache/* > $L_DIR/nm-appcache-du.txt 2>&1
echo "P=$P" >> $L_DIR/res-ls.txt
echo "== cluster done $(date '+%F %T %Z')"
