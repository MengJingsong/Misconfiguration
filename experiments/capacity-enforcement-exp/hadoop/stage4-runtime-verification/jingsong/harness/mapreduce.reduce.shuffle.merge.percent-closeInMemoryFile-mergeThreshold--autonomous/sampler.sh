#!/usr/bin/env bash
# A6 sampler: waits (<= $2 s) for the reduce YarnChild, then samples it back to back (1 s sleep) until it exits.
# Line: SAMPLE <epoch_ms> <pid> | jstat -gc fields | [B instances bytes | histo total bytes | VmRSS kB VmHWM kB
OUT=${1:?}; DEADLINE=$(( $(date +%s) + ${2:-1500} ))
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; J=$JAVA_HOME/bin
pid=""
while [ -z "$pid" ] && [ $(date +%s) -lt $DEADLINE ]; do
  pid=$(ps -C java -o pid=,args= | awk '/org\.apache\.hadoop\.mapred\.YarnChild/ && /attempt_[0-9_]*_r_0/ {print $1; exit}')
  [ -z "$pid" ] && sleep 0.5
done
[ -z "$pid" ] && { echo "NOREDUCE $(date +%s%3N)" >> $OUT; exit 0; }
echo "FOUND $(date +%s%3N) $pid $(ps -o args= -p $pid | grep -o 'attempt_[0-9_a-z]*')" >> $OUT
echo "JSTATHDR $($J/jstat -gc $pid 2>/dev/null | head -1)" >> $OUT
while kill -0 $pid 2>/dev/null && [ $(date +%s) -lt $DEADLINE ]; do
  ts=$(date +%s%3N)
  js=$(timeout 10 $J/jstat -gc $pid 2>/dev/null | tail -1)
  h=$(timeout 30 $J/jmap -histo:live $pid 2>/dev/null | awk '$4=="[B"{b=$2" "$3} /^Total/{t=$3} END{print b" | "t}')
  te=$(date +%s%3N)
  m=$(awk '/VmRSS|VmHWM/{printf "%s ", $2}' /proc/$pid/status 2>/dev/null)
  echo "SAMPLE $ts $te $pid | $js | $h | $m" >> $OUT
  sleep 1
done
echo "END $(date +%s%3N)" >> $OUT
