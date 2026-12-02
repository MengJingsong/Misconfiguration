set -x
RUN=/mydata/jingsong-cass-s4/o212-r2; P=$RUN/probe-check
mkdir -p $P/{src/org/apache/cassandra/hints,classes,out,storage}
cp $RUN/harness/TrickleProbe.java $P/src/org/apache/cassandra/hints/
cp $RUN/src/conf/cassandra.yaml $P/cassandra.yaml
printf "data_file_directories:\n    - $P/storage/data\ncommitlog_directory: $P/storage/commitlog\nhints_directory: $P/storage/hints\nsaved_caches_directory: $P/storage/saved_caches\ncdc_raw_directory: $P/storage/cdc_raw\n" >> $P/cassandra.yaml
CP="$P/classes:$RUN/src/build/classes/main:$RUN/src/build/lib/jars/*:$RUN/src/lib/*"
javac -cp "$CP" -d $P/classes $P/src/org/apache/cassandra/hints/TrickleProbe.java && echo JAVAC-OK
JOPT="-Xmx1g -Dcassandra.config=file://$P/cassandra.yaml -Dcassandra.storagedir=$P/storage $(grep -E "^--add" $RUN/src/conf/jvm11-server.options | tr "\n" " ")"
java $JOPT -cp "$CP" org.apache.cassandra.hints.TrickleProbe sw true 1024 $P/out 16 2>&1 | grep -v "^\(INFO\|DEBUG\)" | tail -20
fincore --bytes $P/out/probe-sw.db; rm -f $P/out/*
java $JOPT -cp "$CP" org.apache.cassandra.hints.TrickleProbe hints true 102400 $P/out 16 2>&1 | grep -v "^\(INFO\|DEBUG\)" | tail -20
ls -l $P/out; rm -rf $P
