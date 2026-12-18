#!/bin/bash
# A18 overhead benchmark: OFF-mode idle warm-up of the hooked build at heap HEAP (DESIGN 2.3, R-M6; AMENDMENT-A2),
# the procedure of hooks/hadoop/harness/f2-warmup.sh applied to the two ledger daemons of the benchmark (NN and NM)
# in the benchmark's cluster layout, with no workload (the idle state of all three workloads: fresh namespace, no app).
# After SETTLE s, per daemon: jcmd GC.run twice (5 s apart), GC.heap_info (heap used after the full GC), a class
# histogram (forces one more full GC), GC.heap_info again, the JMX memory pools (H = "PS Old Gen" Usage.max) and
# memory bean; writes $R/warmup-<nn|nm>.txt in the f2-warmup.sh format. A calibration step, not a measured run.
# Env: RUN HEAP [SETTLE=60] (ARM is OFF; oh-lib.sh env; RUNS_DIR)
set -u
RUN=${RUN:?}; SETTLE=${SETTLE:-60}; ARM=OFF
. ${OHH:-/mydata/jingsong-oom/a18-proto/overhead/harness}/oh-lib.sh
cluster_setup
log "RUN=$RUN OH idle warm-up ARM=$ARM CONFIG=$CONFIG HEAP=$HEAP SETTLE=$SETTLE NM_MB=$NM_MB"
cluster_start
instruments_start
log "settle $SETTLE s"; sleep $SETTLE
used() { awk '/PSYoungGen/{for(i=1;i<=NF;i++) if($i=="used") y=$(i+1)} /ParOldGen/{for(i=1;i<=NF;i++) if($i=="used") o=$(i+1)} END{gsub("K","",y); gsub("K","",o); print (y+o)*1024}' $1; }
for d in nn nm; do
  [ $d = nn ] && P=$NNPID || P=$NMPID; [ $d = nn ] && port=9870 || port=8042
  jcmd $P GC.run > /dev/null 2>&1; sleep 5; jcmd $P GC.run > /dev/null 2>&1; sleep 1
  jcmd $P GC.heap_info > $R/heap-info-$d.txt 2>&1
  jcmd $P GC.class_histogram > $R/histo-warmup-$d.txt 2>&1
  jcmd $P GC.heap_info > $R/heap-info-2-$d.txt 2>&1
  curl -s "http://$H:$port/jmx?qry=java.lang:type=MemoryPool,*" > $R/jmx-pools-$d.json
  curl -s "http://$H:$port/jmx?qry=java.lang:type=Memory" > $R/jmx-memory-$d.json
  { echo "heap_used_after_gc_bytes $(used $R/heap-info-$d.txt)"
    echo "heap_used_after_histo_gc_bytes $(used $R/heap-info-2-$d.txt)"
    echo "histogram_total $(awk '/^Total/{print $2" "$3}' $R/histo-warmup-$d.txt)"
    echo "ledger_used $(tail -1 $R/ledger-$d/ledger.csv 2>/dev/null | cut -d, -f3)"
    echo "jmx_heap $(python3 -I -c 'import json,sys; b=json.load(open(sys.argv[1]))["beans"][0]["HeapMemoryUsage"]; print(b["used"], b["committed"], b["max"])' $R/jmx-memory-$d.json 2>&1)"
    echo "old_gen_max $(python3 -I -c 'import json,sys; print([b["Usage"]["max"] for b in json.load(open(sys.argv[1]))["beans"] if b["name"].endswith("name=PS Old Gen")][0])' $R/jmx-pools-$d.json 2>&1)"
    echo "max_heap_flag $(grep -o 'MaxHeapSize=[0-9]*' $R/vmflags-$d.txt | cut -d= -f2)"
  } > $R/warmup-$d.txt
  log "warmup $d: $(tr '\n' ';' < $R/warmup-$d.txt)"
done
cluster_stop
