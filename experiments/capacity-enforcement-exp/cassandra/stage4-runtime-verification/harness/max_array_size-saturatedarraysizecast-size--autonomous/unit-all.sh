#!/bin/bash
# o172 unit tier (B2e verbatim runs U1-U9, with S4-A1(d)(e)(h)). Run on the node.
export S4=/mydata/jingsong-cass-s4/o172
mkdir -p $S4/logs
exec > >(tee -a $S4/logs/unit-driver.log) 2>&1
echo "UNIT START $(date) $(date +%s%3N)"; free -g; df -h $S4
XMX=${XMX:-12g}; XDM=${XDM:-8g}
MiB=1048576
run() { B=$1; NAME=$2; shift 2; C=$S4/cass-$B
  echo "== $NAME build=$B ARGS=$ARGS extra=$* xmx=$XMX xdm=$XDM $(date +%s%3N)"
  J11=$(grep -v '^#' $C/conf/jvm11-clients.options | grep -v '^$' | tr '\n' ' ')   # S4-A4 (defect R1)
  java -Xms$XMX -Xmx$XMX -XX:+UseG1GC -XX:MaxDirectMemorySize=$XDM $J11 \
       -Xlog:gc*:file=$S4/unit-gc-$NAME.log:time,uptime \
       -Dlogback.configurationFile=$C/conf/logback-tools.xml "$@" \
       -cp "$S4/harness/out-$B:$C/build/classes/main:$C/lib/*:$C/build/lib/jars/*" \
       org.apache.cassandra.io.util.DobCapProbe $ARGS 2>&1 | tee $S4/unit-$NAME.txt
  echo "== $NAME exit=${PIPESTATUS[0]} $(date +%s%3N)"; }
ONLY=${ONLY:-U1 U2 U3 U4 U5 U6 U7 U8 U9}
for R in $ONLY; do case $R in
U1) ARGS="heap $((2304*MiB)) $MiB"    run stock   U1 ;;
U2) ARGS="heap $((1500*MiB)) $MiB"    run stock   U2 ;;
U3) ARGS="heap $((1400*MiB)) $MiB"    run stock   U3 ;;
U4) ARGS="scratch $((2304*MiB)) $MiB" run stock   U4 ;;
U5) ARGS="fixed $((400*MiB)) $MiB"    run stock   U5 ;;
U6) ARGS="heap $((400*MiB)) $MiB"     run patched U6 -Do172.dob.max_array_size=314572800 ;;
U7) ARGS="heap $((400*MiB)) $MiB"     run patched U7 -Do172.dob.max_array_size=104857600 ;;
U8) ARGS="heap $((2304*MiB)) $MiB"    run patched U8 ;;
U9) ARGS="heap $((400*MiB)) $MiB"     run stock   U9 ;;
esac; done
grep -H 'MAX_ARRAY_SIZE=\|^CAP\|^RESULT\|^AFTER_CLOSE\|BufferOverflowException\|at org.apache.cassandra.io.util' $S4/unit-U*.txt > $S4/unit-summary.txt
cat $S4/unit-summary.txt
ps -u $(id -un) -o pid=,args= | awk '/DobCapProbe/ && !/awk/' || true
ps -u $(id -un) -o pid=,args= | awk '/DobCapProbe/ && !/awk/ {f=1} END {if (!f) print "no harness JVM left"}'
echo "UNIT END $(date) $(date +%s%3N)"
