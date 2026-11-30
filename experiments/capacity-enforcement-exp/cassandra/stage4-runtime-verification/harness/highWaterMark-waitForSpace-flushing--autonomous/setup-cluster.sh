#!/bin/bash
# B3a setup for order 180 on pc82: patch the local copy, build, make n1/n2, write their configs.
set -u
WORK=/mydata/jingsong-cass-s4/o180
LOG=$WORK/logs/cluster; mkdir -p $LOG
exec > >(tee -a $LOG/setup-cluster.log) 2>&1
set -x
date
cd $WORK/src || exit 1
rm -f test/unit/org/apache/cassandra/net/S4WaterMarkCapTest.java
python3 $WORK/harness/patch-b3a.py $WORK/src || exit 1
grep -n "s4" src/java/org/apache/cassandra/net/AsyncStreamingOutputPlus.java src/java/org/apache/cassandra/net/AsyncChannelOutputPlus.java
ant jar </dev/null > $LOG/ant-jar.log 2>&1; rc=$?; tail -3 $LOG/ant-jar.log; [ $rc -eq 0 ] || exit 1
# confirm the patched classes are in the jar actually used by bin/cassandra
ls -la build/*.jar
unzip -p build/apache-cassandra-5.0.9-SNAPSHOT.jar org/apache/cassandra/net/AsyncStreamingOutputPlus.class | strings | grep -c "s4.stream.highWaterMark" || exit 1
mkdir -p $WORK/hx && javac -d $WORK/hx $WORK/harness/S4JmxSampler.java || exit 1
for i in 1 2; do
  rsync -a --delete --exclude build/test --exclude test $WORK/src/ $WORK/n$i/ || exit 1
  python3 - "$WORK/n$i" "$i" <<'PY'
import sys, re
d, i = sys.argv[1], sys.argv[2]
p = d + '/conf/cassandra.yaml'; s = open(p).read()
for k in ['cluster_name', 'num_tokens', 'listen_address', 'rpc_address', 'auto_snapshot']:
    s, n = re.subn(r'(?m)^%s:.*\n' % k, '', s); assert n == 1, k
s, n = re.subn(r'(?m)^(\s*- seeds:).*$', r'\1 "127.0.0.1:7000"', s); assert n == 1
s += f"""
# --- stage-4 order 180 (B3a) ---
cluster_name: 's4'
num_tokens: 16
listen_address: 127.0.0.{i}
rpc_address: 127.0.0.{i}
data_file_directories:
    - {d}/data/data
commitlog_directory: {d}/data/commitlog
hints_directory: {d}/data/hints
saved_caches_directory: {d}/data/saved_caches
cdc_raw_directory: {d}/data/cdc_raw
stream_entire_sstables: false
stream_throughput_outbound: 24MiB/s
phi_convict_threshold: 12
auto_snapshot: false
"""
open(p, 'w').write(s)
e = d + '/conf/cassandra-env.sh'; t = open(e).read()
t, n = re.subn(r'(?m)^JMX_PORT="7199"', 'JMX_PORT="%s"' % ('7199' if i == '1' else '7299'), t); assert n == 1
open(e, 'w').write(t)
PY
  grep -nE "^JMX_PORT" $WORK/n$i/conf/cassandra-env.sh; tail -16 $WORK/n$i/conf/cassandra.yaml
done
du -sh $WORK/n1 $WORK/n2; df -h /mydata
date
