#!/bin/bash
# hbase:B4 Cal (diagnostic unit tier): ParseCal under the RS's JVM flags (CMS, -Xmx16g); histo:live idle and after the parse.
# Usage: cal.sh <run> <N>
set -u
RUN=$1; N=$2
B=/mydata/jingsong-oom-hbase/B4; R=$B/runs/$RUN; L=/mydata/jingsong-s4-hbase/hbase-2.6.7/lib
[ -e $R ] && { echo "exists"; exit 2; }
mkdir -p $R
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; export PATH=$JAVA_HOME/bin:/usr/bin:/bin
exec > >(tee -a $R/run.log) 2>&1
ts() { date +%s%3N; }
CP="$B/harness/classes:$L/*:$L/client-facing-thirdparty/*"
systemd-run --user --scope -p MemorySwapMax=0 --unit=b4-cal-$RUN-$$ java -XX:+UseConcMarkSweepGC -Xmx16g \
  -Xloggc:$R/gc-cal.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -cp "$CP" ParseCal $N 15 > $R/cal.out 2>&1 &
for i in $(seq 1 120); do grep -q IDLE $R/cal.out 2>/dev/null && break; sleep 0.5; done
P=$(pgrep -u $USER -f "ParseCal $N 15" | head -1)
echo "PID $P t=$(ts)"; jcmd $P VM.flags > $R/vmflags.txt
sleep 2
jmap -histo:live $P > $R/histo-idle.txt; echo "IDLE histo t=$(ts) $(tail -1 $R/histo-idle.txt)"
for i in $(seq 1 1200); do grep -q READY $R/cal.out && break; sleep 0.5; done
cat $R/cal.out
jmap -histo:live $P > $R/histo-ready.txt; echo "READY histo t=$(ts) $(tail -1 $R/histo-ready.txt)"
kill $P; sleep 1; kill -9 $P 2>/dev/null
grep -E "QualifierValue$|Ljava.lang.Object;$" $R/histo-idle.txt $R/histo-ready.txt
