#!/bin/bash
# V4 staging (case.md §2.5): generate COUNT synthetic jobs of N tasks as user alice into alice's done_intermediate,
# validate each with JobHistoryParser, outside any JHS. Usage: gen.sh <tsPrefix13> <firstSeq> <count> <N> [validateXmx]
# Job ids: job_<tsPrefix13>_<seq 4 digits>. Writes $BASE/sets/<ts>.list (job id, N, bytes).
set -u
. $(dirname $0)/env.sh
export HADOOP_CONF_DIR=$CB
TS=$1; FIRST=$2; COUNT=$3; N=$4; VX=${5:-8g}
SEED=$(ls $BASE/seed/job_*.jhist); SID=$(basename $SEED | cut -d- -f1)
DI=/tmp/hadoop-yarn/staging/history/done_intermediate/alice
CP=$HN/classes:$(hadoop classpath)
mkdir -p $BASE/sets
for s in $(seq $FIRST $(( FIRST + COUNT - 1 ))); do
  J=$(printf "job_%s_%04d" $TS $s)
  HADOOP_USER_NAME=alice java -Xmx8g -cp $CP org.apache.hadoop.mapreduce.jobhistory.JhistScale gen $SEED \
    $BASE/seed/${SID}_conf.xml $BASE/seed/$SID.summary $N $J alice $DI 2>> $BASE/sets/gen.err | tee -a $BASE/sets/gen.log
  F=$(hdfs dfs -ls $DI 2>/dev/null | awk '{print $NF}' | grep "/$J-.*\.jhist$")
  V=$(java -Xmx$VX -cp $CP org.apache.hadoop.mapreduce.jobhistory.JhistScale validate $F 2>> $BASE/sets/gen.err)
  echo "$V" | tee -a $BASE/sets/gen.log
  B=$(hdfs dfs -stat %b $F 2>/dev/null)
  echo "$J $N $B" >> $BASE/sets/$TS.list
done
