#!/bin/bash
# V4 one measured run on pc89 (case.md §2.5 "Sequence per run"). NN + DN must be up (setup.sh hdfs-start), no YARN.
# Env: RUN ARM HEAP(512m|2g|4g|8g|def) SEQ="<job ids in view order>"
#   [CONF="k=v ..." (mapred-site, intervention arms only)  HISTO="1 2" (class histogram after these views)
#    HISTO0=1 (baseline histogram)  DUMP=0|1 (HeapDumpOnOutOfMemoryError)  HDUMP="i" (GC.heap_dump after view i)
#    HOLD=120  PAUSE=30  TMO=900  X1=<10-task job id>  RESTART=1  FINALHISTO=0|1]
set -u
. $(dirname $0)/env.sh
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; SEQ=${SEQ:?}; CONF=${CONF:-}; HISTO=${HISTO:-}; HISTO0=${HISTO0:-1}
DUMP=${DUMP:-0}; HDUMP=${HDUMP:-}; HOLD=${HOLD:-120}; PAUSE=${PAUSE:-30}; TMO=${TMO:-900}; X1=${X1:-job_1790000000100_0003}
RESTART=${RESTART:-1}; FINALHISTO=${FINALHISTO:-0}
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids}
cp -r $CB/. $R/conf/
{ echo '<?xml version="1.0"?>'; echo '<configuration>'
  sed -n '/<property>/p' $CB/mapred-site.xml
  for kv in $CONF; do echo "  <property><name>${kv%%=*}</name><value>${kv#*=}</value></property>"; done
  echo '</configuration>'; } > $R/conf/mapred-site.xml
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
export HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
log() { echo "$(now) $*" | tee -a $R/run.log; }
URL=http://$FQ:19888/ws/v1/history
log "RUN=$RUN ARM=$ARM HEAP=$HEAP SEQ='$SEQ' CONF='$CONF' HISTO='$HISTO' DUMP=$DUMP HDUMP='$HDUMP' HOLD=$HOLD PAUSE=$PAUSE TMO=$TMO X1=$X1"
jhs_pids() { ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R/logs" '/proc_historyserver/ && index($0,c) && !/awk/ {print $1}'; }
start_jhs() {  # $1 = tag (1 = measured, 2 = restart check)
  local tag=$1 opts="-Xloggc:$R/gc-jhs$1.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
  [ "$DUMP" = 1 ] && [ "$tag" = 1 ] && opts="$opts -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
  local heapenv="HADOOP_JOB_HISTORYSERVER_HEAPSIZE=$HEAP"; [ "$HEAP" = def ] && heapenv="V4_DEFHEAP=1"
  env $heapenv MAPRED_HISTORYSERVER_OPTS="$opts" HADOOP_ROOT_LOGGER=INFO,RFA HADOOP_LOGFILE=jhs$tag.log \
    systemd-run --user --scope -q -p MemorySwapMax=0 \
    setsid bash -c "mapred historyserver > $R/jhs$tag.out 2>&1; echo \"exit=\$? \$(date +%s%3N)\" > $R/jhs$tag.exit" \
    < /dev/null > /dev/null 2>&1 &
  PID=""; for i in $(seq 120); do PID=$(jhs_pids | head -1); [ -n "$PID" ] && break; sleep 0.5; done
  local t0=$(now) up=no
  for i in $(seq 240); do grep -q "Existing job initialization finished" $R/logs/jhs$tag.log 2>/dev/null && \
    curl -sf -m 5 $URL/info > /dev/null && { up=yes; break; }; [ -e $R/jhs$tag.exit ] && break; sleep 0.5; done
  log "jhs$tag pid=$PID up=$up in $(( $(now) - t0 )) ms"
}
stop_jhs() {
  for p in $(jhs_pids); do kill $p; done
  for i in $(seq 60); do [ -z "$(jhs_pids)" ] && break; sleep 0.5; done
  for p in $(jhs_pids); do log "JHS $p did not stop in 30 s: kill -9"; kill -9 $p; done
  sleep 1
}

start_jhs 1
VP=$PID; echo $VP > $R/victim.pid
[ -n "$VP" ] || { log "ABORT: no JHS pid"; exit 4; }
sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $VP VM.flags > $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$VP/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$VP/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max 2>&1)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max 2>&1)"
  swapon --show; free -m; uname -r; java -version 2>&1; } > $R/env.txt 2>&1
curl -s "http://$FQ:19888/conf" > $R/jhs-conf.xml
python3 -I - $R/jhs-conf.xml > $R/getconf.txt <<'PY'
import sys, xml.etree.ElementTree as ET
keys = """mapreduce.jobhistory.loadedjobs.cache.size mapreduce.jobhistory.loadedtasks.cache.size mapreduce.jobhistory.loadedjob.tasks.max
mapreduce.jobhistory.joblist.cache.size mapreduce.jobhistory.max-age-ms mapreduce.jobhistory.move.interval-ms mapreduce.jobhistory.move.thread-count
mapreduce.jobhistory.jhist.format mapreduce.job.max.map mapreduce.job.counters.max mapreduce.job.counters.groups.max
mapreduce.job.split.metainfo.maxsize hadoop.http.max.threads mapreduce.cluster.acls.enabled hadoop.security.authentication
hadoop.http.authentication.simple.anonymous.allowed hadoop.http.idle_timeout.ms fs.defaultFS""".split()
c = {p.findtext("name"): (p.findtext("value"), p.findtext("source")) for p in ET.parse(sys.argv[1]).getroot().iter("property")}
for k in keys: print(f"{k}={c.get(k, ('<unset>',''))[0]}   [{c.get(k, ('',''))[1]}]")
PY
log "victim pid $VP; $(grep -o 'MaxHeapSize=[0-9]*\|NewSize=[0-9]*\|OldSize=[0-9]*\|MaxNewSize=[0-9]*\|UseParallelGC\|UseG1GC' $R/vmflags.txt | tr '\n' ' ')"
[ "$HISTO0" = 1 ] && { jcmd $VP GC.class_histogram > $R/histo-0.txt 2>&1; log "histogram 0 (baseline)"; }
( while [ -e /proc/$VP ]; do echo "$(date +%s%3N) $(awk '/VmRSS/{r=$2} /VmHWM/{h=$2} END{print r, h}' /proc/$VP/status 2>/dev/null)"; sleep 1; done ) > $R/rss.log 2>&1 &
SAMP=$!
jstat -gc -t $VP 1000 > $R/jstat.log 2>&1 &
JST=$!
$HN/jhs-probe.sh $URL > $R/probe.log 2>&1 &
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE; idle 30 s"
sleep 30

alive() { [ -e /proc/$VP ] && ! [ -e $R/jhs1.exit ]; }
# driver (view-seq): one request at a time, stop at first non-200 / timeout / JHS gone
i=0; END=end-of-sequence
for J in $SEQ; do
  i=$((i+1))
  alive || { END="jhs-gone-before-$i"; break; }
  t0=$(now)
  out=$(curl -s -m $TMO -o $R/resp-$i.json -w '%{http_code} %{time_total}' -H 'Accept: application/json' $URL/mapreduce/jobs/$J); rc=$?
  t1=$(now)
  mt=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["job"]["mapsTotal"])' $R/resp-$i.json 2>/dev/null || echo -)
  echo "$i $J $t0 $t1 $out rc=$rc mapsTotal=$mt" >> $R/driver.log
  log "view $i $J -> $out rc=$rc mapsTotal=$mt ($(( t1 - t0 )) ms)"
  code=${out%% *}
  if [ "$rc" != 0 ] || [ "$code" != 200 ]; then END="view-$i-code-$code-rc-$rc"; break; fi
  for h in $HISTO; do [ "$h" = $i ] && alive && { jcmd $VP GC.class_histogram > $R/histo-$i.txt 2>&1; log "histogram after view $i"; }; done
  for h in $HDUMP; do [ "$h" = $i ] && alive && { jcmd $VP GC.heap_dump $R/dump-after-$i.hprof > /dev/null 2>&1; log "heap dump after view $i"; }; done
  sleep $PAUSE
done
log "driver end: $END"
# hold
t0=$(now); while [ $(( $(now) - t0 )) -lt $(( HOLD * 1000 )) ]; do alive || break; sleep 1; done
log "hold done; alive=$(alive && echo yes || echo no)"
if alive; then
  [ "$FINALHISTO" = 1 ] && { jcmd $VP GC.class_histogram > $R/histo-final.txt 2>&1; log "final histogram (after hold)"; }
  F=$(echo $SEQ | awk '{print $1}')
  o1=$(curl -s -m $TMO -o $R/resp-first.json -w '%{http_code} %{time_total}' -H 'Accept: application/json' $URL/mapreduce/jobs/$F)
  log "post: first job $F -> $o1"
  o2=$(curl -s -m 300 -o $R/resp-x1.json -w '%{http_code} %{time_total}' -H 'Accept: application/json' $URL/mapreduce/jobs/$X1)
  log "post: X1 $X1 -> $o2"
  jstack $VP > $R/jstack.txt 2>&1
fi
kill $PROBE $SAMP $JST 2>/dev/null
grep -c 'Loading job' $R/logs/jhs1.log | sed 's/^/loading-lines /' >> $R/run.log
stop_jhs
sleep 2
[ -e $R/jhs1.exit ] && log "jhs1 $(cat $R/jhs1.exit)"
sudo -n dmesg | tail -n +$(( $(cat $R/dmesg.start) + 1 )) > $R/dmesg.run
if [ "$RESTART" = 1 ]; then
  DUMP=0 start_jhs 2
  o=$(curl -s -m 30 -o $R/resp-restart-list.json -w '%{http_code}' "$URL/mapreduce/jobs?limit=20")
  log "restart check: job list -> $o"
  stop_jhs
fi
log "run end"
