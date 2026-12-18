#!/usr/bin/env bash
# B12 A11 (copied from R13 A11) (new instrument, no perturbation): gcpause.sh <pid> <run dir> <stopfile> <cassandra log dir>
# Every 5 s, keep every GC pause line and HeapDumper safepoint line of the rotating gc.log* (shipped 10 x 10 MB, heap*=trace)
# in <run dir>/gc.log.pauses (sorted, unique), so the analysis keeps the whole run even when early files are overwritten.
PID=$1; R=$2; STOP=$3; L=$4; OUT=$R/gc.log.pauses; touch $OUT
grab(){ cat $L/gc.log* 2>/dev/null | grep -E 'GC\([0-9]+\) Pause |safepoint region: HeapDumper|Leaving safepoint region' | cat - $OUT | sort -u > $OUT.tmp && mv $OUT.tmp $OUT; }
while kill -0 $PID 2>/dev/null && [ ! -e $STOP ]; do grab; sleep 5; done
grab
