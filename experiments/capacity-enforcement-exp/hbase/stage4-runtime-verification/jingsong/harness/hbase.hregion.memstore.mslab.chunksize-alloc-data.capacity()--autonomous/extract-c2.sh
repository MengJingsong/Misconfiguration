#!/usr/bin/env bash
# C2/C2CTL arm evidence extraction (called by cluster-run.sh; also re-runnable on an arm folder): extract-c2.sh <armdir> <rs pid>
A=$1 RS=$2
GCF=$A/logs/rs-gc-pid$RS.log        # JDK 8 expands -Xloggc %p as "pid<N>"
ROUT=$(ls "$A"/logs/hbase-*-regionserver-*.out) RLOG=$(ls "$A"/logs/hbase-*-regionserver-*.log)
# histograms printed before each full GC (PrintClassHistogramBeforeFullGC, written to the GC log) -> OnheapChunk lines and Total
awk '/Class Histogram \(before full gc\)/{n++} / org\.apache\.hadoop\.hbase\.regionserver\.OnheapChunk$/{print "HIST " n " OnheapChunk instances=" $2 " bytes=" $3} /^Total /{print "HIST " n " Total instances=" $2 " bytes=" $3}' "$GCF" > "$A/hist-onheapchunk.txt"
echo "READING label=histograms count=$(grep -c 'Class Histogram (before full gc)' "$GCF")" >> "$A/readings.txt"
grep -nE 'OutOfMemoryError|kill -9' "$ROUT" > "$A/rs-out-oome.txt" || true
grep -nE 'Run out of memory|java.lang.OutOfMemoryError|exiting on OutOfMemoryError' "$RLOG" > "$A/rs-log-oome.txt" || true
