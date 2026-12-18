#!/usr/bin/env bash
# Known-answer test of stage 2's hprofstacks.py on a JDK 11 x86 dump (pc99): expects exactly one trace with
# "VectorType.toJSONString" (KaHprof$VectorType) and one with KaHprof.main. Leaves nothing running; deletes the dump.
set -u
ROOT=/mydata/jingsong-oom/a11-U8; S=$ROOT/ka-hprof; rm -rf $S; mkdir -p $S
javac -d $S $ROOT/harness/KaHprof.java
( setsid nohup java -Xmx64m -cp $S KaHprof > $S/out.txt 2>&1 < /dev/null & echo $! > $S/pid )
sleep 3; P=$(cat $S/pid)
jcmd $P GC.heap_dump $S/ka.hprof > /dev/null
kill $P; sleep 1; kill -9 $P 2>/dev/null
python3 -I $ROOT/harness/hprofstacks.py $S/ka.hprof VectorType > $S/vt.txt
python3 -I $ROOT/harness/hprofstacks.py $S/ka.hprof KaHprof.main > $S/main.txt
nv=$(grep -c '^--- thread' $S/vt.txt); nm=$(grep -c '^--- thread' $S/main.txt)
grep -q 'KaHprof$VectorType.toJSONString(KaHprof.java:4)' $S/vt.txt && f=1 || f=0
echo "dump=$(stat -c %s $S/ka.hprof)B vt_traces=$nv (want 1) frame_ok=$f (want 1) main_traces=$nm (want 1)"
cat $S/vt.txt
[ "$nv" = 1 ] && [ "$f" = 1 ] && [ "$nm" = 1 ] && echo "KA-HPROF PASS" || echo "KA-HPROF FAIL"
rm -f $S/ka.hprof
