#!/usr/bin/env bash
# Step 1 (instruments) on ms0640, 2026-11-29: the built base was already copied to $S4/src (cp -a) and md5-listed.
# JMX port, pristine yaml, test class, poller, Byteman parse check, gen.py compile check.
set -uo pipefail
S4=/mydata/jingsong-cass-s4/o70; H=$S4/harness; L=$S4/run1/build; mkdir -p $L
exec >> $L/prep.log 2>&1
run() { echo "+ [$(date -u +%FT%TZ)] $*"; "$@"; rc=$?; echo "  rc=$rc"; [ $rc -eq 0 ] || { echo "PREP-STEP-FAILED: $*"; exit 1; }; }
df -h /mydata; uname -a; java -version 2>&1; ant -version
cd $S4/src
run git describe --tags
run sed -i 's/^JMX_PORT="7199"/JMX_PORT="17199"/' conf/cassandra-env.sh
grep -n '^JMX_PORT=' conf/cassandra-env.sh
run cp conf/cassandra.yaml $S4/cassandra.yaml.pristine
run cp $H/AllocatorRefCountTest.java test/unit/org/apache/cassandra/transport/
mkdir -p $S4/poll && run javac -d $S4/poll $H/JmxPoll.java
BYTEMAN=$S4/src/build/lib/jars/byteman-4.0.20.jar; run ls -l $BYTEMAN
echo "+ Byteman TestScript parse/type check of slow.btm"
java -cp "$BYTEMAN:$S4/src/build/classes/main:$S4/src/build/lib/jars/*:$S4/src/lib/*" org.jboss.byteman.check.TestScript $H/slow.btm 2>&1 | tail -8
echo "+ python3 gen.py compile check"; python3 -c "import ast,sys; ast.parse(open('$H/gen.py').read()); print('ok')"
echo "+ yamledit dry run"; python3 -I $H/yamledit.py $S4/cassandra.yaml.pristine /tmp/o70-yaml-check.yaml $S4 64MiB 1GiB && tail -17 /tmp/o70-yaml-check.yaml && python3 -c "import yaml" 2>/dev/null && python3 -c "import yaml; d=yaml.safe_load(open('/tmp/o70-yaml-check.yaml')); print('yaml parses; per_ip=',d['native_transport_max_request_data_in_flight_per_ip'],'G=',d['native_transport_max_request_data_in_flight'],'seeds=',d['seed_provider'])"; rm -f /tmp/o70-yaml-check.yaml
df -h /mydata
echo PREP-DONE
