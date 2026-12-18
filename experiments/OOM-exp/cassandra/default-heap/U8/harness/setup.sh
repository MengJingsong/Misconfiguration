#!/usr/bin/env bash
# U8 A11 setup on pc99 (adapted from stage 2's setup.sh). Copies the built 5.0.9 distribution out of
# /mydata/s4/cassandra-base (read only, never modified), keeps a pristine conf, compiles the client and the JMX sampler
# with pc99's JDK 11 javac. No patched class (the I arm is not part of A11). The harness directory and measure-lib are
# copied to $ROOT first (rsync from the work folder).
set -euo pipefail
ROOT=/mydata/jingsong-oom/a11-U8
mkdir -p "$ROOT"/{runs,out,cls}
if [ ! -d "$ROOT/tree" ]; then
  mkdir -p "$ROOT/tree"
  for d in bin conf lib build pylib tools; do cp -a /mydata/s4/cassandra-base/$d "$ROOT/tree/"; done
fi
[ -d "$ROOT/conf-pristine" ] || cp -a "$ROOT/tree/conf" "$ROOT/conf-pristine"
J=$ROOT/tree/build/lib/jars
CP="$J/cassandra-driver-core-3.12.1-shaded.jar:$J/guava-32.0.1-jre.jar:$J/metrics-core-4.2.28.jar:$ROOT/tree/lib/*"
javac -nowarn -cp "$CP" -d "$ROOT/cls" "$ROOT/harness/U8Client.java" "$ROOT/harness/C2Sampler.java" 2>&1 | grep -v '^Note:' || true
ls -la "$ROOT/cls"
sha256sum "$ROOT"/tree/build/apache-cassandra-*.jar /mydata/s4/cassandra-base/build/apache-cassandra-*.jar
diff <(grep -v '^\s*#' /mydata/s4/cassandra-base/conf/cassandra.yaml | grep -v '^\s*$') <(grep -v '^\s*#' "$ROOT/conf-pristine/cassandra.yaml" | grep -v '^\s*$') && echo "conf-pristine yaml = base yaml"
diff /mydata/s4/cassandra-base/conf/jvm11-server.options "$ROOT/conf-pristine/jvm11-server.options" && echo "jvm11-server.options = base"
diff /mydata/s4/cassandra-base/conf/cassandra-env.sh "$ROOT/conf-pristine/cassandra-env.sh" && echo "cassandra-env.sh = base"
du -sh "$ROOT/tree"
echo setup ok
