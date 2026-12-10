#!/usr/bin/env bash
# Compile B13Sample / B13Load against the jars of the read-only 5.0.9 build.
B=/mydata/jingsong-oom/a17-B13/cassandra; J=$B/build/lib/jars
H=$(cd "$(dirname "$0")" && pwd)
mkdir -p /mydata/jingsong-oom/a17-B13/cls && javac -cp "$J/*:$B/lib/*" -d /mydata/jingsong-oom/a17-B13/cls "$H/B13Load.java" "$H/B13Sample.java" && echo built
