#!/bin/bash
# B13 R0a (case file §2.5): GlobProbe on 50,000 files (+ a real empty "stderr") in a separate -Xmx8g JVM; class
# histogram at each hold. Output in runs/r0a/.
B=/mydata/jingsong-oom/B13; R=$B/runs/r0a; HD=$B/hadoop; J8=/usr/lib/jvm/java-8-openjdk-amd64
export JAVA_HOME=$J8 PATH=$J8/bin:$HD/bin:/usr/bin:/bin
mkdir -p $R/dir $R/classes; : > $R/dir/stderr
python3 -I $B/harness/mkfiles.py $R/dir 50000 > $R/mk.log
CP=$(HADOOP_CONF_DIR=$HD/etc/hadoop hadoop classpath)
javac -cp "$CP" -d $R/classes $B/harness/GlobProbe.java
java -Xmx8g -cp "$R/classes:$CP" GlobProbe $R/dir 15 > $R/probe.log 2>&1 &
JP=$!
seen=""
while kill -0 $JP 2>/dev/null; do
  for s in base glob names join; do
    case " $seen " in *" $s "*) continue;; esac
    if grep -q "^HOLD $s " $R/probe.log; then sleep 2; jcmd $JP GC.class_histogram > $R/histo-$s.txt 2>&1; seen="$seen $s"; fi
  done; sleep 0.5; done
for s in base glob names join; do echo "$s total $(awk '/^Total/{print $2, $3}' $R/histo-$s.txt)"; done >> $R/probe.log
find "${R:?}/dir" -name 'stderr.STDERR.*' -delete
cat $R/mk.log $R/probe.log
