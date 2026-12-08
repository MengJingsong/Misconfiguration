#!/bin/bash
# U34 stage-2 common functions (design §2.3, §2.6). Sourced by golden.sh and run.sh on pc85.
# NameNode: foreground `hdfs namenode` in a transient scope, nofile set with prlimit INSIDE the scope (U31 A2),
# /proc/<pid>/limits recorded per start; exit status + epoch ms written to <start dir>/exit.
BASE=/mydata/jingsong-oom/U34; HN=$BASE/harness; G=$BASE/golden
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f); U="http://$H:9870"
NOFILE=65536

log() { echo "$(date +%s%3N) $(date +%T) $*" | tee -a $LOGF; }

setup_env() { # $1 run dir R, $2 dist (base|i1|i2); name/data dirs are R/name, R/data
  R=$1; HD=$BASE/dist-$2
  mkdir -p $R/conf $R/pids $R/tmp $R/dnlogs $R/cli
  cp -r $HD/etc/hadoop/. $R/conf/
  bash $HN/mkconf.sh $R/conf $H $R/name $R/data $R/tmp
  export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/cli HADOOP_PID_DIR=$R/pids
  export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
  unset HADOOP_HEAPSIZE_MAX HADOOP_HEAPSIZE HADOOP_OPTS HDFS_NAMENODE_OPTS HDFS_DATANODE_OPTS HADOOP_CLIENT_OPTS
  diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
}

SCOPE() { echo sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env \
  JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME; }

nn_start() { # $1 start dir S, $2 heap (2g|4g|8g|def). Background; the start's outcome is S/exit or readiness.
  local S=$1 heap=$2 HEAPENV=""; mkdir -p $S
  [ "$heap" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$heap"
  local INSTR="-XX:+PrintCommandLineFlags -Xloggc:$S/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$S/"
  date +%s%3N > $S/start
  ( $(SCOPE) HADOOP_LOG_DIR=$S $HEAPENV HDFS_NAMENODE_OPTS="$INSTR" /usr/bin/prlimit --nofile=$NOFILE:$NOFILE \
      /bin/sh -c 'echo $$ > "$0"/pid; cat /proc/$$/limits > "$0"/limits.txt; exec "$@"' "$S" $HD/bin/hdfs namenode > $S/nn.out 2>&1
    echo "exit=$? $(date +%s%3N)" > $S/exit ) &
}

nn_wait() { # $1 S, $2 deadline s. Sets OUT = exit | ready | timeout. Ready = JMX State active and `hdfs dfs -ls /` exits 0.
  local S=$1 dl=$2 t0=$(date +%s)
  while :; do
    [ -e $S/exit ] && { OUT=exit; return; }
    if [ -e $S/pid ] && curl -s -m 2 "$U/jmx?qry=Hadoop:service=NameNode,name=NameNodeStatus" | grep -q '"State" : "active"'; then
      if timeout 60 hdfs dfs -ls / > $S/ls-root.txt 2>&1; then echo "ready $(date +%s%3N)" > $S/ready; OUT=ready; return; fi
    fi
    [ -e $S/exit ] && { OUT=exit; return; }
    [ $(( $(date +%s) - t0 )) -ge $dl ] && { OUT=timeout; return; }
    sleep 1
  done
}

nn_stop() { # $1 S: SIGTERM to the JVM (what `hdfs --daemon stop` sends), wait <= 60 s for S/exit
  local S=$1 p; p=$(cat $S/pid 2>/dev/null) || return
  [ -e $S/exit ] && return
  echo "stop-sent $(date +%s%3N)" > $S/stop
  kill -TERM $p 2>/dev/null
  for i in $(seq 120); do [ -e $S/exit ] && return; sleep 0.5; done
  echo "SIGKILL $(date +%s%3N)" >> $S/stop; kill -KILL $p 2>/dev/null; sleep 2
}

dn_start() { # bystander DataNode, 1 GiB, same scope + prlimit method; limits recorded
  $(SCOPE) HADOOP_LOG_DIR=$R/dnlogs HADOOP_HEAPSIZE_MAX=1g /usr/bin/prlimit --nofile=$NOFILE:$NOFILE $HD/bin/hdfs --daemon start datanode
  sleep 2; local p; p=$(cat $R/pids/hadoop-*-datanode.pid 2>/dev/null); [ -n "$p" ] && cat /proc/$p/limits > $R/dn-limits.txt 2>/dev/null
}
dn_stop() { HADOOP_LOG_DIR=$R/dnlogs hdfs --daemon stop datanode > /dev/null 2>&1; }

live_dn() { curl -s -m 3 "$U/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState" | grep -o '"NumLiveDataNodes" : [0-9]*' | awk '{print $3}'; }
wait_live_dn() { for i in $(seq 120); do [ "$(live_dn)" = 1 ] && return 0; sleep 1; done; return 1; }

catsha() { HADOOP_USER_NAME=victim timeout 30 hdfs dfs -D ipc.client.connect.max.retries=1 -D ipc.client.connect.max.retries.on.timeouts=1 \
  -cat /user/victim/keep.bin 2>/dev/null | sha256sum | cut -c1-64; }

probe_start() { # victim probe every 10 s: epoch_ms OK|FAIL latency_ms sha-prefix
  rm -f $R/probe.stop
  ( while [ ! -e $R/probe.stop ]; do
      t0=$(date +%s%3N); s=$(catsha); t1=$(date +%s%3N)
      [ "$s" = "$KEEPSHA" ] && r=OK || r=FAIL
      echo "$t0 $r $((t1 - t0)) ${s:0:12}"
      w=$(( 10000 - (t1 - t0) )); [ $w -gt 0 ] && sleep $((w / 1000)).$(printf %03d $((w % 1000)))
    done ) >> $R/probe.log 2>&1 &
  echo $! > $R/probe.pid
}
probe_stop() { touch $R/probe.stop; local p; p=$(cat $R/probe.pid 2>/dev/null) || return
  for i in $(seq 80); do kill -0 $p 2>/dev/null || return; sleep 0.5; done; kill $p 2>/dev/null; }
probe_stats() { awk -v a=$1 -v b=$2 '$1>=a && $1<b {n++; if ($2=="OK") ok++} END {printf "%d/%d OK", ok, n}' $R/probe.log; }

listing() { # $1 out: every file of the name dir (name size sha256; in_use.lock and edits_inprogress_* by name only), seen_txid
  ( cd $R/name && find . -type f | sort | while read f; do b=$(basename $f)
      case $b in in_use.lock|edits_inprogress_*) echo "$f - -";; *) echo "$f $(stat -c %s $f) $(sha256sum $f | cut -c1-64)";; esac
    done; echo "seen_txid=$(cat current/seen_txid 2>/dev/null)" ) > $1
}

dumps() { # $1 S, $2 analyse(1|0): analyse the OOM dump (thrower thread, live bytes, largest arrays), then delete it
  local S=$1 f
  for f in $S/*.hprof; do [ -e "$f" ] || continue
    if [ "$2" = 1 ]; then
      python3 -I $HN/hprof-oome.py $f > $S/hprof-oome.txt 2>&1
      python3 -I $HN/hprof-arrays.py $f > $S/hprof-arrays.txt 2>&1
    fi
    echo "$S $(basename $f) size $(stat -c %s $f) sha256 $(sha256sum $f | cut -c1-16) deleted $(date '+%F %T')" | tee -a $BASE/deleted-dumps.txt > $S/dump-deleted.txt
    rm -f $f
  done
}

no_hadoop_left() { pgrep -af 'proc_(namenode|datanode)' | grep -v pgrep; }
