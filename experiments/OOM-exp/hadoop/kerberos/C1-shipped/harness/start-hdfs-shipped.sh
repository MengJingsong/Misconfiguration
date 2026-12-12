#!/usr/bin/env bash
# Shipped-heap copy of the Kerberos kit's start-hdfs.sh (../../start-hdfs.sh), 2026-12-12, for the C1-shipped / B32-shipped
# arms. The kit itself is NOT modified. Only change: NN_HEAP / DN_HEAP = "def" starts that daemon with NO
# HADOOP_HEAPSIZE_MAX in its environment (so no -Xmx: the JVM default heap, 1/4 of RAM, as shipped); any other value is
# passed exactly as the kit does. The kit's kit-env.sh, make-conf.sh and kinit-as.sh are used unchanged (KIT = kit folder).
# Start the secure single-node HDFS of the kit: rewrite conf, format if needed (FRESH=1 wipes name/data first),
# start NameNode then DataNode one by one with `hdfs --daemon`, wait for the DN to register and safe mode to end,
# create /tmp (1777) and /user/{victim,alice}. Heaps: NN_HEAP, DN_HEAP (default 2g). Idempotent.
set -euo pipefail
KITDIR=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/kerberos
. "$KITDIR/kit-env.sh"
alive "$KDC_PID" || { echo "KDC not running: run start-kdc.sh first" >&2; exit 1; }
if alive "$NN_PID" && alive "$DN_PID"; then
  echo "$(ts) HDFS already running: NN pid $(cat "$NN_PID"), DN pid $(cat "$DN_PID")"; exit 0
fi
if ! alive "$NN_PID" && ! alive "$DN_PID"; then
  "$KIT/make-conf.sh"
  if [ "${FRESH:-0}" = 1 ]; then   # wipe HDFS state; keep old daemon logs under logs/old-<time>/
    rm -rf "$RD/name" "$RD/data" "$RD/tmp"; mkdir -p "$RD"/{name,data,tmp}
    O=$RD/logs/old-$(date +%Y%m%d-%H%M%S); mkdir -p "$O"
    mv "$RD"/logs/hadoop-* "$RD"/logs/SecurityAuth-* "$RD"/logs/format.log "$O"/ 2>/dev/null || true
  fi
fi
if [ ! -f "$RD/name/current/VERSION" ]; then
  hdfs namenode -format -nonInteractive > "$RD/logs/format.log" 2>&1 || { tail -20 "$RD/logs/format.log" >&2; exit 1; }
  echo "$(ts) formatted $RD/name"
fi
ENVV=(JAVA_HOME="$JAVA_HOME" HADOOP_CONF_DIR="$HADOOP_CONF_DIR" HADOOP_LOG_DIR="$HADOOP_LOG_DIR"
      HADOOP_PID_DIR="$HADOOP_PID_DIR" HADOOP_OPTS="$HADOOP_OPTS" KRB5_CONFIG="$KRB5_CONFIG" PATH="$PATH"
      USER="$DUSER" HOME="$HOME")
heapenv() { [ "$1" = def ] && echo "HADOOP_HEAPSIZE_UNSET_BY_KIT_SHIPPED=1" || echo "HADOOP_HEAPSIZE_MAX=$1"; }
waitport() { for i in $(seq "$2"); do ss -ltn | grep -q ":$1 " && return 0; sleep 1; done; return 1; }
if ! alive "$NN_PID"; then
  # shellcheck disable=SC2086
  $DAEMON_WRAP /usr/bin/env "${ENVV[@]}" "$(heapenv "$NN_HEAP")" HDFS_NAMENODE_OPTS="$NN_OPTS" \
    bash -c "ulimit -n $NOFILE; exec $HD/bin/hdfs --daemon start namenode"
  waitport 8020 90 || { echo "NameNode RPC 8020 not listening" >&2; tail -30 "$RD"/logs/hadoop-*-namenode-*.log >&2; exit 1; }
  echo "$(ts) NameNode pid $(cat "$NN_PID") heap $NN_HEAP"
fi
if ! alive "$DN_PID"; then
  # shellcheck disable=SC2086
  $DAEMON_WRAP /usr/bin/env "${ENVV[@]}" "$(heapenv "$DN_HEAP")" HDFS_DATANODE_OPTS="$DN_OPTS" \
    bash -c "ulimit -n $NOFILE; exec $HD/bin/hdfs --daemon start datanode"
  waitport 9866 90 || { echo "DataNode 9866 not listening" >&2; tail -30 "$RD"/logs/hadoop-*-datanode-*.log >&2; exit 1; }
  echo "$(ts) DataNode pid $(cat "$DN_PID") heap $DN_HEAP"
fi
"$KIT/kinit-as.sh" nn > /dev/null
export KRB5CCNAME=$(cc nn)
for i in $(seq 120); do
  curl -sk -m 2 "$NNJMX?qry=Hadoop:service=NameNode,name=FSNamesystemState" | grep -q '"NumLiveDataNodes" : 1' && break; sleep 1
done
curl -sk -m 2 "$NNJMX?qry=Hadoop:service=NameNode,name=FSNamesystemState" | grep -q '"NumLiveDataNodes" : 1' \
  || { echo "DataNode did not register" >&2; exit 1; }
timeout 180 hdfs dfsadmin -safemode wait
hdfs dfs -mkdir -p /tmp /user/victim /user/alice
hdfs dfs -chmod 1777 /tmp
hdfs dfs -chown victim /user/victim
hdfs dfs -chown alice /user/alice
echo "$(ts) HDFS up: hdfs://$FQDN:8020, 1 live DataNode, out of safe mode; superuser = $DUSER (principal nn/$FQDN)"
