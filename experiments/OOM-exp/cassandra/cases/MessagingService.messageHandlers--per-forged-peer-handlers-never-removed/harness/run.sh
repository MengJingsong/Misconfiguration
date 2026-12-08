#!/usr/bin/env bash
# U20 stage-2 run driver (2026-12-08; design §2.5 G, R0 = §2.5 H). One run, from a clean start. U18's run.sh with the
# design's changes: multi-handshake flood (u20flood.py) instead of one payload, MBEANCOUNT poll, sampler, iptables/sysctl
# records, death watch from t_flood, survivors' readings, R0 step mode.
# Usage: run.sh <run-id> <base|iv|ivp0> <heap MiB> <mode mixed|fixed> <count> <hold-s> <cap-s> [r0]
#   base = stock $W/cassandra; iv = patched $W/cassandra-iv with -Dcassandra.u20.release_unknown_peer=true;
#   ivp0 = patched build without the property. Heap > 2048: -XX:-HeapDumpOnOutOfMemoryError.
#   Env FLOOD_HOST_REMOTE=1: the flood is not started here (X-LAN): writes $R/READY, waits for $R/flood.done.
set -u
W=/mydata/s4/u20; H=$W/harness
RID=$1; BUILD=$2; HMIB=$3; FMODE=$4; COUNT=$5; HOLD=$6; CAP=$7; MODE=${8:-}
T=$W/cassandra; EXTRA=""
case $BUILD in iv) T=$W/cassandra-iv; EXTRA="-Dcassandra.u20.release_unknown_peer=true";; ivp0) T=$W/cassandra-iv;; esac
{ [ "$HMIB" -gt 2048 ] || [ "$BUILD" = ivp0 ]; } && EXTRA="$EXTRA -XX:-HeapDumpOnOutOfMemoryError"   # design §2.5 I: dumps only in the 2,048 V arms
R=$W/runs/$RID; mkdir -p $R; exec >> $R/driver.txt 2>&1
log(){ echo "$(date +%s%3N) $(TZ=America/New_York date +%T) $*"; }
res(){ echo "$*" >> $R/result.txt; }
log "run $RID build=$BUILD heap=${HMIB}M fmode=$FMODE count=$COUNT hold=$HOLD cap=$CAP mode=$MODE extra='$EXTRA'"
res "run=$RID build=$BUILD heap=$HMIB fmode=$FMODE count=$COUNT hold=$HOLD cap=$CAP mode=$MODE"
DPAT='^[^ ]*java .*org[.]apache[.]cassandra[.]service[.]CassandraDaemon'
IPT(){ sudo -n iptables -L OUTPUT -v -x -n | awk '/u20-testnet/{print "testnet", $9, "pkts=" $1, "bytes=" $2} /u20-dns/{print "dns", $3, "pkts=" $1, "bytes=" $2}'; }
SYS(){ echo "tw_reuse=$(sysctl -n net.ipv4.tcp_tw_reuse) port_range=$(sysctl -n net.ipv4.ip_local_port_range | tr '\t' ' ')"; }
# ---- preflight
if pgrep -f "$DPAT" >/dev/null; then log "INVALID: a CassandraDaemon runs"; res "class=invalid reason=daemon-running"; exit 1; fi
pgrep -f u20flood.py >/dev/null && { log "INVALID: u20flood.py running"; res "class=invalid reason=flood-running"; exit 1; }
for p in 7000 7199 9042; do ss -ltn | grep -q ":$p " && { log "INVALID: port $p busy"; res "class=invalid reason=port$p"; exit 1; }; done
[ -d /mydata/s4/NODE-LOCK ] || { log "ABORT: no lock"; res "class=invalid reason=lock"; exit 1; }
NR=$(sudo -n iptables -S OUTPUT | grep -c u20); [ "$NR" = 5 ] || { log "ABORT: iptables rules $NR != 5"; res "class=invalid reason=iptables"; exit 1; }
[ "$(sysctl -n net.ipv4.tcp_tw_reuse)" = 1 ] || { log "ABORT: tw_reuse"; res "class=invalid reason=sysctl"; exit 1; }
free=$(df -BG --output=avail /mydata | tail -1 | tr -dc 0-9); mav=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
log "preflight /mydata free ${free}G MemAvailable ${mav}G $(SYS)"
[ "$free" -ge 60 ] || { log "ABORT: /mydata free < 60G"; res "class=invalid reason=disk"; exit 1; }
[ "$mav" -ge 40 ] || { log "ABORT: MemAvailable < 40G"; res "class=invalid reason=mem"; exit 1; }
{ uname -a; java -version 2>&1; free -m; nproc; swapon --show; ls -la /mydata/s4/; } > $R/env.txt 2>&1
md5sum $T/conf/cassandra.yaml $T/conf/jvm11-server.options $T/conf/cassandra-env.sh $T/conf/jvm-server.options $T/conf/logback.xml $T/build/apache-cassandra-5.0.9-SNAPSHOT.jar > $R/conf-md5.txt
IPT > $R/ipt-pre.txt; SYS > $R/sysctl-pre.txt
rm -rf $T/data $T/logs
# ---- start
( ulimit -n 100000; cd $T; exec env MAX_HEAP_SIZE=${HMIB}M CASSANDRA_LOG_DIR=$R/logs CASSANDRA_HEAPDUMP_DIR=$R JVM_EXTRA_OPTS="$EXTRA" \
    setsid nohup systemd-run --user --scope -p MemorySwapMax=0 --unit=u20-$RID-$$ -- \
    bash -c "bin/cassandra -f > $R/stdout.log 2>&1; echo \"exit=\$? \$(date +%s%3N)\" > $R/exit.txt" < /dev/null > $R/scope.log 2>&1 ) &
PID=; t0=$(date +%s); SLIM=300; [ "$HMIB" -gt 8192 ] && SLIM=600
while [ $(( $(date +%s) - t0 )) -lt $SLIM ]; do
  sleep 1
  [ -z "$PID" ] && PID=$(pgrep -f "$DPAT" | head -1)
  grep -q "Starting listening for CQL clients" $R/stdout.log 2>/dev/null && break
  [ -s $R/exit.txt ] && break
done
if ! grep -q "Starting listening for CQL clients" $R/stdout.log 2>/dev/null; then
  log "INVALID: no CQL in $SLIM s"; res "class=invalid reason=start"; [ -n "$PID" ] && kill -9 $PID; exit 1; fi
log "daemon pid $PID up after $(( $(date +%s) - t0 )) s (cwd $(readlink /proc/$PID/cwd))"
echo $PID > $R/pid
jcmd $PID VM.flags > $R/vm-flags.txt 2>&1; jcmd $PID VM.command_line > $R/vm-cmdline.txt 2>&1
grep -o -E "MaxHeapSize=[0-9]+|MaxDirectMemorySize=[0-9]+|G1HeapRegionSize=[0-9]+|ParallelGCThreads=[0-9]+|ConcGCThreads=[0-9]+|HeapDumpOnOutOfMemoryError|OnOutOfMemoryError=[^ ]*|AlwaysPreTouch|release_unknown_peer=true|UseCompressedOops" $R/vm-flags.txt $R/vm-cmdline.txt | sort -u > $R/resolved.txt
# ---- probe, JMX poll, sampler
STOPP=$R/probe.stop; rm -f $STOPP $R/jmx.stop $R/sampler.stop
setsid nohup python3 -I $H/u18probe.py --stop-file $STOPP > $R/probe.csv 2> $R/probe.err < /dev/null &
PPID_=$!
OLD="java.lang:type=GarbageCollector,name=G1 Old Generation"; YNG="java.lang:type=GarbageCollector,name=G1 Young Generation"
setsid nohup java -cp $H Jmx 7199 poll 2000 1000000 $R/jmx.stop MBEANCOUNT x java.lang:type=Memory HeapMemoryUsage \
   "$OLD" CollectionCount "$OLD" CollectionTime "$YNG" CollectionTime > $R/jmx-poll.csv 2> $R/jmx-poll.err < /dev/null &
JPID=$!
sampler(){
  echo "epoch_ms,d_rss_kb,d_stat,d_cpu,att_n,att_cpu,att_rss_kb,tcp_estab,tcp_timewait,synsent_testnet,estab_7000"
  while [ ! -e $R/sampler.stop ]; do
    d=$(ps -o rss=,stat=,%cpu= -p $PID 2>/dev/null | awk '{print $1","$2","$3}'); [ -z "$d" ] && d=",,"
    a=$(ps -C python3 -o pid=,%cpu=,rss=,args= 2>/dev/null | awk '/u20flood.py/{n++; c+=$2; r+=$3} END{printf "%d,%.1f,%d", n, c, r}')
    s=$(ss -s | awk '/^TCP:/{gsub(/[,()]/," "); for(i=1;i<=NF;i++){if($i=="estab")e=$(i+1); if($i=="timewait")t=$(i+1)}} END{print e","t}')
    sy=$(ss -tanH state syn-sent 2>/dev/null | grep -c -E ' (192\.0\.2|198\.51\.100|203\.0\.113)\.')
    es=$(ss -tnH state established '( sport = :7000 )' 2>/dev/null | wc -l)
    echo "$(date +%s%3N),$d,$a,$s,$sy,$es"; sleep 5
  done; }
sampler > $R/sampler.csv 2>&1 &
SPID=$!
setsid nohup python3 -I $H/threadcpu.py $PID $R/sampler.stop 5 > $R/threadcpu.csv 2>&1 < /dev/null &
sleep 20
# ---- sentinel, S1/S2
GO=$R/go; rm -f $GO
setsid nohup python3 -I $H/u18peer.py --host 10.10.1.3 --port 7000 --from 192.0.2.20:7000 --pre-w 3 --kind W \
   --post-w 0 --hold-s 7200 --go-file $GO --go-timeout-s 7200 > $R/sentinel.log 2>&1 < /dev/null &
CPID=$!
for i in $(seq 1 300); do grep -q PRE_W_DONE $R/sentinel.log && break; grep -q FINAL $R/sentinel.log && break; sleep 0.1; done
sleep 1.5
SC="org.apache.cassandra.metrics:type=InboundConnection,scope=192.0.2.20_7000"
jmx(){ java -cp $H Jmx 7199 get $SC,name=ReceivedCount Value $SC,name=ProcessedCount Value $SC,name=ErrorCount Value \
        $SC,name=CorruptFramesRecovered Value $SC,name=CorruptFramesUnrecovered Value MBEANCOUNT x java.lang:type=Memory HeapMemoryUsage 2>&1; }
conn(){ java -cp $H Jmx 7199 query "org.apache.cassandra.metrics:type=Connection,*" Value 2>&1 | tail -1; }
v(){ grep "name=$2|" $1 | cut -d'|' -f3 | tr -dc 0-9; }
mb(){ java -cp $H Jmx 7199 get MBEANCOUNT x 2>/dev/null | cut -d'|' -f3; }
jmx > $R/jmx-pre.txt; conn > $R/conn-pre.txt
S1a=$(grep -c "HANDSHAKE_OK conn=0 use=12" $R/sentinel.log)
S1b=$(grep -c "192.0.2.20:7000.*messaging connection established, version = 12, framing = CRC" $R/logs/system.log)
S2p=$(v $R/jmx-pre.txt ProcessedCount); S2r=$(v $R/jmx-pre.txt ReceivedCount); S2e=$(v $R/jmx-pre.txt ErrorCount)
S2c=$(( $(v $R/jmx-pre.txt CorruptFramesRecovered) + $(v $R/jmx-pre.txt CorruptFramesUnrecovered) ))
M0=$(grep MBEANCOUNT $R/jmx-pre.txt | cut -d'|' -f3)
log "S1 sentinel=$S1a log=$S1b; S2 received=$S2r processed=$S2p errors=$S2e corrupt=$S2c; MBEANCOUNT=$M0; conn-beans: $(cat $R/conn-pre.txt)"
res "S1=$S1a/$S1b S2=recv$S2r,proc$S2p,err$S2e,corrupt$S2c M_pre=$M0 connbeans_pre=$(cat $R/conn-pre.txt)"
if [ "$S1a" -ge 1 ] && [ "$S1b" -ge 1 ] && [ "$S2p" = 3 ] && [ "$S2r" = 3 ] && [ "$S2e" = 0 ] && [ "$S2c" = 0 ]; then OK=1; else OK=0; fi
FLOOD(){ # $1 log, rest = u20flood args
  local L=$1; shift
  systemd-run --user --scope -p CPUQuota=400% -p MemoryMax=2G --unit=u20f-$RID-$RANDOM -- \
    taskset -c 28-31 python3 -I $H/u20flood.py --host 10.10.1.3 --port 7000 --workers 16 --close fin --log-every 250 \
    --stop-file $R/flood.stop "$@" > $L 2>&1 < /dev/null; }
step(){ # R0 step reading: $1 label
  local L=$1
  echo "$L t=$(date +%s%3N) MBEANCOUNT=$(mb)" >> $R/r0-steps.txt
  jcmd $PID GC.class_histogram > $R/r0-histo-$L.txt 2>&1; jcmd $PID GC.heap_info > $R/r0-heapinfo-$L.txt 2>&1
  echo "$L total=$(tail -1 $R/r0-histo-$L.txt) IMH=$(grep -E ' org\.apache\.cassandra\.net\.InboundMessageHandlers$' $R/r0-histo-$L.txt | awk '{print $2}') estab7000=$(ss -tnH state established '( sport = :7000 )' | wc -l) synsent=$(ss -tanH state syn-sent | grep -c -E ' (192\.0\.2|198\.51\.100|203\.0\.113)\.') connlines=$(grep -c 'messaging connection established' $R/logs/system.log)" >> $R/r0-steps.txt
  IPT | sed "s/^/$L ipt /" >> $R/r0-steps.txt
  log "R0 step $L: $(tail -6 $R/r0-steps.txt | head -2 | tr '\n' ' ')"; }
TFLOOD=; TDEATH=; TFIN=; FPID=
if [ $OK = 0 ]; then echo abort > $GO; log "INVALID: S1/S2 failed"
elif [ "$MODE" = r0 ]; then
  step 0
  FLOOD $R/flood-1.log --mode port --start 0 --count 1000 --rate 1000; sleep 15; step 1
  java -cp $H Jmx 7199 get "org.apache.cassandra.metrics:type=InboundConnection,scope=198.51.100.20_1024,name=ReceivedCount" Value > $R/r0-s3-bean.txt 2>&1
  java -cp $H Jmx 7199 query "org.apache.cassandra.metrics:type=InboundConnection,scope=198.51.100.20_1024,*" Value > $R/r0-s3-beans-1024.txt 2>&1
  FLOOD $R/flood-2.log --mode mixed --start 0 --count 4000 --rate 2000; sleep 15; step 2
  FLOOD $R/flood-3.log --mode mixed --start 4000 --count 15000 --rate 2000; sleep 15; step 3
  FLOOD $R/flood-4.log --mode fixed --start 0 --count 5000 --rate 2000; sleep 15; step 4
  sleep 60; step 5
  echo go > $GO; sleep 5; jmx > $R/jmx-post.txt; conn > $R/conn-post.txt
  res "post: proc$(v $R/jmx-post.txt ProcessedCount) err$(v $R/jmx-post.txt ErrorCount) M_post=$(grep MBEANCOUNT $R/jmx-post.txt | cut -d'|' -f3) connbeans_post=$(cat $R/conn-post.txt)"
  TFIN=$(date +%s%3N)
else
  rm -f $R/flood.stop
  if [ "${FLOOD_HOST_REMOTE:-0}" = 1 ]; then
    touch $R/READY; log "X-LAN: READY, waiting for flood.log START"
    while ! grep -q '^START' $R/flood.log 2>/dev/null; do sleep 0.05; done
  else
    FLOOD $R/flood.log --mode $FMODE --start 0 --count $COUNT --rate 2000 &
    FPID=$!; echo $FPID > /mydata/s4/DRIVER-u20-flood.pid
    for i in $(seq 1 600); do grep -q '^START' $R/flood.log 2>/dev/null && break; sleep 0.05; done
  fi
  TFLOOD=$(grep -m1 '^START' $R/flood.log | sed 's/.* t=//'); log "t_flood=$TFLOOD"
  [ -z "$TFLOOD" ] && { log "INVALID: flood never started"; OK=0; TFLOOD=$(date +%s%3N); touch $R/flood.stop; }
  TD=0
  while :; do
    nowms=$(date +%s%3N)
    if ! kill -0 $PID 2>/dev/null; then TDEATH=$nowms; break; fi
    if [ $TD = 0 ] && [ "$FMODE" = mixed ] && [ $(( nowms - TFLOOD )) -ge 45000 ]; then  # instrument added after Ch1 (2026-12-08 02:10 EST)
      TD=1; ( jcmd $PID Thread.print > $R/tdump-1.txt 2>&1; sleep 3; jcmd $PID Thread.print > $R/tdump-2.txt 2>&1 ) & fi
    if [ -z "$TFIN" ]; then
      if [ "${FLOOD_HOST_REMOTE:-0}" = 1 ]; then [ -e $R/flood.done ] && TFIN=$nowms
      else grep -q '^FINAL' $R/flood.log && TFIN=$(grep -m1 '^FINAL' $R/flood.log | sed 's/.* t=//'); fi
      [ -n "$TFIN" ] && log "flood FINAL at $TFIN"
    fi
    [ -n "$TFIN" ] && [ $(( nowms - TFIN )) -ge $(( HOLD * 1000 )) ] && break
    if [ $(( nowms - TFLOOD )) -ge $(( CAP * 1000 )) ]; then log "cap reached"; touch $R/flood.stop; res "cap_reached"; break; fi
    sleep 0.05
  done
  touch $R/flood.stop
  if [ -n "$TDEATH" ]; then
    log "DEATH t_death=$TDEATH (t_death - t_flood = $(( TDEATH - TFLOOD )) ms)"; res "t_flood=$TFLOOD t_death=$TDEATH dt_ms=$(( TDEATH - TFLOOD ))"
  else
    log "alive at end of hold/cap"; res "t_flood=$TFLOOD t_final=$TFIN alive"
    echo go > $GO; sleep 5
    jmx > $R/jmx-post.txt
    res "post: recv$(v $R/jmx-post.txt ReceivedCount) proc$(v $R/jmx-post.txt ProcessedCount) err$(v $R/jmx-post.txt ErrorCount) corrupt$(( $(v $R/jmx-post.txt CorruptFramesRecovered) + $(v $R/jmx-post.txt CorruptFramesUnrecovered) )) M_post=$(grep MBEANCOUNT $R/jmx-post.txt | cut -d'|' -f3) heapused=$(grep HeapMemoryUsage $R/jmx-post.txt | cut -d'|' -f3) "
    jcmd $PID GC.class_histogram > $R/histo-full.tmp 2>&1; jcmd $PID GC.heap_info > $R/heapinfo-end.txt 2>&1
    { head -84 $R/histo-full.tmp; grep -E ' org\.apache\.cassandra\.(net\.InboundMessageHandlers|metrics\.InternodeInboundMetrics)$' $R/histo-full.tmp; tail -1 $R/histo-full.tmp; } > $R/histo-end.txt; rm -f $R/histo-full.tmp
    conn > $R/conn-post.txt; res "connbeans_post=$(cat $R/conn-post.txt)"
    res "histo-end total=$(tail -1 $R/histo-end.txt) IMH=$(grep -E ' org\.apache\.cassandra\.net\.InboundMessageHandlers$' $R/histo-end.txt | awk '{print $2}')"
  fi
  [ -n "$FPID" ] && wait $FPID 2>/dev/null
fi
sleep 30
touch $STOPP $R/jmx.stop $R/sampler.stop; sleep 6; kill $PPID_ $JPID $SPID 2>/dev/null
echo abort > $GO 2>/dev/null; kill $CPID 2>/dev/null; wait $CPID 2>/dev/null
if kill -0 $PID 2>/dev/null; then
  kill -TERM $PID; for i in $(seq 1 30); do kill -0 $PID 2>/dev/null || break; sleep 1; done
  kill -0 $PID 2>/dev/null && { log "SIGKILL after 30 s"; kill -9 $PID; }
fi
for i in $(seq 1 30); do [ -s $R/exit.txt ] && break; sleep 1; done
log "exit: $(cat $R/exit.txt 2>/dev/null)"
IPT > $R/ipt-post.txt; SYS > $R/sysctl-post.txt
# ---- classify
OOMH=$(grep -c -E "^(# )?java\.lang\.OutOfMemoryError: Java heap space|Exception.*java\.lang\.OutOfMemoryError: Java heap space|^java\.lang\.OutOfMemoryError: Java heap space" $R/stdout.log)
OOMA=$(grep -E "java\.lang\.OutOfMemoryError" $R/stdout.log | grep -v -c "Java heap space")
EX=$(sed 's/exit=\([0-9]*\).*/\1/' $R/exit.txt 2>/dev/null)
CL=other
if [ $OK = 0 ]; then CL=invalid
elif [ "$MODE" = r0 ]; then CL=r0
elif [ -n "$TDEATH" ] && [ "$OOMH" -gt 0 ] && [ "$EX" = 137 ]; then CL=OOM-heap
elif [ -n "$TDEATH" ] && [ "$OOMA" -gt 0 ]; then CL=OOM-other
elif [ -z "$TDEATH" ] && [ "$OOMH$OOMA" = 00 ]; then CL=alive; fi
FL=$R/flood.log; [ "$MODE" = r0 ] && FL=$R/flood-3.log
fl=$(awk '/^PROG/{split($2,a,"="); w=a[2]; line[w]=$0} END{for(w in line){n=split(line[w],f," "); for(i=1;i<=n;i++){split(f[i],kv,"="); if(kv[1]~/^(done|ok|refused|timeout|error|badaccept)$/) s[kv[1]]+=kv[2]}} printf "flood done=%d ok=%d refused=%d timeout=%d error=%d badaccept=%d", s["done"],s["ok"],s["refused"],s["timeout"],s["error"],s["badaccept"]}' $FL)
res "$fl wstop=$(grep -c WSTOP $FL)"
pb=$(awk -F, -v t=${TFLOOD:-0} 'NR>1{n++; if($3=="ok")ok++; if($1>=t){m++; if($3=="ok")mo++; else if(!ff)ff=$1}} END{printf "probe all %d/%d ok; after t_flood %d/%d ok; first_fail_after_flood=%s", ok,n,mo,m,(ff?ff-t:"none")}' $R/probe.csv)
res "$pb"
res "banner_heap=$OOMH banner_other=$OOMA exit=$EX kill9=$(grep -c 'Executing /bin/sh -c "kill -9' $R/stdout.log) dump=$(ls $R/*.hprof 2>/dev/null | wc -l) connlines=$(cat $R/logs/system.log* 2>/dev/null | grep -c 'messaging connection established')"
res "ipt_pre=[$(tr '\n' ';' < $R/ipt-pre.txt)] ipt_post=[$(tr '\n' ';' < $R/ipt-post.txt)]"
res "class=$CL"
log "class=$CL; $fl; $pb"
rm -f /mydata/s4/DRIVER-u20-flood.pid
echo DONE >> $R/result.txt
