#!/usr/bin/env bash
# V2 client wrapper (pc75). Client JVM in its own scope (isolation only).  load.sh <logname> <V2Load args...>
ROOT=/mydata/bl1-verify/V2; J=$ROOT/tree/build/lib/jars; L=$1; shift
CP="$ROOT/cls:$J/cassandra-driver-core-3.12.1-shaded.jar:$J/guava-32.0.1-jre.jar:$J/metrics-core-4.2.28.jar:$ROOT/tree/lib/*"
mkdir -p "$ROOT/client"
systemd-run --user --scope --quiet --unit="v2-client-$L-$(date +%s)" -p MemoryMax=8G -p MemorySwapMax=0 \
  java -Xmx2g -cp "$CP" -Dlogback.configurationFile=$ROOT/harness/logback-load.xml V2Load "$@" > "$ROOT/client/$L.out" 2>&1
tail -1 "$ROOT/client/$L.out"
