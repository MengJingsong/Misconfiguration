#!/bin/bash
# OOM-exp hbase:B3 sampler (design §2.6). Usage: sampler.sh <outdir> <pid> <jmxurl> [view]
# jstat -gc every 0.5 s, /proc/<pid>/status VmRSS/VmSwap every 0.5 s, JMX IPC bean every 1 s, and (view)
# jcmd Thread.print every 2 s counting event-loop threads inside CellBlockBuilder.decompress.
# Every line is prefixed with epoch ms. All loops end when <pid> is gone or <outdir>/STOP-SAMPLER exists.
O=$1; P=$2; URL=$3; VIEW=$4
mkdir -p $O
J=${JAVA_HOME:-/usr/lib/jvm/java-8-openjdk-amd64}/bin
alive() { kill -0 $P 2>/dev/null && [ ! -e $O/STOP-SAMPLER ]; }
( $J/jstat -gc $P 500 2>&1 | while IFS= read -r l; do echo "$(date +%s%3N) $l"; done > $O/jstat.txt ) &
( while alive; do echo "$(date +%s%3N) $(grep -E '^(VmRSS|VmSwap)' /proc/$P/status 2>/dev/null | tr -s ' \t' ' ' | tr '\n' ' ')"; sleep 0.5; done > $O/proc.txt ) &
( while alive; do echo "$(date +%s%3N) $(curl -s -m 2 "$URL" | tr -d '\n' | tr -s ' ')"; sleep 1; done > $O/jmx.txt ) &
if [ "$VIEW" = view ]; then
  ( while alive; do
      ts=$(date +%s%3N)
      $J/jcmd $P Thread.print 2>/dev/null > $O/.tp
      n=$(awk '/^"/{name=$0; inl=0} /CellBlockBuilder.decompress/{ if(!seen[name]++) c++ } END{print c+0}' $O/.tp)
      names=$(awk '/^"/{split($0,a,"\""); name=a[2]} /CellBlockBuilder.decompress/{ if(!seen[name]++) printf "%s,", name }' $O/.tp)
      echo "$ts inflating=$n $names"
      sleep 2
    done > $O/threadview.txt; rm -f $O/.tp ) &
fi
wait
