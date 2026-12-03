#!/bin/bash
# Summarise one cluster arm. Usage: analyze-arm.sh N
A=/mydata/jingsong-cass-s4/o235-c2/cluster/arm-$1
SL=$(grep -o "ALTER at system.log line [0-9]*" $A/arm.log | awk '{print $NF}' | head -1)
P2=$(tail -n +$((SL+1)) $A/system.log)
echo "ARM N=$1"
echo "javap: $(grep 'NO_COMPACTION_LIMIT = ' $A/arm.log | grep -v sed | tail -1)"
grep -E "^QUIESCE|^stress .* exit|^Total partitions|^Total errors|^Op rate|compact exit" $A/arm.log | sort | uniq -c
awk '/^== /{b=$2} /Space used \(live\)|SSTables in each level|SSTable bytes in each level|keyspace1$/{print b": "$0}' $A/arm.log | sed 's/  */ /g'
echo "phase1: to level=2 $(tail -n +1 $A/system.log | head -n $SL | grep -c 'to level=2')  Adding-L3 $(head -n $SL $A/system.log | grep -c 'Adding high-level (L3)')"
echo "phase2: R(to level=2)=$(echo "$P2" | grep -c 'to level=2')  to level=3=$(echo "$P2" | grep -c 'to level=3')  to level=1=$(echo "$P2" | grep -c 'to level=1')  T(Adding L3)=$(echo "$P2" | grep -c 'Adding high-level (L3)')  Adding other=$(echo "$P2" | grep 'Adding high-level' | grep -vc '(L3)')"
echo "note: phase2 counts include the major compaction; split at PHASE2-END line $(grep -o 'PHASE2-END system.log lines [0-9]*' $A/arm.log | awk '{print $NF}')"
E=$(grep -o 'PHASE2-END system.log lines [0-9]*' $A/arm.log | awk '{print $NF}' | head -1)
P2Q=$(sed -n "$((SL+1)),${E}p" $A/system.log)
echo "phase2 to Q: R=$(echo "$P2Q" | grep -c 'to level=2')  to3=$(echo "$P2Q" | grep -c 'to level=3')  T=$(echo "$P2Q" | grep -c 'Adding high-level (L3)')"
zcat $A/debug.log.gz | awk '/CompactionCounter: 3:/{c=$NF; n++} /Adding high-level \(L3\)/{t++; if(!f){f=1; print "first trigger: counter3="c" at counter-line #"n}} END{print "counter3 lines="n" triggers(debug)="t" last counter3="c}'
# Rounds after the ALTER from debug.log TRACE: counter3 per round, and the counter3 value of the round in which each trigger fired.
zcat $A/debug.log.gz | awk '/CompactionCounter: 3:/{c=$NF} /Adding high-level \(L3\)/{print c}' | awk 'NR==1{f=$1} {n++} END{print "trigger rounds (counter3 at trigger): first="f" n="n}'
zcat $A/debug.log.gz | awk '/CompactionCounter: 3:/{print $NF}' | awk 'NR>1 && $1!=p+1{r++} {p=$1} END{print "counter3 resets/jumps after first line: "r+0}'
grep -E "^PASS|^DRAIN-STOP" $A/arm.log
