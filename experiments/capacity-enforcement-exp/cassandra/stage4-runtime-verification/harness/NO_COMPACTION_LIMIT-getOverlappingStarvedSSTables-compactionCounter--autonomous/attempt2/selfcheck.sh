#!/bin/bash
# Self-check recount for cluster attempt 2: independent of analyze-arm.sh (awk over the ALTER..PHASE2-END range, distinct pulled sstables).
O=/mydata/jingsong-cass-s4/o235-c2
for T in 25 5 50 1000000 25b; do A=$O/cluster/arm-$T
 SL=$(grep -o "ALTER at system.log line [0-9]*" $A/arm.log | awk '{print $NF}' | head -1); E=$(grep -o "PHASE2-END system.log lines [0-9]*" $A/arm.log | awk '{print $NF}' | head -1)
 awk -v s=$SL -v e=$E -v T=$T 'NR>s && NR<=e { if (/to level=2/) r++; if (/to level=3/) r3++; if (/Adding high-level \(L3\)/) { t++; if (match($0,/nb-[0-9]+-big/)) p[substr($0,RSTART,RLENGTH)]=1 } }
   END { n=0; for (k in p) n++; printf "SELFCHECK %s R=%d to3=%d T=%d distinct=%d\n", T, r, r3, t, n }' $A/system.log
 awk '/^== (P1|Q|F)/{b=$2} /SSTables in each level|SSTable bytes in each level|Space used \(live\)/{gsub(/\t/,""); print "  " b ": " $0}' $A/arm.log
done
