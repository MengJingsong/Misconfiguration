#!/usr/bin/env bash
# A17 B19 node setup on pc89: run folder, distribution copy, source check, client build, measure-lib copy.
#   setup.sh   (harness already copied to /mydata/jingsong-oom/a17-B19/h; repo copies of the transport sources in h/repo-src/)
set -uo pipefail
R=/mydata/jingsong-oom/a17-B19; H=$R/h
mkdir -p $R/{runs,template,node,srcdiff}
grep -q "jingsong-a17 B19" /mydata/s4/NODE-LOCK/owner || { echo "LOCK NOT OURS"; exit 1; }
[ -d $R/dist ] || cp -a /mydata/s4/cassandra-base $R/dist
{ echo "date $(date -Is)"; uname -a; nproc; grep MemTotal /proc/meminfo; java -version 2>&1; readlink -f $(which java jcmd javac);
  md5sum $R/dist/build/apache-cassandra-5.0.9-SNAPSHOT.jar /mydata/s4/cassandra-base/build/apache-cassandra-5.0.9-SNAPSHOT.jar
  ls $R/dist/lib | grep -E "lz4|netty-all"; } > $R/srcdiff/env.txt 2>&1
for f in Compressor Envelope PreV5Handlers Message Dispatcher CBUtil Flusher PipelineConfigurator ClientResourceLimits; do
  a=$R/dist/src/java/org/apache/cassandra/transport/$f.java; b=$H/repo-src/$f.java
  if cmp -s "$a" "$b"; then echo "$f.java identical $(md5sum < "$a" | cut -c1-32)"; else echo "$f.java DIFFERS"; fi
done > $R/srcdiff/result.txt
# classes in the jar vs. classes compiled in build/classes/main (same tree)
( cd $R/dist && unzip -l build/apache-cassandra-5.0.9-SNAPSHOT.jar 'org/apache/cassandra/transport/Compressor*' | tail -n +4 | head -n -2 ) >> $R/srcdiff/result.txt
bash $H/build.sh
cat $R/srcdiff/result.txt
echo SETUP_DONE
