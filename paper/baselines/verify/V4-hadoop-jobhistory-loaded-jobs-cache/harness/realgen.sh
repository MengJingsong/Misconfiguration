#!/bin/bash
# V4 real jobs for F / A-REAL (case.md §2.8): sleep jobs as alice, every job setting default (-mt 1 -rt 1 -r 0).
# Usage: realgen.sh <tag> <maps> <count>. Starts RM + NM + staging JHS, runs the jobs one after another, waits for the
# history files to reach done/, stops every YARN daemon and the staging JHS. Writes $BASE/sets/real-<tag>.list.
set -u
H=$(dirname $0); . $H/env.sh
export HADOOP_CONF_DIR=$CB HADOOP_LOG_DIR=$BASE/daemon-logs HADOOP_PID_DIR=$BASE/pids
TAG=$1; M=$2; C=$3
$H/setup.sh yarn-start; $H/setup.sh stage-jhs-start; sleep 10
for k in $(seq $C); do
  t0=$(now)
  HADOOP_USER_NAME=alice hadoop jar $HD/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar sleep \
    -m $M -r 0 -mt 1 -rt 1 > $BASE/sets/real-$TAG-$k.log 2>&1
  J=$(grep -o 'Job job_[0-9_]* completed successfully' $BASE/sets/real-$TAG-$k.log | awk '{print $2}')
  echo "$J $M $(( ($(now) - t0) / 1000 ))s $(grep -c 'completed successfully' $BASE/sets/real-$TAG-$k.log)" | tee -a $BASE/sets/real-$TAG.list
done
DI=/tmp/hadoop-yarn/staging/history/done_intermediate/alice
for i in $(seq 60); do n=$(hdfs dfs -ls $DI 2>/dev/null | grep -c "jhist\|summary\|conf.xml"); [ "$n" = 0 ] && break; sleep 10; done
echo "intermediate left: $n" | tee -a $BASE/sets/real-$TAG.list
$H/setup.sh stage-jhs-stop; $H/setup.sh yarn-stop
sleep 3; ps -u $ME -o pid=,args= | awk '/proc_(resourcemanager|nodemanager|historyserver)/ && !/awk/ {print "LEFT", $1}'
echo REALGEN-DONE $TAG
