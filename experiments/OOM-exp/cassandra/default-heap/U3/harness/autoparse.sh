#!/usr/bin/env bash
# Scheduling helper (added after the first reading; computes nothing itself): parse a run's OOM dump with the frozen
# hprof_histo.py, niced on CPU 39, only after the *next* D-T run has passed its own endpoint (or the series ended), so
# no parse overlaps a D-T run before its OOM; then delete the dump. usage: autoparse.sh <run> <gate-run|->
R=/mydata/jingsong-oom/a11-U3; L=$R/runs/$1/logs; G=$2
until grep -q '^END' $L/summary-raw.txt 2>/dev/null; do sleep 15; done
if [ "$G" != - ]; then
  until [ -e $R/runs/$G/logs/oomseen.txt ] || grep -q '^END' $R/runs/$G/logs/summary-raw.txt 2>/dev/null || grep -q 'sequence done' $R/seq.log; do sleep 15; done
fi
H=$(ls $L/*.hprof 2>/dev/null | head -1); [ -z "$H" ] && { echo "no hprof in $L" > $L/hprof-deleted.txt; exit 0; }
echo "parse start $(date +%FT%T) gate=$G gate_state=$(ls $R/runs/$G/logs/oomseen.txt 2>/dev/null)" > $L/hprof-parse.log
nice -n 19 taskset -c 39 /usr/bin/time -f "%e s %M kB" python3 -I $R/harness/hprof_histo.py $H 40 > $L/hprof-histo.txt 2> $L/hprof-histo.time
echo "parse end $(date +%FT%T) rc=$?" >> $L/hprof-parse.log
grep -q '^MARKER TALLY' $L/hprof-histo.txt && { rm -f $H; echo "deleted $(date +%FT%T) after hprof_histo.py ($(cat $L/hprof-histo.time))" > $L/hprof-deleted.txt; }
