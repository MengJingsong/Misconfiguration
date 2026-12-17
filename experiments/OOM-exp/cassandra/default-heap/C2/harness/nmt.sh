#!/usr/bin/env bash
# NMT reader (A11 C2): every 2 s one line t_ms,nmt_other_committed_kb,nmt_total_committed_kb,rss_anon_kb until <stop-file>
# or the JVM is gone. JDK 8 jcmd (pc89's JDK 11 is a JRE). NA when a reading fails (never the previous value).
P=$1 OUT=$2 STOP=$3; JCMD=/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd
echo "t_ms,nmt_other_kb,nmt_total_kb,rss_anon_kb" > "$OUT"
while [ ! -e "$STOP" ] && kill -0 "$P" 2>/dev/null; do
  t=$(date +%s%3N); nm=$(timeout 10 $JCMD "$P" VM.native_memory summary 2>/dev/null)
  o=$(echo "$nm" | sed -n 's/^-  *Other (reserved=[0-9]*KB, committed=\([0-9]*\)KB).*/\1/p' | head -1)
  tt=$(echo "$nm" | sed -n 's/^Total: reserved=[0-9]*KB, committed=\([0-9]*\)KB.*/\1/p' | head -1)
  ra=$(awk '/RssAnon/{print $2}' /proc/"$P"/status 2>/dev/null)
  echo "$t,${o:-NA},${tt:-NA},${ra:-NA}" >> "$OUT"
  sleep 2
done
