#!/bin/bash

set -o pipefail -e
export PRELAUNCH_OUT="/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/prelaunch.out"
exec >"${PRELAUNCH_OUT}"
export PRELAUNCH_ERR="/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/prelaunch.err"
exec 2>"${PRELAUNCH_ERR}"
echo "Setting up env variables"
export JAVA_HOME=${JAVA_HOME:-"/usr/lib/jvm/java-8-openjdk-amd64"}
export HADOOP_COMMON_HOME=${HADOOP_COMMON_HOME:-"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/hadoop"}
export HADOOP_HDFS_HOME=${HADOOP_HDFS_HOME:-"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/hadoop"}
export HADOOP_CONF_DIR=${HADOOP_CONF_DIR:-"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/conf"}
export HADOOP_YARN_HOME=${HADOOP_YARN_HOME:-"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/hadoop"}
export HADOOP_HOME=${HADOOP_HOME:-"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/hadoop"}
export PATH=${PATH:-"/usr/lib/jvm/java-8-openjdk-amd64/bin:/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/hadoop/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/usr/games:/usr/local/games:/snap/bin"}
export LANG=${LANG:-"en_US.UTF-8"}
export HADOOP_TOKEN_FILE_LOCATION="/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-local/usercache/jason92/appcache/application_1795645444035_0001/container_1795645444035_0001_01_000003/container_tokens"
export CONTAINER_ID="container_1795645444035_0001_01_000003"
export NM_PORT="38683"
export NM_HOST="pc91.cloudlab.umass.edu"
export NM_HTTP_PORT="8042"
export LOCAL_DIRS="/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-local/usercache/jason92/appcache/application_1795645444035_0001"
export LOCAL_USER_DIRS="/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-local/usercache/jason92/"
export LOG_DIRS="/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003"
export USER="jason92"
export LOGNAME="jason92"
export HOME="/home/"
export PWD="/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-local/usercache/jason92/appcache/application_1795645444035_0001/container_1795645444035_0001_01_000003"
export LOCALIZATION_COUNTERS="0,276584,0,2,2"
export JVM_PID="$$"
export NM_AUX_SERVICE_mapreduce_shuffle="AAA0+gAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
export STDOUT_LOGFILE_ENV="/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/stdout"
export SHELL="/bin/bash"
export HADOOP_ROOT_LOGGER="INFO,console"
export HADOOP_MAPRED_HOME="/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/hadoop"
export CLASSPATH="$PWD:$HADOOP_CONF_DIR:$HADOOP_COMMON_HOME/share/hadoop/common/*:$HADOOP_COMMON_HOME/share/hadoop/common/lib/*:$HADOOP_HDFS_HOME/share/hadoop/hdfs/*:$HADOOP_HDFS_HOME/share/hadoop/hdfs/lib/*:$HADOOP_YARN_HOME/share/hadoop/yarn/*:$HADOOP_YARN_HOME/share/hadoop/yarn/lib/*:$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/*:$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/lib/*:job.jar/*:job.jar/classes/:job.jar/lib/*:$PWD/*"
export LD_LIBRARY_PATH="$PWD:$HADOOP_COMMON_HOME/lib/native"
export STDERR_LOGFILE_ENV="/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/stderr"
export HADOOP_CLIENT_OPTS=""
export MALLOC_ARENA_MAX="4"
echo "Setting up job resources"
ln -sf -- "/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-local/usercache/jason92/appcache/application_1795645444035_0001/filecache/11/job.jar" "job.jar"
ln -sf -- "/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-local/usercache/jason92/appcache/application_1795645444035_0001/filecache/13/job.xml" "job.xml"
echo "Copying debugging information"
# Creating copy of launch script
cp "launch_container.sh" "/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/launch_container.sh"
chmod 640 "/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/launch_container.sh"
# Determining directory contents
echo "ls -l:" 1>"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/directory.info"
ls -l 1>>"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/directory.info"
echo "find -L . -maxdepth 5 -ls:" 1>>"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/directory.info"
find -L . -maxdepth 5 -ls 1>>"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/directory.info"
echo "broken symlinks(find -L . -maxdepth 5 -type l -ls):" 1>>"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/directory.info"
find -L . -maxdepth 5 -type l -ls 1>>"/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/directory.info"
echo "Launching container"
exec /bin/bash -c "$JAVA_HOME/bin/java -Djava.net.preferIPv4Stack=true -Dhadoop.metrics.log.level=WARN  -Xmx1024m -XX:+UseParallelGC -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/gc.log  -Djava.io.tmpdir=$PWD/tmp -Dlog4j.configuration=container-log4j.properties -Dyarn.app.container.log.dir=/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003 -Dyarn.app.container.log.filesize=0 -Dhadoop.root.logger=INFO,CLA -Dhadoop.root.logfile=syslog -Dyarn.app.mapreduce.shuffle.logger=INFO,shuffleCLA -Dyarn.app.mapreduce.shuffle.logfile=syslog.shuffle -Dyarn.app.mapreduce.shuffle.log.filesize=0 -Dyarn.app.mapreduce.shuffle.log.backups=0 org.apache.hadoop.mapred.YarnChild 198.22.255.102 43757 attempt_1795645444035_0001_r_000000_0 3 1>/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/stdout 2>/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/nm-logs/application_1795645444035_0001/container_1795645444035_0001_01_000003/stderr "
