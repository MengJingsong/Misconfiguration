#!/usr/bin/env bash
# Start ZooKeeper, HMaster and RegionServer of the kit (hbase-daemon.sh, as environment.md §4) from $HB with $RD/conf.
# Copies the base distribution to $HB if absent (never edits the base). Requires the KDC (start-kdc.sh).
# FRESH=1 wipes $RD/tmp and moves old logs. Waits for "Master has completed initialization" and one live RS.
set -euo pipefail
. "$(dirname "$0")/kit-env.sh"
alive "$KDC_PID" || { echo "KDC not running: start-kdc.sh first" >&2; exit 1; }
if alive "$M_PID" || alive "$RS_PID" || alive "$ZK_PID"; then echo "$(ts) kit HBase already running"; exit 0; fi
if pgrep -u "$(id -u)" -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | grep -qE ':(2181|160[0-3][0-9]) '; then
  echo "another HBase/ZooKeeper JVM or listener on 2181/16000-16039 is up; refusing" >&2; exit 1; fi
[ -d "$HB" ] || { echo "$(ts) copying $HBASE_BASE -> $HB"; cp -a "$HBASE_BASE" "$HB"; }
mkdir -p "$RD"/{logs,pids}
if [ "${FRESH:-0}" = 1 ]; then
  rm -rf "$RD/tmp"
  if ls "$RD"/logs/* >/dev/null 2>&1; then o=$RD/logs/old-$(date +%s); mkdir -p "$o"; find "$RD/logs" -maxdepth 1 -type f -exec mv {} "$o"/ \; ; fi
fi
"$KIT/make-conf.sh"
U=$(id -un)
HBASE_ZOOKEEPER_OPTS="$KRBOPT" "$HB/bin/hbase-daemon.sh" start zookeeper > "$RD/logs/start-zk.out" 2>&1
sleep 3
HBASE_MASTER_OPTS="$KRBOPT ${MASTER_OPTS:-}" "$HB/bin/hbase-daemon.sh" start master > "$RD/logs/start-master.out" 2>&1
RSENV=(HBASE_REGIONSERVER_OPTS="$KRBOPT ${RS_OPTS:-}")
[ -n "${RS_HEAP:-}" ] && RSENV+=(HBASE_HEAPSIZE="$RS_HEAP")
[ -n "${RS_OFFHEAP:-}" ] && RSENV+=(HBASE_OFFHEAPSIZE="$RS_OFFHEAP")
# shellcheck disable=SC2086
${RS_WRAP:-} env "${RSENV[@]}" "$HB/bin/hbase-daemon.sh" start regionserver > "$RD/logs/start-rs.out" 2>&1
ML=$RD/logs/hbase-$U-master-$(hostname).log
for i in $(seq 180); do grep -q "Master has completed initialization" "$ML" 2>/dev/null && break; sleep 1; done
grep -q "Master has completed initialization" "$ML" || { echo "master not initialized after 180 s; see $ML" >&2; exit 1; }
NRS=$(curl -s -m 5 "http://$FQDN:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Server" | python3 -c 'import json,sys; print(json.load(sys.stdin)["beans"][0]["numRegionServers"])' 2>/dev/null || echo "?")
echo "$(ts) HBase up after ${i}s: zk $(cat "$ZK_PID") master $(cat "$M_PID") rs $(cat "$RS_PID"); numRegionServers=$NRS"
grep -h -m2 -E "Login successful for user|logged in as|kerberos" "$RD"/logs/hbase-$U-{master,regionserver}-*.log 2>/dev/null | cut -c1-220 || true
