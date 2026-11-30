#!/bin/bash
# Cluster-tier setup (B3a with S4-A1, S4-A4, S4-A9) for order 137 on pc91: node config, uncapped build, instruments.
set -u
W=/mydata/jingsong-cass-s4/o137
OUT=$W/run1/cluster
mkdir -p $OUT
exec > >(tee -a $OUT/setup-cluster.log) 2>&1
log() { echo "[$(date -u +%FT%T.%3NZ) $(date +%s%3N)] $*"; }
run() { log "+ $*"; "$@"; local rc=$?; log "rc=$rc"; return $rc; }

cd $W/src || exit 1
# stock build: B3a "ant jar stress-build build-test" (base already built; incremental)
run ant jar stress-build build-test </dev/null > $OUT/build-stock.log 2>&1; tail -2 $OUT/build-stock.log
grep -q "BUILD SUCCESSFUL" $OUT/build-stock.log || { log "stock build FAILED"; exit 1; }

# node configuration in the stock copy (copied to the uncapped copy by rsync below)
Y=conf/cassandra.yaml
cp -n $Y $W/harness/cassandra.yaml.orig
cp $W/harness/cassandra.yaml.orig $Y   # restart from the shipped yaml (S4-A9 restart)
run sed -i 's/^storage_port: 7000$/storage_port: 17000/; s/^native_transport_port: 9042$/native_transport_port: 19042/; s/- seeds: "127.0.0.1:7000"/- seeds: "127.0.0.1:17000"/' $Y   # S4-A9 seed
cat >> $Y <<EOF

# --- order 137 stage-4 (B3a) ---
data_file_directories:
    - $W/data/d
commitlog_directory: $W/data/cl
hints_directory: $W/data/h
saved_caches_directory: $W/data/sc
cdc_raw_directory: $W/data/cdc
EOF
diff $W/harness/cassandra.yaml.orig $Y

# uncapped control build
run rsync -a --delete $W/src/ $W/src-uncapped/
F=src/java/org/apache/cassandra/metrics/Sampler.java
sed -n 103p $W/src-uncapped/$F
run sed -i '103s/\.withQueueLimit(1000)/.withQueueLimit(Integer.MAX_VALUE)/' $W/src-uncapped/$F
sed -n 99,105p $W/src-uncapped/$F
diff $W/src/$F $W/src-uncapped/$F
cd $W/src-uncapped && run ant jar </dev/null > $OUT/build-uncapped.log 2>&1; tail -2 $OUT/build-uncapped.log
grep -q "BUILD SUCCESSFUL" $OUT/build-uncapped.log || { log "uncapped build FAILED"; exit 1; }
# check the installed constant in each build's Sampler.class
for B in src src-uncapped; do
  log "javap $B"; javap -c -p -cp $W/$B/build/classes/main org.apache.cassandra.metrics.Sampler | grep -n -B2 -A2 withQueueLimit
done
ls -la $W/src/build/*.jar $W/src-uncapped/build/*.jar

# instruments
BM=$W/src/build/lib/jars/byteman-4.0.20.jar
run javac -d $W/harness $W/harness/Poll137.java
log "Byteman rule check"
java -cp "$BM:$W/src/build/classes/main:$W/src/build/lib/jars/*" org.jboss.byteman.check.TestScript $W/harness/slow-sampler.btm 2>&1 | tail -5
md5sum $W/harness/*
log "setup done"
