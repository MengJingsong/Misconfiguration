#!/bin/bash

set -o pipefail -e
export PRELAUNCH_OUT="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/prelaunch.out"
exec >"${PRELAUNCH_OUT}"
export PRELAUNCH_ERR="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/prelaunch.err"
exec 2>"${PRELAUNCH_ERR}"
echo "Setting up env variables"
export JAVA_HOME=${JAVA_HOME:-"/usr/lib/jvm/java-8-openjdk-amd64"}
export HADOOP_COMMON_HOME=${HADOOP_COMMON_HOME:-"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/hadoop"}
export HADOOP_HDFS_HOME=${HADOOP_HDFS_HOME:-"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/hadoop"}
export HADOOP_CONF_DIR=${HADOOP_CONF_DIR:-"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/conf"}
export HADOOP_YARN_HOME=${HADOOP_YARN_HOME:-"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/hadoop"}
export HADOOP_HOME=${HADOOP_HOME:-"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/hadoop"}
export PATH=${PATH:-"/usr/lib/jvm/java-8-openjdk-amd64/bin:/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/hadoop/bin:/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/hadoop/sbin:/usr/bin:/bin"}
export LANG=${LANG:-"en_US.UTF-8"}
export HADOOP_TOKEN_FILE_LOCATION="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0001/container_1796324689886_0001_01_000002/container_tokens"
export CONTAINER_ID="container_1796324689886_0001_01_000002"
export NM_PORT="45825"
export NM_HOST="pc72.cloudlab.umass.edu"
export NM_HTTP_PORT="8042"
export LOCAL_DIRS="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0001"
export LOCAL_USER_DIRS="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/"
export LOG_DIRS="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002"
export USER="jason92"
export LOGNAME="jason92"
export HOME="/home/"
export PWD="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0001/container_1796324689886_0001_01_000002"
export LOCALIZATION_COUNTERS="0,1932017,0,2,6"
export JVM_PID="$$"
export NM_AUX_SERVICE_mapreduce_shuffle="AAA0+gAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
export STDOUT_LOGFILE_ENV="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/stdout"
export SHELL="/bin/bash"
export HADOOP_ROOT_LOGGER="INFO,console"
export HADOOP_MAPRED_HOME="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/hadoop"
export CLASSPATH="$PWD:$HADOOP_CONF_DIR:$HADOOP_COMMON_HOME/share/hadoop/common/*:$HADOOP_COMMON_HOME/share/hadoop/common/lib/*:$HADOOP_HDFS_HOME/share/hadoop/hdfs/*:$HADOOP_HDFS_HOME/share/hadoop/hdfs/lib/*:$HADOOP_YARN_HOME/share/hadoop/yarn/*:$HADOOP_YARN_HOME/share/hadoop/yarn/lib/*:$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/*:$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/lib/*:job.jar/*:job.jar/classes/:job.jar/lib/*:$PWD/*"
export LD_LIBRARY_PATH="$PWD:$HADOOP_COMMON_HOME/lib/native"
export STDERR_LOGFILE_ENV="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/stderr"
export HADOOP_CLIENT_OPTS=""
export MALLOC_ARENA_MAX="4"
echo "Setting up job resources"
ln -sf -- "/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0001/filecache/11/job.jar" "job.jar"
ln -sf -- "/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0001/filecache/13/job.xml" "job.xml"
echo "Copying debugging information"
# Creating copy of launch script
cp "launch_container.sh" "/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/launch_container.sh"
chmod 640 "/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/launch_container.sh"
# Determining directory contents
echo "ls -l:" 1>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/directory.info"
ls -l 1>>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/directory.info"
echo "find -L . -maxdepth 5 -ls:" 1>>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/directory.info"
find -L . -maxdepth 5 -ls 1>>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/directory.info"
echo "broken symlinks(find -L . -maxdepth 5 -type l -ls):" 1>>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/directory.info"
find -L . -maxdepth 5 -type l -ls 1>>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/directory.info"
echo "Launching container"
exec /bin/bash -c "$JAVA_HOME/bin/java -Djava.net.preferIPv4Stack=true -Dhadoop.metrics.log.level=WARN   -Xmx820m  -Djava.io.tmpdir=$PWD/tmp -Dlog4j.configuration=container-log4j.properties -Dyarn.app.container.log.dir=/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002 -Dyarn.app.container.log.filesize=0 -Dhadoop.root.logger=INFO,CLA -Dhadoop.root.logfile=syslog org.apache.hadoop.mapred.YarnChild 198.22.255.83 33919 attempt_1796324689886_0001_m_000000_0 2 1>/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/stdout 2>/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0001/container_1796324689886_0001_01_000002/stderr "
