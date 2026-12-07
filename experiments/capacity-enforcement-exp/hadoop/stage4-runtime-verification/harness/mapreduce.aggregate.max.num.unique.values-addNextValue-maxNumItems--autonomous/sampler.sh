#!/usr/bin/env bash
# Amendment A5 sampler: jmap -histo:live of the reduce YarnChild every ~0.5 s until <stopfile> exists.
# Output lines: start-ms end-ms pid TreeMap$Entry-count TreeMap$Entry-bytes
OUT=${1:?out}; STOP=${2:?stopfile}; MAXS=${3:-1200}
JMAP=/usr/lib/jvm/java-8-openjdk-amd64/bin/jmap
end=$(( $(date +%s) + MAXS ))
while [ ! -e "$STOP" ] && [ "$(date +%s)" -lt "$end" ]; do
  pid=$(ps -eo pid,args | awk '$2 ~ /\/java$/ && /org.apache.hadoop.mapred.YarnChild/ && /attempt_[0-9]+_[0-9]+_r_[0-9]+_[0-9]+/ {print $1; exit}')
  if [ -n "$pid" ]; then
    t0=$(date +%s%3N)
    v=$(timeout 30 $JMAP -histo:live "$pid" 2>/dev/null | awk '$4=="java.util.TreeMap$Entry"{print $2, $3; f=1} END{if(!f) print "NA NA"}')
    t1=$(date +%s%3N)
    echo "$t0 $t1 $pid $v" >> "$OUT"
  fi
  sleep 0.5
done
echo "# sampler exit $(date +%s%3N)" >> "$OUT"
