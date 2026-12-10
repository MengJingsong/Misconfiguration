#!/usr/bin/env bash
# U17 A17 setup on pc89 (adapted from stage 2's setup.sh). Copies the built 5.0.9 distribution out of
# /mydata/s4/cassandra-base (read only, never modified), keeps a pristine conf, compiles the JMX sampler with JDK 8
# javac (-source 8 -target 8; pc89's JDK 11 is a JRE). No patched class: the I arm is not part of A17.
# The harness directory is copied to $ROOT/harness (rsync from the work folder) first.
set -euo pipefail
ROOT=/mydata/jingsong-oom/a17-U17
J8=/usr/lib/jvm/java-8-openjdk-amd64/bin
mkdir -p "$ROOT"/{runs,out,cls}
if [ ! -d "$ROOT/tree" ]; then
  mkdir -p "$ROOT/tree"
  for d in bin conf lib build pylib tools; do cp -a /mydata/s4/cassandra-base/$d "$ROOT/tree/"; done
fi
[ -d "$ROOT/conf-pristine" ] || cp -a "$ROOT/tree/conf" "$ROOT/conf-pristine"
"$J8/javac" -source 8 -target 8 -nowarn -d "$ROOT/cls" "$ROOT/harness/C2Sampler.java" 2>&1 | grep -v 'bootstrap\|^1 warning\|^warning' || true
ls -la "$ROOT/cls"
sha256sum "$ROOT"/tree/build/apache-cassandra-*.jar "$ROOT"/tree/lib/antlr-runtime-*.jar /mydata/s4/cassandra-base/build/apache-cassandra-*.jar
diff <(grep -v '^\s*#' /mydata/s4/cassandra-base/conf/cassandra.yaml | grep -v '^\s*$') <(grep -v '^\s*#' "$ROOT/conf-pristine/cassandra.yaml" | grep -v '^\s*$') && echo "conf-pristine yaml = base yaml"
python3 -I "$ROOT/harness/u17client.py" --sizes --d 6500000
python3 -I "$ROOT/harness/u17client.py" --sizes --d 500000
du -sh "$ROOT/tree"
echo setup ok
