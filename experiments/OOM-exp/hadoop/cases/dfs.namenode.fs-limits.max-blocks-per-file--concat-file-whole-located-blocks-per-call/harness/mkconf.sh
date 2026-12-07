#!/bin/bash
# B9 bring-up config (design §2.3: environment settings only). Usage: mkconf.sh <confdir> <host> <namedir> <datadir> <tmpdir>
C=$1; H=$2
cat > $C/core-site.xml <<EOC
<?xml version="1.0"?>
<configuration>
<property><name>fs.defaultFS</name><value>hdfs://$H:8020</value></property>
<property><name>hadoop.tmp.dir</name><value>$5</value></property>
</configuration>
EOC
cat > $C/hdfs-site.xml <<EOC
<?xml version="1.0"?>
<configuration>
<property><name>dfs.namenode.name.dir</name><value>$3</value></property>
<property><name>dfs.datanode.data.dir</name><value>$4</value></property>
<property><name>dfs.replication</name><value>1</value></property>
</configuration>
EOC
