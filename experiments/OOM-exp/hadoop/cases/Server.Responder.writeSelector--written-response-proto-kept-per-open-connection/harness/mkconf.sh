#!/bin/bash
# U31 (copied unchanged from S1) bring-up config (design §2.3: environment settings only; as B9). Usage: mkconf.sh <confdir> <host> <namedir> <datadir> <tmpdir>
# EXTRA_HDFS="k=v ..." adds hdfs-site properties (only arm I3: dfs.namenode.handler.count=2, a V6 exception of that arm).
C=$1; H=$2
cat > $C/core-site.xml <<EOC
<?xml version="1.0"?>
<configuration>
<property><name>fs.defaultFS</name><value>hdfs://$H:8020</value></property>
<property><name>hadoop.tmp.dir</name><value>$5</value></property>
</configuration>
EOC
X=""
for kv in ${EXTRA_HDFS:-}; do X="$X<property><name>${kv%%=*}</name><value>${kv#*=}</value></property>
"; done
cat > $C/hdfs-site.xml <<EOC
<?xml version="1.0"?>
<configuration>
<property><name>dfs.namenode.name.dir</name><value>$3</value></property>
<property><name>dfs.datanode.data.dir</name><value>$4</value></property>
<property><name>dfs.replication</name><value>1</value></property>
$X</configuration>
EOC
