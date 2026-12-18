#!/bin/bash
# A18 overhead benchmark, one run = one fresh cluster, one workload, one arm, one heap (OH-PACKAGE 2-4).
# Env: RUN ARM(B1|B2|OFF|ON) HEAP(2g|default) WL(nnbench|terasort|cfail) [ROUND] [B_NN B_NM for ON] (oh-lib.sh env)
# Workload sizes (OH-PACKAGE 2; smokes pass smaller values):
#   nnbench:  NNThroughputBenchmark against the NN over RPC (-fs hdfs://...), client from hadoop-stock in every arm,
#             ops create (NB_FILES, -close), mkdirs (NB_DIRS), fileStatus (NB_FILES), NB_THREADS threads, -blockSize 1 MiB
#   terasort: TeraGen TS_ROWS rows (100 B each; 10 GB = 100,000,000) with TS_MAPS maps, TeraSort TS_REDUCES reducers;
#             TeraSort maps = one per TeraGen file (TS_MAPS)
#   cfail:    one DistributedShell app, CF_CONTAINERS containers, each makes CF_FILES stderr-matching 255-char files in
#             its log dir, even container sequence numbers exit 1 (50 %), odd exit 0
# Every phase is bracketed by "PHASE <name> BEGIN/END rc=" in run.log and CPU snapshots in cpu.log.
set -u
RUN=${RUN:?}; WL=${WL:?nnbench|terasort|cfail}; ROUND=${ROUND:-0}
NB_THREADS=${NB_THREADS:-64}; NB_FILES=${NB_FILES:-500000}; NB_DIRS=${NB_DIRS:-500000}; NB_PER_DIR=${NB_PER_DIR:-1000}
TS_ROWS=${TS_ROWS:-100000000}; TS_MAPS=${TS_MAPS:-200}; TS_REDUCES=${TS_REDUCES:-20}
CF_CONTAINERS=${CF_CONTAINERS:-100}; CF_FILES=${CF_FILES:-100}
SMOKE=${SMOKE:-0}
. ${OHH:-/mydata/jingsong-oom/a18-proto/overhead/harness}/oh-lib.sh
cluster_setup
log "RUN=$RUN WL=$WL ARM=$ARM CONFIG=$CONFIG HEAP=$HEAP ROUND=$ROUND SMOKE=$SMOKE B_NN=${B_NN:-} B_NM=${B_NM:-} NM_MB=$NM_MB NM_VCORES=$NM_VCORES VMEMOFF=$VMEMOFF NN_TMPFS=$NN_TMPFS LEDGER_DAEMONS=$LEDGER_DAEMONS NB_THREADS=$NB_THREADS NB_FILES=$NB_FILES NB_DIRS=$NB_DIRS TS_ROWS=$TS_ROWS TS_MAPS=$TS_MAPS TS_REDUCES=$TS_REDUCES CF_CONTAINERS=$CF_CONTAINERS CF_FILES=$CF_FILES"
cluster_start
instruments_start
log "settle 20 s"; sleep 20

nnbench_op() { # $1 op, then op args
  local op=$1; shift
  phase_begin nn-$op
  env HADOOP_HOME=$STOCK HADOOP_CLIENT_OPTS="-Xmx8g" HADOOP_LOG_DIR=$R/logs-client \
    timeout 3600 $STOCK/bin/hadoop org.apache.hadoop.hdfs.server.namenode.NNThroughputBenchmark -fs hdfs://$H:8020 \
    -op $op -threads $NB_THREADS "$@" > $R/nnbench-$op.out 2>&1
  local rc=$?
  phase_end nn-$op $rc
  log "nnbench $op: $(grep -E -o '(# operations|Elapsed Time|Ops per sec|Average Time): *[0-9.]+' $R/nnbench-$op.out | tr '\n' ' ')"
}

case "$WL" in
  nnbench)
    nnbench_op create -files $NB_FILES -filesPerDir $NB_PER_DIR -blockSize 1048576 -close
    nnbench_op mkdirs -dirs $NB_DIRS -dirsPerDir $NB_PER_DIR
    nnbench_op fileStatus -files $NB_FILES -filesPerDir $NB_PER_DIR -blockSize 1048576
    ;;
  terasort)
    EX=$HD/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar
    phase_begin teragen
    timeout 7200 yarn jar $EX teragen -Dmapreduce.job.maps=$TS_MAPS $TS_ROWS /oh/tera-in > $R/teragen.out 2>&1; rc=$?
    phase_end teragen $rc
    log "teragen: $(grep -o -E 'Job job_[0-9_]* (completed successfully|failed[^ ]*)' $R/teragen.out | tr '\n' ' ') files=$(hdfs dfs -ls /oh/tera-in 2>/dev/null | grep -c part-)"
    phase_begin terasort
    timeout 7200 yarn jar $EX terasort -Dmapreduce.job.reduces=$TS_REDUCES /oh/tera-in /oh/tera-out > $R/terasort.out 2>&1; rc=$?
    phase_end terasort $rc
    log "terasort: $(grep -o -E 'Job job_[0-9_]* (completed successfully|failed[^ ]*)|Launched (map|reduce) tasks=[0-9]*|Shuffled Maps =[ 0-9]*|Failed Shuffles=[0-9]*' $R/terasort.out | tr '\n' ' ')"
    mkdir -p $R/jhist
    hdfs dfs -get '/tmp/hadoop-yarn/staging/history/done_intermediate/*/*.jhist' $R/jhist/ > /dev/null 2>&1
    log "jhist files: $(ls $R/jhist | tr '\n' ' ')"
    [ "$SMOKE" = 1 ] && { timeout 1800 yarn jar $EX teravalidate /oh/tera-out /oh/tera-val > $R/teravalidate.out 2>&1; log "teravalidate rc=$? $(hdfs dfs -cat /oh/tera-val/part-r-00000 2>/dev/null | tr '\n' ' ' | cut -c1-200)"; }
    ;;
  cfail)
    DSJ=$HD/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar
    phase_begin cfail
    timeout 3600 yarn jar $DSJ org.apache.hadoop.yarn.applications.distributedshell.Client -jar $DSJ \
      -shell_command "bash $OHH/w3-container.sh $CF_FILES" -num_containers $CF_CONTAINERS -container_memory 128 \
      -master_memory 512 -timeout 3600000 > $R/cfail-client.log 2>&1; rc=$?
    phase_end cfail $rc
    APP=$(grep -o 'application_[0-9]*_[0-9]*' $R/cfail-client.log | head -1)
    curl -s -m 10 "http://$H:8088/ws/v1/cluster/apps/$APP" > $R/cfail-app.json
    log "cfail app=$APP $(python3 -I -c 'import json,sys; a=json.load(open(sys.argv[1]))["app"]; print("state", a["state"], "final", a["finalStatus"], "elapsed_ms", a["elapsedTime"])' $R/cfail-app.json 2>&1) exited_failure=$(grep -c 'to EXITED_WITH_FAILURE' $R/logs/*nodemanager*.log) exited_success=$(grep -c 'to EXITED_WITH_SUCCESS' $R/logs/*nodemanager*.log)"
    ;;
  *) log "unknown WL $WL" ;;
esac

post_phase
cluster_stop
