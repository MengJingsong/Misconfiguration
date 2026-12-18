#!/bin/bash
# monitoring helper (not part of the frozen harness): one-shot status of a run
L=/mydata/jingsong-oom/a11-U3/runs/$1/logs
T0=$(grep -o "CLIENTS start epoch=[0-9]*" $L/summary-raw.txt | cut -d= -f2)
echo "now t=$(( $(date +%s) - ${T0:-0} ))s $(date +%T)"
echo "full=$(grep -c "Pause Full (G1" $L/gc-pauses.log) last: $(grep "Pause" $L/gc-pauses.log | tail -2 | sed "s/.*GC(/GC(/" | tr "\n" "|")"
grep -E "ReadStage|Native-Transport-Requests " $L/system.log | tail -2 | sed "s/  */ /g" | cut -c1-160
cat $L/clients/r.* 2>/dev/null | awk "{print \$5, \$8}" | sort | uniq -c | tr "\n" ";"; echo
echo "mem: $(tail -1 $L/memory.txt)"; ls -la $L/*.hprof 2>/dev/null; cat $L/oomseen.txt 2>/dev/null; tail -2 $L/summary-raw.txt | cut -c1-200
