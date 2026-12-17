#!/usr/bin/env bash
# V2 setup (stage 2), run on each node (pc72 = V, pc75 = P). Copies the built 5.0.9 tree out of
# /mydata/s4/cassandra-base (read only), keeps a pristine conf, compiles the loader and the sampler.
set -euo pipefail
ROOT=/mydata/bl1-verify/V2
mkdir -p "$ROOT/cls"
[ -d "$ROOT/tree" ] || cp -a /mydata/s4/cassandra-base "$ROOT/tree"
[ -d "$ROOT/conf-pristine" ] || cp -a "$ROOT/tree/conf" "$ROOT/conf-pristine"
J=$ROOT/tree/build/lib/jars
CP="$J/cassandra-driver-core-3.12.1-shaded.jar:$J/guava-32.0.1-jre.jar:$J/metrics-core-4.2.28.jar:$ROOT/tree/lib/*"
javac -cp "$CP" -d "$ROOT/cls" "$ROOT/harness/V2Load.java" "$ROOT/harness/V2Sampler.java"
sha256sum "$ROOT"/tree/build/apache-cassandra-*.jar
echo "setup ok on $(hostname -s)"
