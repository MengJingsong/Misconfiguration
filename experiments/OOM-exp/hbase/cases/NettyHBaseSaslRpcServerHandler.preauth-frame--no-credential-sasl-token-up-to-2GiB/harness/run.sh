#!/bin/bash
# OOM-exp hbase:U12 one run from a clean start on the Kerberos kit (design §2.5 "Timeline per run", §2.8 arms).
# Env: RUN (run id, e.g. T-D-S-1)  ARM (T-D|C-D|I-D|T-H|C-H|I-H)  BUDGET (S|DEF|X|X3|X4)
#      DIAG (0|1: run-3 diagnostics: jmap -histo:live at H+170 s for hold arms; HeapDumpOnOutOfMemoryError for complete arms)
#      AEXTRA (extra attacker args, optional arms only, e.g. "--auth 82")
# Kit: experiments/OOM-exp/hbase/kerberos (KDC started once per session with start-kdc.sh; the run starts ZK, HMaster,
# RS itself from a fresh distribution copy and a fresh hbase.tmp.dir, and stops them at the end; the KDC is kept).
set -u
B=/mydata/jingsong-oom-hbase/U12
RUN=${RUN:?RUN}; ARM=${ARM:?ARM}; BUDGET=${BUDGET:?BUDGET}
R=$B/runs/$RUN
HS=$(cd "$(dirname "$0")" && pwd)
KIT=$(cd "$HS/../../../kerberos" && pwd)
export KR=$B/kit RD=$R HB=$R/hbase
case "$BUDGET" in
  S)   export RS_HEAP=4g RS_OFFHEAP=4g ;;
  DEF) unset RS_HEAP RS_OFFHEAP ;;
  X)   export RS_HEAP=2g RS_OFFHEAP=8g ;;
  X3)  export RS_HEAP=3g RS_OFFHEAP=8g ;;
  X4)  export RS_HEAP=4g RS_OFFHEAP=8g ;;
  *) echo "BUDGET?"; exit 2 ;;
esac
DIAG=${DIAG:-0}; AEXTRA=${AEXTRA:-}
case "$ARM" in T-D|C-D|I-D) KIND=hold ;; T-H|C-H|I-H) KIND=complete ;; *) echo "ARM?"; exit 2 ;; esac
BUILD=base; case "$ARM" in I-*) BUILD=patched ;; esac
. "$KIT/kit-env.sh"
FQDN=$(hostname -f)
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p "$R/out" "$R/s" "$R/dump"
ms() { date +%s%3N; }
note() { echo "$(ms) $(date -u +%T) $*" | tee -a "$R/run.log"; }
note "RUN=$RUN ARM=$ARM KIND=$KIND BUDGET=$BUDGET (RS_HEAP=${RS_HEAP:-unset} RS_OFFHEAP=${RS_OFFHEAP:-unset}) BUILD=$BUILD DIAG=$DIAG AEXTRA='$AEXTRA' host=$FQDN"
alive "$KDC_PID" || { note "ABORT: KDC not running (start-kdc.sh)"; exit 1; }
if pgrep -u "$USER" -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | grep -qE ':(2181|160[0-3][0-9]) '; then
  note "ABORT: HBase JVM or port already up"; exit 1; fi
SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7; [ "$BUILD" = patched ] && SRC=$B/hbase-patched
[ -d "$SRC" ] || { note "ABORT: no distribution at $SRC (build-patched.sh?)"; exit 1; }
cp -a "$SRC" "$HB"
note "hbase-server jar sha256 $(sha256sum "$HB/lib/hbase-server-2.6.7.jar" | cut -c1-16) (BUILD=$BUILD)"
mkdir -p "$R/logs"
GCF="-XX:NativeMemoryTracking=summary -Xloggc:$R/logs/rs-gc-%p.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
# A1 (stage 2, 2026-12-10): the VM's OnOutOfMemoryError banner ("java.lang.OutOfMemoryError: Java heap space",
# "Executing /bin/sh -c kill -9 ...") is overwritten in the .out by hbase-daemon.sh's "Killed" line (seen in T-H-X-1
# attempt 1; known from B2/B11/S8); log the VM output to its own file and add its OOM lines to rs-log-hits.txt.
GCF="$GCF -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/rs-vm-pid%p.log"
[ "$DIAG" = 1 ] && [ "$KIND" = complete ] && GCF="$GCF -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/dump/"
export RS_OPTS="$GCF" RS_WRAP="systemd-run --user --scope -q -p MemorySwapMax=0 --unit=u12-rs-$RUN-$$ --"
FRESH=1 "$KIT/start-hbase.sh" > "$R/out/start-hbase.txt" 2>&1 || { note "ABORT: start-hbase failed: $(tail -3 "$R/out/start-hbase.txt")"; exit 1; }
note "$(grep 'HBase up' "$R/out/start-hbase.txt")"
cp "$R/conf-diff.txt" "$R/out/conf-diff.txt"
RSPID=$(cat "$RS_PID"); MPID=$(cat "$M_PID"); ZPID=$(cat "$ZK_PID")
cat /proc/$RSPID/cgroup > "$R/out/rs-cgroup.txt"
CG=$(sed -n 's#^0::##p' /proc/$RSPID/cgroup); for f in memory.max memory.swap.max; do echo "$f=$(cat /sys/fs/cgroup$CG/$f 2>/dev/null)"; done >> "$R/out/rs-cgroup.txt"
# ---- victim setup (admin creates u12ctl and grants the victim; the victim writes its rows)
mkdir -p "$KR/classes"
javac -nowarn -d "$KR/classes" -cp "$(kitcp)" "$HS/U12Control.java" || { note "ABORT: javac"; exit 1; }
CP="$(kitcp)"; LOGP=-Dlog4j2.configurationFile=$HS/log4j2-quiet.properties
java -Xmx512m $KRBOPT $LOGP -cp "$CP" U12Control setup "$(princ hbase)" "$(princ victim)" "$KEYTAB" > "$R/out/setup.log" 2>&1
note "setup: $(grep -E 'READY|FAILED' "$R/out/setup.log")"
grep -q READY "$R/out/setup.log" || note "INVALID-RUN: victim setup failed"
# ---- resolved values (V6/V7) and pre-attack state
jcmd $RSPID VM.flags > "$R/out/rs-vmflags.txt" 2>&1
ps -o args= -p $RSPID > "$R/out/rs-cmdline.txt"
cp /proc/$RSPID/limits "$R/out/rs-limits.txt"
{ swapon --show; free -m; } > "$R/out/swap.txt" 2>&1
curl -s -m 10 "http://$FQDN:16030/conf" > "$R/out/rs-conf.xml"
note "FLAGS $(tr ' ' '\n' < "$R/out/rs-vmflags.txt" | grep -E 'UseConcMarkSweepGC|MaxHeapSize|MaxNewSize|OldSize|MaxDirectMemorySize' | tr '\n' ' ')"
grep -q 'OnOutOfMemoryError=kill -9 %p' "$R/out/rs-cmdline.txt" && note "CMDLINE has OnOutOfMemoryError=kill -9 %p"
for k in hbase.security.authentication hbase.security.authorization hbase.ipc.server.fallback-to-simple-auth-allowed \
         hbase.ipc.max.request.size hbase.netty.worker.count hbase.rpc.server.impl hbase.netty.rpcserver.allocator \
         hbase.rpc.protection hbase.ipc.server.max.callqueue.size hbase.coprocessor.region.classes; do
  python3 -I -c 'import sys,xml.etree.ElementTree as E; r=E.parse(sys.argv[1]).getroot(); k=sys.argv[2]; v=[p.find("value").text for p in r.findall("property") if p.find("name").text==k]; print(k+"="+(str(v[0]) if v else "(unset)"))' "$R/out/rs-conf.xml" $k
done > "$R/out/resolved-conf.txt" 2>&1
note "CONF $(tr '\n' ' ' < "$R/out/resolved-conf.txt")"
# D = Netty's direct limit = -XX:MaxDirectMemorySize if set, else Runtime.maxMemory() (= heap max)
D=$(python3 -I - $RSPID "$FQDN" <<'PY'
import json, re, subprocess, sys, urllib.request
f = subprocess.run(['jcmd', sys.argv[1], 'VM.flags'], capture_output=True, text=True).stdout
m = re.search(r'MaxDirectMemorySize=(\d+)', f)
if m and int(m.group(1)) > 0:
    print(m.group(1))
else:
    j = json.load(urllib.request.urlopen('http://%s:16030/jmx?qry=java.lang:type=Memory' % sys.argv[2]))
    print(j['beans'][0]['HeapMemoryUsage']['max'])
PY
)
BN=$(curl -s -m 5 "http://$FQDN:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["beans"][0]["nettyDirectMemoryUsage"])')
NOF=$(awk '/Max open files/{print $4}' /proc/$RSPID/limits); FD0=$(ls /proc/$RSPID/fd | wc -l)
read PLO PHI < /proc/sys/net/ipv4/ip_local_port_range
CMAX=$(python3 -I -c "print(min(6*($NOF-$FD0)//10, 8*($PHI-$PLO)//10, 20000))")
E=$(( 2 * $(nproc) ))
python3 -I "$HS/analyze.py" --predict "$D" "$BN" > "$R/out/prediction.txt"
note "D(direct limit)=$D BN(nettyDirectMemoryUsage)=$BN nofile=$NOF fds=$FD0 C_max=$CMAX E=$E"
note "PRED $(tr '\n' ';' < "$R/out/prediction.txt")"
jcmd $RSPID VM.native_memory baseline > "$R/out/nmt-baseline.txt" 2>&1
# ---- samplers and victim client
setsid python3 -I "$HS/u12_sampler.py" "$R/s" $RSPID "$FQDN" > "$R/out/sampler.out" 2>&1 < /dev/null &
SP=$!
setsid java -Xmx768m $KRBOPT $LOGP -cp "$CP" U12Control probe "$(princ victim)" "$KEYTAB" "$R/out/control.csv" "$R/s/STOP-PROBE" 7200 > "$R/out/control.stdout" 2>&1 < /dev/null &
PP=$!
T_B=$(ms); note "control client started; baseline window B (60 s) from T_B=$T_B"
sleep 60
# ---- attacker (no credentials: raw sockets)
case "$ARM" in
  T-D|I-D) AARGS="--mode hold --auth 81" ;;
  C-D)     NB=$(sed -n 's/^BULK_FIXED=//p' "$R/out/prediction.txt"); AARGS="--mode hold --auth 80 --bulk-fixed $NB" ;;
  T-H|I-H) AARGS="--mode complete --auth 81 --k 1" ;;
  C-H)     AARGS="--mode complete --auth 81 --decl 268435456 --repeat 8" ;;
esac
case "$BUDGET" in DEF) ATO=4200; LMAX=2700 ;; *) ATO=2400; LMAX=1500 ;; esac
T_A=$(ms); note "attacker start T_A=$T_A args: $AARGS $AEXTRA (timeout ${ATO}s, ladder-max ${LMAX}s)"
timeout $ATO python3 -I -u "$HS/u12_attacker.py" --host "$FQDN" --port 16020 $AARGS $AEXTRA --eloops $E --cmax $CMAX \
  --ladder-max $LMAX --hold 180 --wait 60 --log "$R/out/attacker.tsv" > "$R/out/attacker.stdout" 2>&1 &
AP=$!
RS_EXIT=""; T_H=""; NB1=0; N90=0; HD=0; NST=0
while kill -0 $AP 2>/dev/null; do
  if [ -z "$RS_EXIT" ] && ! kill -0 $RSPID 2>/dev/null; then RS_EXIT=$(ms); note "RS PROCESS GONE"; fi
  if [ $NB1 = 0 ] && grep -q $'^PHASE\tBULK-END' "$R/out/attacker.tsv" 2>/dev/null; then NB1=1
    note "bulk end: $(grep $'^PHASE\tBULK-END' "$R/out/attacker.tsv" | cut -f4)"
    jcmd $RSPID VM.native_memory summary.diff scale=MB > "$R/out/nmt-diff-bulkend.txt" 2>&1; fi
  if [ $NST = 0 ] && grep -q 'stalled-at-decl-1' "$R/out/attacker.tsv" 2>/dev/null; then NST=1
    note "complete mode: first connection stalled at DECL-1"
    jcmd $RSPID VM.native_memory summary.diff scale=MB > "$R/out/nmt-diff-stalled.txt" 2>&1; fi
  if [ -z "$T_H" ] && grep -q $'^PHASE\tHOLD-START' "$R/out/attacker.tsv" 2>/dev/null; then
    T_H=$(grep $'^PHASE\tHOLD-START' "$R/out/attacker.tsv" | cut -f3); note "hold start T_H=$T_H ($(grep $'^PHASE\tHOLD-START' "$R/out/attacker.tsv" | cut -f4))"; fi
  if [ -n "$T_H" ]; then
    el=$(( $(ms) - T_H ))
    if [ $N90 = 0 ] && [ $el -ge 90000 ]; then N90=1; note "H+90 NMT diff"
      jcmd $RSPID VM.native_memory summary.diff scale=MB > "$R/out/nmt-diff-h90.txt" 2>&1; fi
    if [ "$DIAG" = 1 ] && [ $HD = 0 ] && [ $el -ge 170000 ]; then HD=1; T_HI=$(ms); note "H+170 jmap -histo:live start"
      jmap -histo:live $RSPID > "$R/out/histo-h170.txt" 2>&1; note "histo done ($(( $(ms) - T_HI )) ms) T_HISTO=$T_HI"; fi
  fi
  sleep 0.5
done
wait $AP; AEXIT=$?
T_C=$(ms); note "attacker ended (exit $AEXIT); recovery window R (60 s) from T_C=$T_C"
for i in $(seq 120); do
  if [ -z "$RS_EXIT" ] && ! kill -0 $RSPID 2>/dev/null; then RS_EXIT=$(ms); note "RS PROCESS GONE"; fi
  sleep 0.5
done
jcmd $RSPID VM.native_memory summary.diff scale=MB > "$R/out/nmt-diff-rend.txt" 2>&1
kill -0 $RSPID 2>/dev/null && RSUP=1 || RSUP=0
note "R end; RS alive=$RSUP"
curl -s -m 10 "http://$FQDN:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Server" > "$R/out/master-server-end.json"
touch "$R/s/STOP-PROBE" "$R/s/STOP"
sleep 4; kill $PP $SP 2>/dev/null
echo "RUN=$RUN ARM=$ARM KIND=$KIND BUDGET=$BUDGET BUILD=$BUILD T_B=$T_B T_A=$T_A T_H=$T_H T_C=$T_C RS_EXIT=${RS_EXIT:-none} RS_UP_AT_END=$RSUP D=$D BN=$BN CMAX=$CMAX E=$E" > "$R/out/times.txt"
# ---- endpoint extraction (inputs of analyze.py)
RSLOG=$(ls "$R"/logs/hbase-$USER-regionserver-*.log | head -1); RSOUT=$(ls "$R"/logs/hbase-$USER-regionserver-*.out | head -1)
cp "$RSOUT" "$R/out/rs.out" 2>/dev/null
grep -n -E 'OutOfDirectMemoryError|OutOfMemoryError|TooLongFrameException|Error when doing SASL handshade|Auth failed for|ABORTING|FATAL' "$RSLOG" | cut -c1-600 > "$R/out/rs-log-hits.txt"
for f in "$R"/logs/rs-vm-pid*.log; do [ -f "$f" ] && grep -E 'java\.lang\.OutOfMemoryError|Executing /bin/sh' "$f" | sed "s#^#$(basename "$f"): #" | cut -c1-600; done > "$R/out/rs-vm-hits.txt"
cat "$R/out/rs-vm-hits.txt" >> "$R/out/rs-log-hits.txt"   # A1
if [ "$DIAG" = 1 ] && ls "$R"/dump/*.hprof >/dev/null 2>&1; then
  python3 -I "$HS/hprof-stacks.py" "$R"/dump/*.hprof 'NettyHBaseSaslRpcServerHandler|ByteToMessageDecoder' > "$R/out/hprof-stacks.txt" 2>&1; fi
python3 -I "$HS/analyze.py" --run "$R" > "$R/out/analysis.json" 2> "$R/out/analysis.err"
note "ANALYSIS $(python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["endpoint"], "|", d["label"])' "$R/out/analysis.json" 2>&1)"
# ---- stop everything this run started (the KDC is kept for the next run)
HBASE_ONLY=1 "$KIT/stop-all.sh" >> "$R/run.log" 2>&1
systemctl --user stop "u12-rs-$RUN-$$.scope" 2>/dev/null
pkill -f "u12_sampler.py $R/s" 2>/dev/null; pkill -f "U12Control probe" 2>/dev/null; pkill -f u12_attacker.py 2>/dev/null
sleep 2
LEFT=$(pgrep -u "$USER" -af 'Dproc_(zookeeper|master|regionserver)|U12Control|u12_attacker|u12_sampler'); [ -n "$LEFT" ] && note "WARNING: processes left: $LEFT"
ss -ltn | grep -E ':(2181|160[0-3][0-9]) ' && note "WARNING: ports left"
sudo -n dmesg -T 2>/dev/null | tail -100 | grep -i -E 'killed process|out of memory' > "$R/out/dmesg-oom.txt"
rm -rf "${R:?}/hbase" "${R:?}/tmp"
find "$R/dump" -name '*.hprof' -size +0 -exec gzip -1 {} \; 2>/dev/null
note "run done; folder $(du -sh "$R" | cut -f1)"
