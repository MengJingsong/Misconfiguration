#!/bin/bash
# B23 A17: abort a run by hand (kill its driver, samplers and nodes). usage: abort.sh <label> <reason>
B=/mydata/jingsong-oom/a17-B23; L=$1
for p in $(ps -u $USER -o pid=,args= | awk -v l="harness/run.sh $L " 'index($0" ", l) {print $1}'); do kill $p; done
for p in $(ps -u $USER -o pid=,args= | awk '/harness\/seq.sh/ && !/awk/ {print $1}'); do kill $p; done
sleep 1
for f in $B/$L/pp*; do kill $(cat $f) 2>/dev/null; done
for i in 1 2 3; do p=$(cat $B/$L/n$i/pid.txt 2>/dev/null); [ -n "$p" ] && kill $p 2>/dev/null; done
sleep 25
for i in 1 2 3; do p=$(cat $B/$L/n$i/pid.txt 2>/dev/null); [ -n "$p" ] && kill -9 $p 2>/dev/null; done
rm -rf /dev/shm/b23a/$L $B/$L/n1/{data,commitlog,hints,saved_caches,cdc_raw} $B/$L/dump/*.hprof
echo "aborted by hand: $2" > $B/$L/DONE.aborted
echo "$(TZ=America/New_York date +%T) $L aborted by hand: $2" >> $B/seq.log
