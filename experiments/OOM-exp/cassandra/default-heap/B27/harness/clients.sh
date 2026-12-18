#!/usr/bin/env bash
# A11 B27 at the shipped default (2026-12-17): start this host's share of the client load, stage 2's client JVM command
# unchanged (b27-run.py flood(): <= PERJVM connections per JVM, -Xmx1g -XX:MaxDirectMemorySize=2g -Xss512k
# -Dio.netty.eventLoopThreads=1, jvm11-clients.options, ulimit -n 100000, NativeFlood --window W --value-bytes 125000
# --throw false --retry-ms 100 --connect-threads 64), all JVMs started together; then a 5-s host sampler until they end.
# usage: clients.sh RUN N W SECONDS PERJVM HOST CONNECT_THREADS
set -u
BASE=/mydata/jingsong-oom/a11-B27; C=$BASE/cassandra
RUN=$1; N=$2; W=$3; S=$4; P=$5; HOST=$6; CT=$7
H=$(hostname -s); [ -e /mydata/s4/NODE-LOCK/owner ] && grep -q '^jingsong-a11 B27' /mydata/s4/NODE-LOCK/owner || { echo "lock line does not name B27"; exit 9; }
L=$BASE/logs/$RUN/clients-$H; rm -rf "$L"; mkdir -p "$L"; cd "$C"   # fresh folder (IC-1 lesson: a stale start line)
OPTS=$(grep '^-' "$C/conf/jvm11-clients.options" | tr '\n' ' ')
CP="$BASE/classes:$C/build/classes/main:$C/build/lib/jars/*"
: > "$L/clients.pids"
echo "launch $(date +%s%3N) N=$N W=$W S=$S P=$P HOST=$HOST CT=$CT host=$H range=$(cat /proc/sys/net/ipv4/ip_local_port_range | tr '\t' ' ')" >> "$L/clients.log"
j=0; left=$N
while [ "$left" -gt 0 ]; do
  k=$(( left < P ? left : P ))
  setsid bash -c "ulimit -n 100000 && exec java -Xmx1g -XX:MaxDirectMemorySize=2g -Xss512k -Dio.netty.eventLoopThreads=1 $OPTS -Dlogback.configurationFile=$BASE/harness/flood-logback.xml -cp '$CP' org.apache.cassandra.transport.NativeFlood --host $HOST --port 9042 --connections $k --window $W --value-bytes 125000 --seconds $S --throw false --retry-ms 100 --connect-threads $CT" > "$L/flood-$j.out" 2>&1 < /dev/null &
  echo $! >> "$L/clients.pids"
  left=$(( left - k )); j=$(( j + 1 ))
done
echo "started $j JVMs $(date +%s%3N)" >> "$L/clients.log"
echo "ms,alive,rss_anon_kb_sum,threads_sum,mem_available_kb,established_9042,time_wait,load1" > "$L/client-node.csv"
(
  while :; do
    alive=0; rss=0; thr=0
    for p in $(cat "$L/clients.pids"); do
      if [ -r /proc/$p/status ]; then
        alive=$((alive + 1))
        r=$(awk '/^RssAnon/{print $2}' /proc/$p/status 2>/dev/null); t=$(awk '/^Threads/{print $2}' /proc/$p/status 2>/dev/null)
        rss=$((rss + ${r:-0})); thr=$((thr + ${t:-0}))
      fi
    done
    echo "$(date +%s%3N),$alive,$rss,$thr,$(awk '/MemAvailable/{print $2}' /proc/meminfo),$(ss -Htn state established "( dport = :9042 )" | wc -l),$(ss -Htan state time-wait | wc -l),$(cut -d' ' -f1 /proc/loadavg)" >> "$L/client-node.csv"
    [ "$alive" -eq 0 ] && break
    sleep 5
  done
) &
SAMP=$!
wait
echo "clients done $(date +%s%3N)" >> "$L/clients.log"
