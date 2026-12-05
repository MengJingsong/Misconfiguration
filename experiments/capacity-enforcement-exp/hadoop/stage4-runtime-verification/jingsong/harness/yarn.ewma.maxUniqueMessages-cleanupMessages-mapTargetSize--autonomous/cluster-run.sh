#!/usr/bin/env bash
# Stage-4 cluster tier (B3 + A5-A8 of 2026-12-05) for order 59 on pc91: RM only, EWMA on the root logger,
# EWMA_MAX in {250, 5000, 1000000}; two floods of 100,000 kills of absent apps per arm. Logs to $R/logs/cluster/.
set -uo pipefail
R=/mydata/jingsong-s4/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize-run1
H=$R/harness
L=$R/logs/cluster
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
export HADOOP_HOME=$R/hadoop HADOOP_CONF_DIR=$R/conf
Y=$HADOOP_HOME/bin/yarn
mkdir -p "$L"
exec > >(tee -a "$L/cluster-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
PE='Log4jWarningErrorMetricsAppender.PurgeElement'
log "cluster-run start; host $(hostname); $(java -version 2>&1 | head -1)"

# --- setup (A5) ---
if [ ! -x "$Y" ]; then
  cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 "$R/hadoop" || exit 2
fi
if [ ! -d "$R/conf" ]; then
  cp -r "$R/hadoop/etc/hadoop" "$R/conf"
  cat > "$R/conf/core-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>fs.defaultFS</name><value>file:///</value></property>
  <property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
XML
  cat > "$R/conf/yarn-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>yarn.resourcemanager.hostname</name><value>localhost</value></property>
  <property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
  <property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
</configuration>
XML
  cat >> "$R/conf/hadoop-env.sh" <<ENV
# --- stage 4 order 59 (A5) ---
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_LOG_DIR=\${ARM_LOG_DIR:-$R/logs/daemon}
export HADOOP_PID_DIR=$R/pids
export HADOOP_DAEMON_ROOT_LOGGER=INFO,RFA,EWMA
export HADOOP_HEAPSIZE_MAX=1g
ENV
  cat >> "$R/conf/yarn-env.sh" <<'ENV'
# --- stage 4 order 59 (B3a + A5) ---
export YARN_RESOURCEMANAGER_OPTS="-Dyarn.ewma.maxUniqueMessages=${EWMA_MAX} -Drm.audit.logger=WARN,EWMA,RMAUDIT"
ENV
fi
mkdir -p "$R/tmp" "$R/pids" "$R/driver"
CP=$($Y classpath)
javac -cp "$CP" -d "$R/driver" "$H/KillAbsent.java" || { log "FAIL: driver compile"; exit 2; }
log "driver compiled"
if [ "${1:-}" = "--setup-only" ]; then log "setup only"; exit 0; fi

ports_busy() { ss -ltn | awk '{print $4}' | grep -E ':(8030|8031|8032|8033|8088|8090)$'; }
if ports_busy; then log "FAIL: RM ports busy"; exit 2; fi

histo() {  # histo <pid> <file> -> prints "pe total charB stringB tmeB hnB"
  jcmd "$1" GC.class_histogram > "$2" 2>&1
  awk -v pe="$PE" '
    $0 ~ pe {p=$2}
    $4=="[C" {c=$3} $4=="java.lang.String" {s=$3} $4=="java.util.TreeMap$Entry" {t=$3} $4=="java.util.HashMap$Node" {h=$3}
    /^Total/ {tot=$3}
    END {printf "%d %d %d %d %d %d\n", p, tot, c, s, t, h}' "$2"
}
sampler() {  # sampler <pid> <flagfile> <out>
  while [ -e "$2" ]; do
    c=$(jcmd "$1" GC.class_histogram 2>/dev/null | awk -v pe="$PE" '$0 ~ pe {print $2}')
    echo "$(date +%s),$(date -u +%T),${c:-0}" >> "$3"
    sleep 5
  done
}
flood() {  # flood <arm> <n> <from> <to> <pid>
  local A=$1 n=$2 from=$3 to=$4 pid=$5 F=$L/$1/sampler.flood$2.flag
  touch "$F"; sampler "$pid" "$F" "$L/$A/flood$n-samples.csv" & local sp=$!
  log "$A flood $n: KillAbsent $from $to"
  timeout 1200 java -cp "$CP:$R/driver" KillAbsent "$from" "$to" > "$L/$A/driver-flood$n.log" 2>&1
  log "$A flood $n driver rc=$?: $(grep KA-DONE "$L/$A/driver-flood$n.log")"
  rm -f "$F"; wait "$sp"
  log "$A flood $n samples: $(wc -l < "$L/$A/flood$n-samples.csv"), max PurgeElement $(awk -F, 'm<$3{m=$3} END{print m+0}' "$L/$A/flood$n-samples.csv")"
}

echo "arm,base_pe,base_total,s1_pe,s1_total,s2_pe,s2_total,ui_pe,ui_total,max_flood1,max_flood2,audit1,audit2,ui_warn_rows,ui_err_rows,s1_charB,s1_strB,s2_charB,s2_strB,base_charB,base_strB" > "$L/readings.csv"
for EWMA_MAX in 250 5000 1000000; do
  A=ewma$EWMA_MAX; mkdir -p "$L/$A"
  export EWMA_MAX ARM_LOG_DIR=$L/$A/daemon
  log "=== arm $A ==="
  $Y --daemon start resourcemanager
  ok=0; for i in $(seq 1 120); do if ss -ltn | awk '{print $4}' | grep -q ':8032$'; then ok=1; break; fi; sleep 1; done
  PID=$(cat "$R/pids/hadoop-$(id -un)-resourcemanager.pid" 2>/dev/null)
  log "$A RM pid $PID port8032 open=$ok after ${i}s"
  [ "$ok" = 1 ] || { log "FAIL (K0): port 8032 not open"; $Y --daemon stop resourcemanager; exit 3; }
  ps -o args= -p "$PID" | tr ' ' '\n' | grep -E 'root.logger|ewma|audit.logger|Xmx' | sed "s/^/  $A RM arg: /"
  jstat -gc "$PID" 5000 > "$L/$A/jstat-gc.txt" 2>&1 & JS=$!
  sleep 60
  histo "$PID" "$L/$A/base0.histo.txt" > /dev/null; sleep 10
  read b_pe b_tot b_c b_s b_t b_h < <(histo "$PID" "$L/$A/baseline.histo.txt")
  log "$A baseline: PurgeElement $b_pe Total $b_tot"
  flood "$A" 1 1 100000 "$PID"; t1=$(date +%s)
  sleep 10
  read s1_pe s1_tot s1_c s1_s s1_t s1_h < <(histo "$PID" "$L/$A/settled1.histo.txt")
  au1=$(grep -c 'Trying to kill an absent application' "$ARM_LOG_DIR/rm-audit.log")
  log "$A settled1: PurgeElement $s1_pe Total $s1_tot (D $((s1_tot-b_tot))); audit lines $au1"
  while [ $(( $(date +%s) - t1 )) -lt 310 ]; do sleep 5; done
  log "$A $(( $(date +%s) - t1 )) s after flood 1"
  flood "$A" 2 100001 200000 "$PID"
  sleep 10
  read s2_pe s2_tot s2_c s2_s s2_t s2_h < <(histo "$PID" "$L/$A/settled2.histo.txt")
  au2=$(grep -c 'Trying to kill an absent application' "$ARM_LOG_DIR/rm-audit.log")
  log "$A settled2: PurgeElement $s2_pe Total $s2_tot (D $((s2_tot-b_tot))); audit lines total $au2"
  curl -s "http://localhost:8088/cluster/errors-and-warnings?cutoff=86400" -o "$L/$A/errors-and-warnings.html"
  uw=$(grep -oE '<td>[[:space:]]*Warning[[:space:]]*(</td>)?' "$L/$A/errors-and-warnings.html" | wc -l)
  ue=$(grep -oE '<td>[[:space:]]*Error[[:space:]]*(</td>)?' "$L/$A/errors-and-warnings.html" | wc -l)
  log "$A UI page $(wc -c < "$L/$A/errors-and-warnings.html") B; Warning rows $uw, Error rows $ue"
  sleep 2
  read u_pe u_tot u_c u_s u_t u_h < <(histo "$PID" "$L/$A/after-ui.histo.txt")
  log "$A after-UI: PurgeElement $u_pe Total $u_tot"
  m1=$(awk -F, 'm<$3{m=$3} END{print m+0}' "$L/$A/flood1-samples.csv"); m2=$(awk -F, 'm<$3{m=$3} END{print m+0}' "$L/$A/flood2-samples.csv")
  echo "$A,$b_pe,$b_tot,$s1_pe,$s1_tot,$s2_pe,$s2_tot,$u_pe,$u_tot,$m1,$m2,$au1,$((au2-au1)),$uw,$ue,$s1_c,$s1_s,$s2_c,$s2_s,$b_c,$b_s" >> "$L/readings.csv"
  grep -h 'WARN\|ERROR' "$ARM_LOG_DIR"/hadoop-*-resourcemanager-*.log | grep -v RMAuditLogger | cut -c1-200 | sort | uniq -c | sort -rn | head -30 > "$L/$A/rm-warn-error-summary.txt"
  $Y --daemon stop resourcemanager
  for i in $(seq 1 30); do kill -0 "$PID" 2>/dev/null || break; sleep 1; done
  kill "$JS" 2>/dev/null; wait "$JS" 2>/dev/null
  left=$(ps -eo pid,args | grep '[R]esourceManager' | grep -c maxUniqueMessages)
  log "$A RM stopped; RM processes left: $left"
  [ "$left" = 0 ] || { log "FAIL: RM left"; exit 4; }
done
cat "$L/readings.csv"
log "cluster-run end"
