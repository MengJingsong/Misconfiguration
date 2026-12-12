#!/usr/bin/env bash
# Wrapper for B8Load. Compiled once into /mydata/jingsong-oom/a18-fx/C-B8/loadcls by:  load.sh --compile
J=/mydata/jingsong-oom/a18-fx/C-B8/cassandra-stock/build/lib/jars
CP="/mydata/jingsong-oom/a18-fx/C-B8/loadcls:$J/cassandra-driver-core-3.12.1-shaded.jar:$J/guava-32.0.1-jre.jar:$J/metrics-core-4.2.28.jar:/mydata/jingsong-oom/a18-fx/C-B8/cassandra-stock/lib/*"
H=$(cd "$(dirname "$0")" && pwd)
if [ "$1" = --compile ]; then mkdir -p /mydata/jingsong-oom/a18-fx/C-B8/loadcls; exec javac -cp "$CP" -d /mydata/jingsong-oom/a18-fx/C-B8/loadcls "$H/B8Load.java"; fi
exec java -Xmx2g -cp "$CP" -Dlogback.configurationFile=$H/logback-load.xml B8Load "$@"
