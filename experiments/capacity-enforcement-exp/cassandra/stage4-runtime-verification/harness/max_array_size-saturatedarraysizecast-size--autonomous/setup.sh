#!/bin/bash
# o172 setup (B2a + B3a, with S4-A1(a)(b)): run on the node. Logs every command.
set -euo pipefail
export S4=/mydata/jingsong-cass-s4/o172
BASE=/mydata/s4/cassandra-base
mkdir -p $S4/logs
exec > >(tee -a $S4/logs/setup.log) 2>&1
set -x
date; hostname -f; uname -m; uname -r
df -hT $S4; free -g
java -version; ant -version
[ -e $S4/cass-stock ] || cp -a $BASE $S4/cass-stock
[ -e $S4/cass-patched ] || cp -a $BASE $S4/cass-patched
# instrumentation patch (patched copy only), verbatim B2a
sed -i 's/static final int MAX_ARRAY_SIZE = Integer.MAX_VALUE - 8;/static final int MAX_ARRAY_SIZE = Integer.getInteger("o172.dob.max_array_size", Integer.MAX_VALUE - 8);/' \
    $S4/cass-patched/src/java/org/apache/cassandra/io/util/DataOutputBuffer.java
grep -n 'MAX_ARRAY_SIZE =' $S4/cass-patched/src/java/org/apache/cassandra/io/util/DataOutputBuffer.java | grep getInteger
grep -n 'MAX_ARRAY_SIZE =' $S4/cass-stock/src/java/org/apache/cassandra/io/util/DataOutputBuffer.java
(cd $S4/cass-stock && ant jar </dev/null) 2>&1 | tail -15
(cd $S4/cass-patched && ant jar </dev/null) 2>&1 | tail -15
# the patched class and jar must hold the getInteger call; the stock ones must not
for B in stock patched; do
  C=$S4/cass-$B
  ls -l --time-style=full-iso $C/build/classes/main/org/apache/cassandra/io/util/DataOutputBuffer.class $C/build/apache-cassandra-5.0.9-SNAPSHOT.jar
  echo "$B classes getInteger refs: $(javap -c -p -cp $C/build/classes/main org.apache.cassandra.io.util.DataOutputBuffer | grep -c 'Integer.getInteger' || true)"
  echo "$B jar getInteger refs: $(javap -c -p -cp $C/build/apache-cassandra-5.0.9-SNAPSHOT.jar org.apache.cassandra.io.util.DataOutputBuffer | grep -c 'Integer.getInteger' || true)"
done
# harness compile (B2a), outside both trees
mkdir -p $S4/harness/src/org/apache/cassandra/io/util $S4/client
cp $S4/h/DobCapProbe.java $S4/harness/src/org/apache/cassandra/io/util/DobCapProbe.java
cp $S4/h/o172.py $S4/h/JfrDob.java $S4/client/
for B in stock patched; do
  C=$S4/cass-$B; mkdir -p $S4/harness/out-$B
  javac -cp "$C/build/classes/main:$C/lib/*:$C/build/lib/jars/*" -d $S4/harness/out-$B \
        $S4/harness/src/org/apache/cassandra/io/util/DobCapProbe.java
done
ls -R $S4/harness/out-stock | head
# cluster config (B3a), same edits in both copies
for B in stock patched; do C=$S4/cass-$B
  cat >> $C/conf/cassandra.yaml <<EOF
data_file_directories:
    - $S4/node/data
commitlog_directory: $S4/node/commitlog
hints_directory: $S4/node/hints
saved_caches_directory: $S4/node/saved_caches
cdc_raw_directory: $S4/node/cdc_raw
native_transport_timeout: 600s
EOF
  sed -i -e 's/^storage_port: 7000/storage_port: 17000/' \
         -e 's/^native_transport_port: 9042/native_transport_port: 19042/' \
         -e 's/- seeds: "127.0.0.1:7000"/- seeds: "127.0.0.1:17000"/' \
         -e 's/^read_request_timeout: 5000ms/read_request_timeout: 600000ms/' $C/conf/cassandra.yaml
  sed -i 's/^JMX_PORT="7199"/JMX_PORT="17199"/' $C/conf/cassandra-env.sh
  grep -nE '^(storage_port|native_transport_port|read_request_timeout|native_transport_timeout|commitlog_directory)|seeds:' $C/conf/cassandra.yaml
  grep -n '^JMX_PORT' $C/conf/cassandra-env.sh
done
mkdir -p $S4/node/{data,commitlog,hints,saved_caches,cdc_raw,logs}
ss -ltn | grep -E ':(17000|19042|17199|9091)\b' && echo "PORT IN USE: pick others" || echo ports free
df -hT $S4; du -sh $S4/cass-stock $S4/cass-patched
echo SETUP_DONE
