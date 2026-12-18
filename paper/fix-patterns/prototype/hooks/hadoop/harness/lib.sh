#!/bin/bash
# A18 Hadoop NodeManager harness: shared functions (sourced by run-b8.sh, run-b13.sh, run-combined.sh, smoke.sh).
# Adapted from the cases' run.sh (H-B8: experiments/OOM-exp/hadoop/cases/mapreduce.reduce.shuffle.indexcache.mb--
# uncounted-variant-mapid-keys/harness/run.sh; H-B13: .../yarn.nodemanager.container-diagnostics-maximum-size--
# stderr-glob-names-joined-capacity-kept/harness/run.sh). Single node: NN, DN, RM, and one NodeManager (the victim)
# in the foreground under an exit-status wrapper. Run data under $A18_BASE/runs/<run>/, never /proj.
#
# Required env of the caller: RUN, MODE (STOCK|OFF|SIMPLE|SIMPLE_PLUS|BREAKER|THROWER|PERSITE|PARTITION|D1|D1_NOGC|D14).
#   STOCK runs the unpatched distribution ($A18_BASE/hadoop-stock, a copy of the base distribution; HD overrides) with
#   no a18 options; every other mode runs hadoop-a18.
# Ledger env: BUDGET (bytes or 1.5g; REQUIRED for every charging mode, ERRATUM-F1 E-Q6; set from F2's budget.json),
#   FAMILIES (default 2, E-Q7), HEAP (NM -Xmx, default 2g), DIAG_HPROF=1 (diagnostic run: dumpHeap(live) at 0.9 B),
#   A18_CSV_MS (default 500), H13_SHELL / H13_PERCHAR (-Da18.h13.shell / -Da18.h13.perchar, the D1 listing size per
#   entry; unset = the hook defaults 2,094 / 0; set from F2's h13.json), RECLAIM_MARGIN (-Da18.reclaim.margin; unset =
#   1 MiB), A18_XMX (-Da18.xmx; default = HEAP; only the BREAKER trip test lowers it, see README).
# Other env: DUMP=1 (HeapDumpOnOutOfMemoryError), NMEXTRA (extra yarn-site properties), AMPCT (CapacityScheduler
#   maximum-am-resource-percent; default 0.5 in EVERY mode, STOCK and OFF included: a declared environment deviation
#   from the case's shipped 0.1, owner ruling 2026-12-16, so the H-B13 victim AM runs next to the attacker's AM).
set -u
A18_BASE=${A18_BASE:-/mydata/jingsong-oom/a18-proto}
if [ "${MODE:-}" = STOCK ]; then HD=${HD:-$A18_BASE/hadoop-stock}; else HD=${HD:-$A18_BASE/hadoop-a18}; fi
HN=${HN:-$A18_BASE/harness}
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f); ME=$(id -un)
R=${RUNS_DIR:-$A18_BASE/runs}/$RUN   # RUNS_DIR: F2 runs use $A18_BASE/f2
MODE=${MODE:?MODE}; HEAP=${HEAP:-2g}; FAMILIES=${FAMILIES:-2}; DUMP=${DUMP:-1}; NMEXTRA=${NMEXTRA:-}; AMPCT=${AMPCT:-0.5}

now() { date +%s%3N; }
log() { echo "$(now) $(date +%T) $*" | tee -a $R/run.log; }
p() { echo "<property><name>$1</name><value>$2</value></property>"; }
heap_bytes() { case "$1" in *g) echo $(( ${1%g} * 1024 * 1024 * 1024 ));; *m) echo $(( ${1%m} * 1024 * 1024 ));; *) echo "$1";; esac; }

a18_check_mode() {
  case "$MODE" in
    STOCK) [ -e $HD/share/hadoop/common/lib/a18-ledger.jar ] && { echo "STOCK: $HD carries the ledger jar"; exit 2; } ;;
    OFF|BREAKER) ;;
    SIMPLE|SIMPLE_PLUS|THROWER|PERSITE|PARTITION|D1|D1_NOGC|D14)
      [ -n "${BUDGET:-}" ] || { echo "MODE=$MODE needs BUDGET (ERRATUM-F1 E-Q6: pass B explicitly)"; exit 2; } ;;
    *) echo "unknown MODE $MODE"; exit 2 ;;
  esac
}

# The NodeManager's ledger options (all modes pass a18.mode; OFF runs the stock code path).
a18_nm_opts() {
  [ "$MODE" = STOCK ] && return 0
  local o="-Da18.mode=$MODE -Da18.xmx=${A18_XMX:-$(heap_bytes $HEAP)} -Da18.families=$FAMILIES -Da18.out=$R/ledger -Da18.csv.ms=${A18_CSV_MS:-500}"
  [ -n "${BUDGET:-}" ] && o="$o -Da18.budget=$BUDGET"
  [ -n "${H13_SHELL:-}" ] && o="$o -Da18.h13.shell=$H13_SHELL"
  [ -n "${H13_PERCHAR:-}" ] && o="$o -Da18.h13.perchar=$H13_PERCHAR"
  [ -n "${RECLAIM_MARGIN:-}" ] && o="$o -Da18.reclaim.margin=$RECLAIM_MARGIN"
  [ "${DIAG_HPROF:-0}" = 1 ] && o="$o -Da18.diag.hprof=$R/diag-0.9B.hprof"
  echo "$o"
}

cluster_setup() {
  a18_check_mode
  [ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
  mkdir -p $R/{conf,logs,pids,tmp,nm-local,nm-logs,nn,dn,ledger}
  cp -r $HD/etc/hadoop/. $R/conf/
  export JAVA_HOME=$J8 HADOOP_HOME=$HD HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
  export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin:/sbin
  unset HADOOP_HEAPSIZE_MAX YARN_NODEMANAGER_HEAPSIZE YARN_NODEMANAGER_OPTS HADOOP_OPTS HADOOP_USER_NAME
  ulimit -n 65536 2>/dev/null || ulimit -n 4096
  { echo '<?xml version="1.0"?><configuration>'; p fs.defaultFS hdfs://$H:8020; p hadoop.tmp.dir $R/tmp; echo '</configuration>'; } > $R/conf/core-site.xml
  { echo '<?xml version="1.0"?><configuration>'; p dfs.replication 1; p dfs.namenode.name.dir $R/nn; p dfs.datanode.data.dir $R/dn; echo '</configuration>'; } > $R/conf/hdfs-site.xml
  { echo '<?xml version="1.0"?><configuration>'; p yarn.resourcemanager.hostname $H
    p yarn.nodemanager.aux-services mapreduce_shuffle; p yarn.nodemanager.aux-services.mapreduce_shuffle.class org.apache.hadoop.mapred.ShuffleHandler
    p yarn.nodemanager.local-dirs $R/nm-local; p yarn.nodemanager.log-dirs $R/nm-logs
    [ -n "${VMEMOFF:-}" ] && p yarn.nodemanager.vmem-check-enabled false
    echo "$NMEXTRA"; echo '</configuration>'; } > $R/conf/yarn-site.xml
  { echo '<?xml version="1.0"?><configuration>'; p mapreduce.framework.name yarn
    for k in yarn.app.mapreduce.am.env mapreduce.map.env mapreduce.reduce.env; do p $k HADOOP_MAPRED_HOME=$HD; done
    echo '</configuration>'; } > $R/conf/mapred-site.xml
  if [ "$AMPCT" != 0.1 ]; then # 0.1 is the shipped value; the default here is 0.5 (declared deviation)
    python3 -I - $R/conf/capacity-scheduler.xml "$AMPCT" <<'PY'
import sys, re
p, v = sys.argv[1], sys.argv[2]
t = open(p).read()
t2, n = re.subn(r"(<name>yarn.scheduler.capacity.maximum-am-resource-percent</name>\s*<value>)[^<]*(</value>)", r"\g<1>" + v + r"\g<2>", t)
assert n == 1, n
open(p, "w").write(t2)
PY
  fi
  diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
  for pt in 8020 9870 9864 9866 9867 8088 8030 8031 8032 8033 8040 8042 13562; do ss -ltn | grep -q ":$pt " && { log "ABORT port $pt busy"; exit 2; }; done
}

# Starts NN, DN, RM (1 GiB each) and the victim NodeManager (HEAP, ledger MODE) in the foreground under a wrapper.
cluster_start() {
  hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "ABORT format"; exit 2; }
  HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start namenode
  HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start datanode
  HADOOP_HEAPSIZE_MAX=1g yarn --daemon start resourcemanager
  local INSTR="-Xloggc:$R/nm-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
  [ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
  local A18OPTS; A18OPTS=$(a18_nm_opts)
  log "NM ledger options: $A18OPTS"
  env YARN_NODEMANAGER_HEAPSIZE=$HEAP YARN_NODEMANAGER_OPTS="$INSTR $A18OPTS" HADOOP_ROOT_LOGGER=INFO,RFA HADOOP_LOGFILE=nm.log \
    setsid bash -c "yarn nodemanager > $R/nm.out 2>&1; echo \"exit=\$? \$(date +%s%3N)\" > $R/nm.exit" < /dev/null > /dev/null 2>&1 &
  PID=""
  for i in $(seq 60); do
    PID=$(ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R/logs" '/proc_nodemanager/ && index($0,c) && !/awk/ {print $1}' | head -1)
    [ -n "$PID" ] && break; sleep 0.5; done
  [ -n "$PID" ] || { log "ABORT: NM pid not found"; pkill -f "log.dir=$R/logs"; exit 4; }
  echo $PID > $R/victim.pid
  timeout 120 hdfs dfsadmin -safemode wait > /dev/null 2>&1
  local n=0; for i in $(seq 90); do n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && break; sleep 1; done
  log "NM pid $PID; RUNNING nodes=$n; ledger START: $(grep -m1 START $R/ledger/ledger.log 2>/dev/null | cut -c1-300)"
  [ "$n" -ge 1 ] || log "WARN no NM registered"
  hdfs dfs -mkdir -p /tmp/hadoop-yarn/staging /user/mallory/b8 /user/victim
  hdfs dfs -chmod -R 1777 /tmp; hdfs dfs -chown -R mallory /user/mallory; hdfs dfs -chown victim /user/victim
  sudo -n dmesg 2>/dev/null | wc -l > $R/dmesg.start
  jcmd $PID VM.flags > $R/vmflags.txt 2>&1
  tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
  local CG; CG=$(cut -d: -f3 /proc/$PID/cgroup)
  { echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max 2>&1)"; swapon --show; free -m; uname -r; java -version 2>&1; ulimit -n; nproc; } > $R/env.txt 2>&1
  { echo "hadoop-a18 jars:"; sha256sum $HD/share/hadoop/common/lib/a18-ledger.jar $HD/share/hadoop/common/hadoop-common-3.4.2.jar \
      $HD/share/hadoop/yarn/hadoop-yarn-common-3.4.2.jar $HD/share/hadoop/mapreduce/hadoop-mapreduce-client-core-3.4.2.jar \
      $HD/share/hadoop/yarn/hadoop-yarn-server-nodemanager-3.4.2.jar; } > $R/jars.txt 2>&1
  curl -s "http://$H:8042/conf" > $R/nm-conf.xml
  log "victim pid $PID; $(grep -o 'MaxHeapSize=[0-9]*' $R/vmflags.txt)"
}

alive() { [ -e /proc/$PID ] && ! [ -e $R/nm.exit ]; }

# Instruments: RSS sampler 1 s, jstat 1 s, NM web probe 1 s (one line per op: epoch seq OK|ERR latency_ms, DESIGN 5.0).
instruments_start() {
  ( while [ -e /proc/$PID ]; do echo "$(now) $(awk '/VmRSS/{r=$2} /VmHWM/{h=$2} /Threads/{t=$2} END{print r, h, t}' /proc/$PID/status 2>/dev/null)"; sleep 1; done ) > $R/sampler.log 2>&1 &
  SAMP=$!
  bash $HN/probe-nm.sh "http://$H:8042/ws/v1/node/info" > $R/probe-nm.log 2>&1 &
  PROBE=$!
  jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
  JST=$!
}

histo() { # $1 tag (forces a full GC: never during an attack)
  jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1
  log "histo $1: IndexInformation=$(awk '/IndexCache\$(A18)?IndexInformation$/{s+=$2} END{print s+0}' $R/histo-$1.txt) [C=$(awk '$4=="[C"{print $2" "$3}' $R/histo-$1.txt) [B=$(awk '$4=="[B"{print $2" "$3}' $R/histo-$1.txt) Total=$(awk '/^Total/{print $2" "$3}' $R/histo-$1.txt)"
}

# Ledger state: last ledger.csv row (used, budget, per-site held, refusals, ...).
ledger_row() { tail -1 $R/ledger/ledger.csv 2>/dev/null | cut -c1-600; }

# Drift check (a): asks the IndexCache hook for an independent recount (ledger-recount.log).
recount() { [ -d $R/ledger ] && touch $R/ledger/recount.request && sleep 3 && log "recount: $(tail -6 $R/ledger/ledger-recount.log 2>/dev/null | tr '\n' ';')"; }

app_state() { curl -s -m 5 "http://$H:8088/ws/v1/cluster/apps/$1" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["app"]["state"])' 2>/dev/null; }

cluster_stop() {
  local VICTIM; if alive; then VICTIM=alive; else VICTIM=exited; fi
  log "victim NM=$VICTIM $(cat $R/nm.exit 2>/dev/null); ledger: $(ledger_row)"
  kill ${PROBE:-} ${SAMP:-} ${JST:-} ${VPROBE:-} 2>/dev/null
  yarn --daemon stop resourcemanager; hdfs --daemon stop datanode; hdfs --daemon stop namenode
  kill $PID 2>/dev/null; sleep 5; kill -9 $PID 2>/dev/null
  # containers are session leaders under the DefaultContainerExecutor: kill their sessions
  for q in $(ps -ww -u $ME -o pid=,args= | awk -v c="$R/" '(index($0,c) || /b13-container\.sh/ || /mkfiles\.py/ || /b13-victim\.sh/) && !/awk/ && !/run-[a-z0-9]*\.sh/ && !/smoke\.sh/ {print $1}'); do
    s=$(ps -o sid= -p $q 2>/dev/null | tr -d ' '); [ -n "$s" ] && [ "$s" != "$$" ] && kill -9 -- -$s 2>/dev/null; kill -9 $q 2>/dev/null; done
  sleep 1
  local L=$R/logs/nm.log
  { echo "victim NM=$VICTIM"; echo "nm.exit: $(cat $R/nm.exit 2>/dev/null)"
    echo "--- ledger START"; grep -m1 START $R/ledger/ledger.log 2>/dev/null
    echo "--- ledger actions"; awk '{print $7" "$8}' $R/ledger/ledger.log 2>/dev/null | cut -d= -f1 | sort | uniq -c
    echo "--- refusals by site/owner"; awk '$8=="REFUSE"{print $2" "$3}' $R/ledger/ledger.log 2>/dev/null | sort | uniq -c | head
    echo "--- last ledger.csv row"; head -1 $R/ledger/ledger.csv 2>/dev/null; tail -1 $R/ledger/ledger.csv 2>/dev/null
    echo "--- hook events (v3 GUARD_OVERBUDGET, never evicts; v6 EVICT per evicted owner)"; grep -v EVICT $R/ledger/hook-events.log 2>/dev/null | tail -20; echo "guard events: $(grep -c GUARD_OVERBUDGET $R/ledger/hook-events.log 2>/dev/null || echo 0)"
    echo "--- ledger evictions by owner (v6 EVICT lines: count, bytes)"; awk '$8=="EVICT"{split($9,a,"="); n[$3]+=a[2]; b[$3]+=$4} END {for (o in n) print o, n[o], b[o]}' $R/ledger/hook-events.log 2>/dev/null | sort
    echo "--- first OutOfMemoryError in NM log (with 30 lines)"; grep -n -m1 -B2 -A30 'OutOfMemoryError' $L
    echo "--- markers"; grep -n -E 'OutOfMemoryError|FATAL|Halting|SHUTDOWN_MSG|Error Reading IndexFile|A18|Shuffle error\. Channel|Error in dispatcher|IndexCache|Container launch failed|Failed to get tail' $L | cut -c1-300 | head -60
    echo "--- nm.out (non-ulimit lines)"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $R/nm.out | head -30
    echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
    echo "--- dmesg oom"; sudo -n dmesg -T 2>/dev/null | tail -n +$(( $(cat $R/dmesg.start 2>/dev/null || echo 0) + 1 )) | grep -i -E 'oom|killed process' | tail -5
  } > $R/endpoint.txt 2>&1
  # per-run summary (review M2/B1, 2026-12-17): refusals and ledger evictions by owner class (attacker / other),
  # R(attacker), the held check against HELD_THRESHOLD (0.85 x H + delta of the case; env, optional)
  python3 -I $HN/a18-summary.py $R > $R/summary.json 2>> $R/run.log && log "summary: $(python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print("refusals", d["refusals"], "evictions", d["evictions"], "R_attacker", d["R_attacker"], "held", {k: d["held_check"].get(k) for k in ("full_gcs_in_window", "max_old_after_full_gc", "threshold", "pass")})' $R/summary.json)"
  find "${R:?}/nm-logs" -mindepth 3 -maxdepth 3 -name 'stderr.STDERR.*' -delete 2>/dev/null
  rm -rf -- "${R:?}/nm-local" "${R:?}/dn" "${R:?}/nn" "${R:?}/tmp"
  log "done; leftover processes: $(ps -ww -u $ME -o pid=,args= | awk -v c="$R/" '(index($0,c) || /b13-container\.sh/ || /mkfiles\.py/ || /b13-victim\.sh/) && !/awk/ && !/run-[a-z0-9]*\.sh/ && !/smoke\.sh/' | grep -c .)"
}

# ---------------------------------------------------------------- H-B8 pieces
# The attacker's hold job (IxFloodOL submit): writes $R/state (job, attempt A, host, port, shuffle secret).
b8_submit() {
  CP=$(hadoop classpath)
  log "submit H-B8 attacker job (mallory)"
  HADOOP_USER_NAME=mallory timeout 900 java -Xmx2g -cp $HN/ixflood-ol.jar:$CP IxFloodOL submit --state $R/state --hold-job 7200 > $R/submit-b8.log 2>&1
  B8APP=$(grep -o 'app=application_[0-9_]*' $R/submit-b8.log | head -1 | cut -d= -f2)
  log "H-B8 submit app=$B8APP $(grep -E 'map attempt|reducer running' $R/submit-b8.log | cut -d' ' -f2- | tr '\n' ' ')"
  [ -s $R/state ] || log "WARN: no H-B8 state file"
}
# Open-loop fetches (R-M8): b8_fetch <keys> <rate> [extra IxFloodOL args]
b8_fetch() {
  local K=$1 RATE=$2; shift 2
  log "H-B8 fetch keys=$K rate=$RATE mode=${B8MODE:-variant} $*"
  HADOOP_USER_NAME=mallory java -Xmx2g -cp $HN/ixflood-ol.jar:$CP IxFloodOL fetch --state $R/state --mode ${B8MODE:-variant} --len ${LEN:-4000} \
    --keys $K --rate $RATE --threads ${THREADS:-32} "$@" >> $R/attacker-b8.log 2>> $R/attacker-b8.err
  log "H-B8 fetch end: $(grep TOTAL $R/attacker-b8.log | tail -1)"
}
b8_stop_job() {
  HADOOP_USER_NAME=mallory hdfs dfs -touchz /user/mallory/b8/stop
  for i in $(seq 90); do s=$(app_state $B8APP); case "$s" in FINISHED|FAILED|KILLED) break;; esac; alive || break; sleep 2; done
  log "H-B8 attacker app $B8APP state=$(app_state $B8APP)"
}
b8_victim_jobs() { # the case's post-attack victim jobs (2 x sleep -m 4 -r 1, 60 s apart)
  for v in 1 2; do
    alive || break
    local t; t=$(now)
    HADOOP_USER_NAME=victim timeout 400 yarn jar $HD/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar sleep -m 4 -r 1 -mt 100 -rt 100 > $R/victim-job$v.log 2>&1
    log "victim job $v rc=$? in $(( $(now) - t )) ms: $(grep -o -E 'Job job_[0-9_]* (completed successfully|failed[^ ]*)|Shuffled Maps =[ 0-9]*|Failed Shuffles=[0-9]*' $R/victim-job$v.log | tr '\n' ' ')"
    [ "$v" = 1 ] && sleep ${VICTIM_GAP:-60}
  done
}

# ---------------------------------------------------------------- H-B13 pieces
DSJ_REL=share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar
# The victim probe (DESIGN 5.0, A23): a distributed-shell AM of user victim, started before the attack, whose one
# container exits 1 and is relaunched every 30 s by the retry policy; each launch appends to $R/victim-launches.log.
# victim-monitor.sh turns that into one probe line per 30 s (epoch seq OK|ERR gap_ms).
b13_victim_start() {
  local DSJ=$HD/$DSJ_REL
  : > $R/victim-launches.log
  HADOOP_USER_NAME=victim setsid yarn jar $DSJ org.apache.hadoop.yarn.applications.distributedshell.Client -jar $DSJ \
    -shell_command "bash $HN/b13-victim.sh $R/victim-launches.log ${VFILES:-0}" -num_containers 1 -timeout 14400000 \
    -container_retry_policy 1 -container_max_retries -1 -container_retry_interval 30000 > $R/victim-am.log 2>&1 < /dev/null &
  VSUB=$!
  VAPP=""; for i in $(seq 120); do VAPP=$(grep -o 'application_[0-9]*_[0-9]*' $R/victim-am.log | head -1); [ -n "$VAPP" ] && break; sleep 1; done
  for i in $(seq 120); do [ -s $R/victim-launches.log ] && break; sleep 1; done
  log "victim AM app=$VAPP state=$(app_state $VAPP) first launch: $(head -1 $R/victim-launches.log)"
  bash $HN/victim-monitor.sh $R/victim-launches.log 30 > $R/probe-victim.log 2>&1 &
  VPROBE=$!
}
b13_victim_stop() {
  kill ${VPROBE:-} 2>/dev/null
  [ -n "${VAPP:-}" ] && yarn application -kill $VAPP > /dev/null 2>&1
  kill ${VSUB:-} 2>/dev/null
  log "victim AM $VAPP killed; launches=$(wc -l < $R/victim-launches.log)"
}
# The attacker: one NEVER_RETRY distributed-shell container (user mallory) making N files in its log dir, exit 1.
# b13_attack_submit <N> [name lengths, e.g. 40,100,160,255: cycled per file; default all 255 (the case)]
b13_attack_submit() {
  local N=$1 LENS=${2:-} DSJ=$HD/$DSJ_REL
  log "submit H-B13 attacker (mallory): k=1 NEVER_RETRY N=$N lens=${LENS:-255}"
  HADOOP_USER_NAME=mallory setsid yarn jar $DSJ org.apache.hadoop.yarn.applications.distributedshell.Client -jar $DSJ \
    -shell_command "bash $HN/b13-container.sh $N 0 fail $LENS" -num_containers 1 -timeout 14400000 > $R/submit-b13.log 2>&1 < /dev/null &
  B13SUB=$!
  B13APP=""; for i in $(seq 120); do B13APP=$(grep -o 'application_[0-9]*_[0-9]*' $R/submit-b13.log | head -1); [ -n "$B13APP" ] && break; sleep 1; done
  log "H-B13 attacker app=$B13APP"
}
# Waits until the attacker container's failure is handled (or the NM exits / OOMs), at most $1 s.
b13_wait_handled() {
  local MAX=$1 L=$R/logs/nm.log t0; t0=$(now)
  while [ $(( ($(now) - t0) / 1000 )) -lt $MAX ]; do
    alive || { log "NM not alive"; return; }
    grep -q 'OutOfMemoryError' $L $R/nm.out 2>/dev/null && { log "OOM seen"; return; }
    if grep -E 'transitioned from RUNNING to EXITED_WITH_FAILURE' $L 2>/dev/null | grep -q "${B13APP#application_}_01_000002"; then
      log "H-B13 attacker container failure handled; made: $(cat $R/nm-logs/$B13APP/container_*/stdout 2>/dev/null | grep -h '^B13 MADE' | tr '\n' ' ')"
      return
    fi
    sleep 1
  done
  log "H-B13 wait: not handled within $MAX s"
}

# H-C1 component (AMENDMENT-A1): c stalled IPC connections against the NM's own IPC server (default the localizer
# port 8040, auth NONE in this non-secure setup), each sending the connection header and a declared frame length of
# LEN bytes, then stalling (c1-stall.py = the H-C1 case's stall.py, copied unchanged). Held for HOLD s or until the NM exits.
c1_attack_start() { # $1 connections, $2 frame bytes, $3 hold s
  log "H-C1 attacker: c=$1 frame=$2 port=${C1PORT:-8040} gap=${C1GAP:-0.25} hold=$3"
  python3 -I $HN/c1-stall.py --host $H --port ${C1PORT:-8040} --n $1 --len $2 --gap ${C1GAP:-0.25} --hold $3 \
    --pid $PID --log $R/c1-attacker.log > $R/c1-attacker.out 2>&1 &
  C1PID=$!
}
c1_attack_wait_sent() { # wait until all connections are sent (or the attacker ended), max $1 s
  local t0=$(now)
  while [ $(( ($(now) - t0) / 1000 )) -lt $1 ]; do
    grep -q '"ev": "sent_done"' $R/c1-attacker.log 2>/dev/null && break
    kill -0 $C1PID 2>/dev/null || break; sleep 1
  done
  log "H-C1 sent: $(grep -c '"ev": "sent"' $R/c1-attacker.log 2>/dev/null) connections; server closes: $(grep -c server_close $R/c1-attacker.log 2>/dev/null); jstat: $(tail -1 $R/jstat.log 2>/dev/null)"
}
c1_attack_stop() { [ -n "${C1PID:-}" ] && kill $C1PID 2>/dev/null; wait ${C1PID:-} 2>/dev/null; log "H-C1 attacker end: $(tail -1 $R/c1-attacker.out 2>/dev/null)"; }
