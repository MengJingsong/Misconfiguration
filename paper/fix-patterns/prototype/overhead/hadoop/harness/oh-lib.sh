#!/bin/bash
# A18 overhead and false-refusal benchmark (DESIGN-v3 6), Hadoop, single node pc82: shared functions.
# Sourced by oh-run.sh and oh-warmup.sh. Adapted from hooks/hadoop/harness/lib.sh (same conf skeleton, port check,
# GC flags, ledger option names, cleanup); that file and the frozen F2 harness are not changed.
#
# Layout (one cluster per run, fresh format): NN, DN, RM, one NM, all on this node. NN and NM run at the heap under
# test (HEAP=2g or HEAP=default = no -Xmx: the shipped Hadoop 3.4.2 default, i.e. the JVM ergonomic default); DN and
# RM run at 1 GiB in every configuration (lib.sh layout).
#
# Required env: RUN, ARM (B1 | B2 | OFF | ON; B1 and B2 are both BASE: the A/A pair), HEAP (2g | default).
#   BASE (B1, B2): $A18_BASE/hadoop-stock, no a18 options in any JVM.
#   OFF: $A18_BASE/hadoop-a18, -Da18.mode=OFF on NN and NM (other JVMs: a18.mode unset = OFF).
#   ON:  $A18_BASE/hadoop-a18, -Da18.mode=D1 with -Da18.budget on NN and NM (B_NN, B_NM required: bytes, from the
#        signed oh-budget.json); DN, RM, clients and task JVMs: a18.mode unset = OFF (OH-PACKAGE open point P2).
# Other env: RUNS_DIR (default $OH/runs), NM_MB / NM_VCORES (NM resources, OH-PACKAGE 3), VMEMOFF (1 = vmem check off),
#   NN_TMPFS (1 = NN name dir on /dev/shm),
#   A18_CSV_MS (default 500), LEDGER_DAEMONS (default "nn nm").
set -u
A18_BASE=${A18_BASE:-/mydata/jingsong-oom/a18-proto}
OH=${OH:-$A18_BASE/overhead}
OHH=${OHH:-$OH/harness}
STOCK=$A18_BASE/hadoop-stock
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f); ME=$(id -un)
ARM=${ARM:?ARM B1|B2|OFF|ON}; HEAP=${HEAP:?HEAP 2g|default}
case "$ARM" in B1|B2) CONFIG=BASE; HD=$STOCK ;; OFF) CONFIG=OFF; HD=$A18_BASE/hadoop-a18 ;; ON) CONFIG=ON; HD=$A18_BASE/hadoop-a18 ;;
  *) echo "unknown ARM $ARM"; exit 2 ;; esac
case "$HEAP" in 2g|default) ;; *) echo "HEAP must be 2g or default"; exit 2 ;; esac
R=${RUNS_DIR:-$OH/runs}/$RUN
NM_MB=${NM_MB:-49152}; NM_VCORES=${NM_VCORES:-40}; VMEMOFF=${VMEMOFF:-1}
# NN_TMPFS=1: the NameNode name dir (fsimage + edit log) on /dev/shm instead of the node's HDD (OH-PACKAGE open point P4)
NN_TMPFS=${NN_TMPFS:-0}; NNDIR=$R/nn; [ "$NN_TMPFS" = 1 ] && NNDIR=/dev/shm/oh-nn-$RUN
LEDGER_DAEMONS=${LEDGER_DAEMONS:-nn nm}
H13_SHELL=197; H13_PERCHAR=7.9612; RECLAIM_MARGIN=1048576   # frozen F2 values (budget.json), passed to the NM in ON

now() { date +%s%3N; }
log() { echo "$(now) $(date +%T) $*" | tee -a $R/run.log; }
p() { echo "<property><name>$1</name><value>$2</value></property>"; }
heap_bytes() { case "$1" in *g) echo $(( ${1%g} * 1024 * 1024 * 1024 ));; *m) echo $(( ${1%m} * 1024 * 1024 ));; *) echo "$1";; esac; }
# The shipped default: no -Xmx anywhere (hadoop-env.sh HADOOP_HEAPSIZE_MAX and yarn-env.sh YARN_NODEMANAGER_HEAPSIZE
# are commented out in 3.4.2), so the JVM ergonomic MaxHeapSize applies. Read from the same JVM binary.
default_maxheap() { $J8/bin/java -XX:+PrintFlagsFinal -version 2>/dev/null | awk '$2=="MaxHeapSize"{print $4}'; }
xmx_bytes() { if [ "$HEAP" = default ]; then default_maxheap; else heap_bytes $HEAP; fi; }

check_build() {
  case "$CONFIG" in
    BASE) [ -e $HD/share/hadoop/common/lib/a18-ledger.jar ] && { echo "BASE: $HD carries the ledger jar"; exit 2; } ;;
    OFF|ON) [ -e $HD/share/hadoop/common/lib/a18-ledger.jar ] || { echo "$CONFIG: $HD has no ledger jar"; exit 2; } ;;
  esac
  if [ "$CONFIG" = ON ]; then
    for d in $LEDGER_DAEMONS; do
      case $d in nn) [ -n "${B_NN:-}" ] || { echo "ON needs B_NN (bytes, signed oh-budget.json)"; exit 2; } ;;
                 nm) [ -n "${B_NM:-}" ] || { echo "ON needs B_NM (bytes, signed oh-budget.json)"; exit 2; } ;; esac
    done
  fi
}

# Ledger options of daemon $1 (nn | nm); empty for BASE and for daemons outside LEDGER_DAEMONS.
a18_opts() {
  local d=$1
  [ "$CONFIG" = BASE ] && return 0
  case " $LEDGER_DAEMONS " in *" $d "*) ;; *) return 0 ;; esac
  local xb; xb=$(xmx_bytes)
  if [ "$CONFIG" = OFF ]; then echo "-Da18.mode=OFF -Da18.xmx=$xb -Da18.families=2"; return 0; fi
  local b; [ $d = nn ] && b=$B_NN || b=$B_NM
  local o="-Da18.mode=D1 -Da18.xmx=$xb -Da18.families=2 -Da18.out=$R/ledger-$d -Da18.csv.ms=${A18_CSV_MS:-500} -Da18.budget=$b"
  [ $d = nm ] && o="$o -Da18.h13.shell=$H13_SHELL -Da18.h13.perchar=$H13_PERCHAR -Da18.reclaim.margin=$RECLAIM_MARGIN"
  echo "$o"
}
gc_opts() { echo "-Xloggc:$R/$1-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"; }

cluster_setup() {
  check_build
  [ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
  [ -e "$NNDIR" ] && [ "$NNDIR" != "$R/nn" ] && { echo "NN dir $NNDIR exists"; exit 2; }
  mkdir -p $R/{conf,logs,pids,tmp,nm-local,nm-logs,dn,ledger-nn,ledger-nm} $NNDIR
  cp -r $HD/etc/hadoop/. $R/conf/
  export JAVA_HOME=$J8 HADOOP_HOME=$HD HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
  export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin:/sbin
  unset HADOOP_HEAPSIZE_MAX HADOOP_HEAPSIZE_MIN YARN_NODEMANAGER_HEAPSIZE YARN_NODEMANAGER_OPTS YARN_RESOURCEMANAGER_HEAPSIZE \
        HDFS_NAMENODE_OPTS HDFS_DATANODE_OPTS YARN_RESOURCEMANAGER_OPTS HADOOP_OPTS HADOOP_CLIENT_OPTS HADOOP_USER_NAME
  ulimit -n 65536 2>/dev/null || ulimit -n 4096
  { echo '<?xml version="1.0"?><configuration>'; p fs.defaultFS hdfs://$H:8020; p hadoop.tmp.dir $R/tmp; echo '</configuration>'; } > $R/conf/core-site.xml
  { echo '<?xml version="1.0"?><configuration>'; p dfs.replication 1; p dfs.namenode.name.dir $NNDIR; p dfs.datanode.data.dir $R/dn; echo '</configuration>'; } > $R/conf/hdfs-site.xml
  { echo '<?xml version="1.0"?><configuration>'; p yarn.resourcemanager.hostname $H
    p yarn.nodemanager.aux-services mapreduce_shuffle; p yarn.nodemanager.aux-services.mapreduce_shuffle.class org.apache.hadoop.mapred.ShuffleHandler
    p yarn.nodemanager.local-dirs $R/nm-local; p yarn.nodemanager.log-dirs $R/nm-logs
    p yarn.nodemanager.resource.memory-mb $NM_MB; p yarn.nodemanager.resource.cpu-vcores $NM_VCORES
    p yarn.scheduler.maximum-allocation-mb $NM_MB
    [ "$VMEMOFF" = 1 ] && p yarn.nodemanager.vmem-check-enabled false
    echo '</configuration>'; } > $R/conf/yarn-site.xml
  { echo '<?xml version="1.0"?><configuration>'; p mapreduce.framework.name yarn
    for k in yarn.app.mapreduce.am.env mapreduce.map.env mapreduce.reduce.env; do p $k HADOOP_MAPRED_HOME=$HD; done
    echo '</configuration>'; } > $R/conf/mapred-site.xml
  diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
  diff -r -q $STOCK/etc/hadoop $HD/etc/hadoop > $R/etc-stock-vs-build.txt 2>&1
  for pt in 8020 9870 9864 9866 9867 8088 8030 8031 8032 8033 8040 8042 13562 10020 19888; do
    ss -ltn | grep -q ":$pt " && { echo "ABORT port $pt busy" >> $R/run.log; echo "ABORT port $pt busy"; exit 2; }; done
}

pid_of() { cat $R/pids/hadoop-$ME-$1.pid 2>/dev/null; }

cluster_start() {
  hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "ABORT format"; exit 2; }
  local XB; XB=$(xmx_bytes)
  local NNH="" NMH=""
  [ "$HEAP" != default ] && { NNH=$HEAP; NMH=$HEAP; }
  log "heap: HEAP=$HEAP xmx_bytes=$XB (NN, NM); DN, RM 1g"
  log "NN ledger options: $(a18_opts nn)"
  log "NM ledger options: $(a18_opts nm)"
  env ${NNH:+HADOOP_HEAPSIZE_MAX=$NNH} HDFS_NAMENODE_OPTS="$(gc_opts nn) $(a18_opts nn)" hdfs --daemon start namenode
  HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start datanode
  HADOOP_HEAPSIZE_MAX=1g yarn --daemon start resourcemanager
  env ${NMH:+YARN_NODEMANAGER_HEAPSIZE=$NMH} YARN_NODEMANAGER_OPTS="$(gc_opts nm) $(a18_opts nm)" yarn --daemon start nodemanager
  NNPID=$(pid_of namenode); NMPID=$(pid_of nodemanager); DNPID=$(pid_of datanode); RMPID=$(pid_of resourcemanager)
  [ -n "$NNPID" ] && [ -n "$NMPID" ] || { log "ABORT: NN or NM pid missing"; cluster_stop; exit 4; }
  timeout 120 hdfs dfsadmin -safemode wait > /dev/null 2>&1
  local n=0; for i in $(seq 90); do n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && break; sleep 1; done
  log "pids NN=$NNPID DN=$DNPID RM=$RMPID NM=$NMPID; RUNNING nodes=$n"
  [ "$n" -ge 1 ] || log "WARN no NM registered"
  hdfs dfs -mkdir -p /tmp/hadoop-yarn/staging /user/$ME /oh
  hdfs dfs -chmod -R 1777 /tmp
  for d in nn nm; do
    local P; [ $d = nn ] && P=$NNPID || P=$NMPID
    jcmd $P VM.flags > $R/vmflags-$d.txt 2>&1
    tr '\0' ' ' < /proc/$P/cmdline > $R/cmdline-$d.txt
    jcmd $P PerfCounter.print 2>/dev/null | grep -E '^sun\.rt\.createVmBeginTime=' | head -1 > $R/vmstart-$d.txt
    log "$d pid $P $(grep -o 'MaxHeapSize=[0-9]*' $R/vmflags-$d.txt) $(grep -o '+Use[A-Za-z]*GC' $R/vmflags-$d.txt | tr '\n' ' ')ledger START: $(grep -m1 START $R/ledger-$d/ledger.log 2>/dev/null | cut -c1-200)"
  done
  { echo "default_maxheap $(default_maxheap)"; swapon --show; free -m; uname -r; java -version 2>&1; ulimit -n; nproc; cat /proc/loadavg; } > $R/env.txt 2>&1
  { echo "build $HD"; sha256sum $HD/share/hadoop/common/lib/a18-ledger.jar $HD/share/hadoop/common/hadoop-common-3.4.2.jar \
      $HD/share/hadoop/yarn/hadoop-yarn-common-3.4.2.jar $HD/share/hadoop/mapreduce/hadoop-mapreduce-client-core-3.4.2.jar \
      $HD/share/hadoop/yarn/hadoop-yarn-server-nodemanager-3.4.2.jar 2>&1; } > $R/jars.txt
  curl -s "http://$H:8042/conf" > $R/nm-conf.xml
}

alive() { [ -n "${1:-}" ] && [ -e /proc/$1 ]; }

# Instruments (identical in every configuration): jstat -gc 1 s per measured daemon (allocation rate), RSS 1 s, CPU 1 s.
instruments_start() {
  jstat -gc -t $NNPID 1000 > $R/jstat-nn.log 2>&1 & JSTNN=$!
  jstat -gc -t $NMPID 1000 > $R/jstat-nm.log 2>&1 & JSTNM=$!
  ( while alive $NNPID || alive $NMPID; do
      echo "$(now) $(awk '/VmRSS/{print $2}' /proc/$NNPID/status 2>/dev/null || echo -) $(awk '/VmRSS/{print $2}' /proc/$NMPID/status 2>/dev/null || echo -)"; sleep 1; done ) > $R/rss.log 2>&1 &
  SAMP=$!
  # CPU 1 s: epoch_ms nn_ticks nm_ticks node_busy node_total (utime + stime; /proc/stat busy = total - idle - iowait)
  ( while alive $NNPID || alive $NMPID; do
      echo "$(now) $(awk '{print $14 + $15}' /proc/$NNPID/stat 2>/dev/null || echo -) $(awk '{print $14 + $15}' /proc/$NMPID/stat 2>/dev/null || echo -) $(awk '/^cpu /{t=0; for(i=2;i<=NF;i++) t+=$i; print t - $5 - $6, t}' /proc/stat)"; sleep 1; done ) > $R/cpu-samples.log 2>&1 &
  CSAMP=$!
}

# CPU snapshot: epoch_ms tag nn_utime nn_stime nm_utime nm_stime node_busy node_total (clock ticks; CLK_TCK in cpu.log header)
cpu_snap() {
  local nn nm node
  nn=$(awk '{print $14, $15}' /proc/$NNPID/stat 2>/dev/null || echo "- -")
  nm=$(awk '{print $14, $15}' /proc/$NMPID/stat 2>/dev/null || echo "- -")
  node=$(awk '/^cpu /{t=0; for(i=2;i<=NF;i++) t+=$i; print t - $5 - $6, t}' /proc/stat)
  echo "$(now) $1 $nn $nm $node" >> $R/cpu.log
}
phase_begin() { [ -e $R/cpu.log ] || echo "# CLK_TCK $(getconf CLK_TCK) nproc $(nproc)" > $R/cpu.log; cpu_snap "$1:BEGIN"; log "PHASE $1 BEGIN"; }
phase_end() { cpu_snap "$1:END"; log "PHASE $1 END rc=$2"; }

# After the measured phases only (forces a full GC): class histograms, JMX dumps, last ledger rows.
post_phase() {
  for d in nn nm; do
    local P; [ $d = nn ] && P=$NNPID || P=$NMPID
    alive $P || { log "WARN $d not alive at post_phase"; continue; }
    local port; [ $d = nn ] && port=9870 || port=8042
    curl -s -m 20 "http://$H:$port/jmx" > $R/jmx-$d-end.json
    jcmd $P GC.class_histogram > $R/histo-$d-end.txt 2>&1
    log "histo $d: Total=$(awk '/^Total/{print $2" "$3}' $R/histo-$d-end.txt) a18-classes=$(awk '$4 ~ /a18\.ledger\.|A18/ {n+=$2; b+=$3} END{print n+0" "b+0}' $R/histo-$d-end.txt); ledger: $(tail -1 $R/ledger-$d/ledger.csv 2>/dev/null | cut -c1-300)"
  done
}

cluster_stop() {
  local st=""
  for d in NN DN RM NM; do local v=${d}PID; if alive ${!v:-}; then st="$st $d=alive"; else st="$st $d=exited"; fi; done
  log "daemons at stop:$st"
  kill ${JSTNN:-} ${JSTNM:-} ${SAMP:-} ${CSAMP:-} 2>/dev/null
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager; hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 3
  for v in NMPID RMPID DNPID NNPID; do alive ${!v:-} && kill -9 ${!v} 2>/dev/null; done
  # containers are session leaders under the DefaultContainerExecutor: kill their sessions (never our own session)
  local MYSID; MYSID=$(ps -o sid= -p $$ | tr -d ' ')
  for q in $(ps -ww -u $ME -o pid=,args= | awk -v c="$R/" '(index($0,c) || /w3-container\.sh/) && !/awk/ && !/oh-run\.sh/ && !/oh-warmup\.sh/ && !/queue-oh\.sh/ {print $1}'); do
    s=$(ps -o sid= -p $q 2>/dev/null | tr -d ' '); [ -n "$s" ] && [ "$s" != "$MYSID" ] && kill -9 -- -$s 2>/dev/null; kill -9 $q 2>/dev/null; done
  sleep 1
  { for d in nn nm; do echo "--- $d ledger actions"; awk '{print $8}' $R/ledger-$d/ledger.log 2>/dev/null | cut -d= -f1 | sort | uniq -c
      echo "--- $d refusals by site/owner"; awk '$8=="REFUSE"{print $2" "$3}' $R/ledger-$d/ledger.log 2>/dev/null | sort | uniq -c | head
      echo "--- $d last ledger.csv row"; tail -1 $R/ledger-$d/ledger.csv 2>/dev/null; done
    echo "--- nm hook events"; awk '{print $8}' $R/ledger-nm/hook-events.log 2>/dev/null | sort | uniq -c
    echo "--- OutOfMemoryError in daemon logs"; grep -l 'OutOfMemoryError' $R/logs/*.log $R/logs/*.out 2>/dev/null
    echo "--- System.gc() collections"; for d in nn nm; do echo "$d $(grep -c 'System.gc()' $R/$d-gc.log 2>/dev/null)"; done
  } > $R/endpoint.txt 2>&1
  # mapreduce job history files (task timings), before HDFS is removed: copied by the workload function
  rm -rf -- "${R:?}/nm-local" "${R:?}/dn" "${R:?}/nn" "${R:?}/tmp" "${R:?}/nm-logs"
  case "$NNDIR" in /dev/shm/oh-nn-*) rm -rf -- "$NNDIR" ;; esac
  log "done; leftover processes: $(ps -ww -u $ME -o pid=,args= | awk -v c="$R/" '(index($0,c) || /w3-container\.sh/) && !/awk/ && !/oh-run\.sh/ && !/oh-warmup\.sh/ && !/queue-oh\.sh/' | grep -c .)"
}
