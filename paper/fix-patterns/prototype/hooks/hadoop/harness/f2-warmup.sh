#!/bin/bash
# A18 Hadoop F2: OFF-mode idle warm-up of the patched NodeManager (DESIGN 2.3, R-M6; x3 per case). No attack.
# STATE=b8: the H-B8 attacker's job is submitted and held (map done, reducer RUNNING), no fetches.
# STATE=b13: the H-B13 victim dshell AM is running (relaunching every 30 s), no attacker.
# After SETTLE s: jcmd GC.run twice (5 s apart), then GC.heap_info (heap used after the full GC), a class histogram
# (IndexCache entries; forces one more full GC), the NM JMX memory pools; writes $R/warmup.txt.
# L_base = heap after full GC - cache occupancy (Hadoop: no ledger-external cache, C_cache = 0) - pool counters (none)
#          - ledger charges (OFF: 0).
# Env: RUN STATE [MODE=OFF] [SETTLE=60] (lib.sh env; RUNS_DIR)
set -u
RUN=${RUN:?}; STATE=${STATE:?b8|b13}; MODE=${MODE:-OFF}; SETTLE=${SETTLE:-60}; DUMP=0
. ${HN:-/mydata/jingsong-oom/a18-proto/harness}/lib.sh
cluster_setup
log "RUN=$RUN F2 idle warm-up MODE=$MODE STATE=$STATE HEAP=$HEAP SETTLE=$SETTLE AMPCT=$AMPCT"
cluster_start
instruments_start
case "$STATE" in
  b8) b8_submit ;;
  b13) b13_victim_start ;;
esac
log "settle $SETTLE s"; sleep $SETTLE
jcmd $PID GC.run > /dev/null 2>&1; sleep 5; jcmd $PID GC.run > /dev/null 2>&1; sleep 1
jcmd $PID GC.heap_info > $R/heap-info.txt 2>&1
jcmd $PID GC.class_histogram > $R/histo-warmup.txt 2>&1
jcmd $PID GC.heap_info > $R/heap-info-2.txt 2>&1
curl -s "http://$H:8042/jmx?qry=java.lang:type=MemoryPool,*" > $R/jmx-pools.json
curl -s "http://$H:8042/jmx?qry=java.lang:type=Memory" > $R/jmx-memory.json
used() { awk '/PSYoungGen/{for(i=1;i<=NF;i++) if($i=="used") y=$(i+1)} /ParOldGen/{for(i=1;i<=NF;i++) if($i=="used") o=$(i+1)} END{gsub("K","",y); gsub("K","",o); print (y+o)*1024}' $1; }
{ echo "heap_used_after_gc_bytes $(used $R/heap-info.txt)"
  echo "heap_used_after_histo_gc_bytes $(used $R/heap-info-2.txt)"
  echo "histogram_total $(awk '/^Total/{print $2" "$3}' $R/histo-warmup.txt)"
  echo "indexcache_entries $(awk '/IndexCache\$(A18)?IndexInformation$/{s+=$2} END{print s+0}' $R/histo-warmup.txt)"
  echo "ledger_used $(tail -1 $R/ledger/ledger.csv 2>/dev/null | cut -d, -f3)"
  echo "jmx_heap $(python3 -I -c 'import json,sys; b=json.load(open(sys.argv[1]))["beans"][0]["HeapMemoryUsage"]; print(b["used"], b["committed"], b["max"])' $R/jmx-memory.json 2>&1)"
  echo "indexcache_mb_conf $(grep -o 'mapreduce.tasktracker.indexcache.mb</name><value>[^<]*' $R/nm-conf.xml | sed 's/.*<value>//')"
  echo "nm_log_indexcache $(grep -m1 'IndexCache created' $R/logs/nm.log | cut -c1-200)"
} > $R/warmup.txt
log "warmup: $(tr '\n' ';' < $R/warmup.txt)"
[ "$STATE" = b8 ] && b8_stop_job
[ "$STATE" = b13 ] && b13_victim_stop
cluster_stop
