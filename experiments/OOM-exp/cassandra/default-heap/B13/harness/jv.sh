#!/usr/bin/env bash
# Wrapper for B13Sample / B13Load (classes in /mydata/jingsong-oom/a17-B13/cls). Pinned to cores 6-7.
B=/mydata/jingsong-oom/a17-B13/cassandra; J=$B/build/lib/jars
CP="/mydata/jingsong-oom/a17-B13/cls:$J/*:$B/lib/*"
H=$(cd "$(dirname "$0")" && pwd)
case "$1" in
  sample) shift; exec taskset -c 6-7 java -Xmx256m -cp "$CP" B13Sample "$@" ;;
  load) shift; exec taskset -c 6-7 java -Xmx1g -cp "$CP" -Dlogback.configurationFile=$H/logback-quiet.xml B13Load "$@" ;;
esac
