#!/bin/bash
# B9 heap-dump analysis (offline, python; B6's jhat step replaced by hprof-histo.py because the B9 dump holds millions
# of small objects): thread stacks (hprof-stacks.py; MATCH = inside the multi refusal loop / response build / OOM ctor)
# and the class histogram with estimated shallow sizes + byte[] length histogram. Usage: dump-analyze.sh <dump> <out>
D=$1; OUT=$2; HS=$(dirname $0)
echo "dump $D size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" > $OUT
T0=$(date +%s)
python3 $HS/hprof-stacks.py $D 'doNonAtomicRegionMutation|buildException|stringifyException|createHeaderAndMessageBytes|OutOfMemoryError|CallRunner' > $OUT.stacks 2>&1
echo "--- stacks (hprof-stacks.py; MATCH = refusal loop / response build / CallRunner)" >> $OUT; grep -A40 MATCH $OUT.stacks | head -300 >> $OUT
echo "--- class histogram (hprof-histo.py)" >> $OUT
nice python3 $HS/hprof-histo.py $D 50 > $OUT.histo 2>&1
cat $OUT.histo >> $OUT
echo "analysis done after $(( $(date +%s) - T0 )) s" >> $OUT
