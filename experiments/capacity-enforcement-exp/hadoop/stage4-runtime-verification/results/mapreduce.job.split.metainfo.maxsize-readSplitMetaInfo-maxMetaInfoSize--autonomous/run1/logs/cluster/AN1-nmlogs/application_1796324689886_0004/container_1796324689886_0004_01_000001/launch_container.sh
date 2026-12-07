#!/bin/bash

set -o pipefail -e
export PRELAUNCH_OUT="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/prelaunch.out"
exec >"${PRELAUNCH_OUT}"
export PRELAUNCH_ERR="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/prelaunch.err"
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
export HADOOP_TOKEN_FILE_LOCATION="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0004/container_1796324689886_0004_01_000001/container_tokens"
export CONTAINER_ID="container_1796324689886_0004_01_000001"
export NM_PORT="45825"
export NM_HOST="pc72.cloudlab.umass.edu"
export NM_HTTP_PORT="8042"
export LOCAL_DIRS="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0004"
export LOCAL_USER_DIRS="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/"
export LOG_DIRS="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001"
export USER="jason92"
export LOGNAME="jason92"
export HOME="/home/"
export PWD="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0004/container_1796324689886_0004_01_000001"
export LOCALIZATION_COUNTERS="12815046,0,4,0,411"
export JVM_PID="$$"
export NM_AUX_SERVICE_mapreduce_shuffle="AAA0+gAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
export APPLICATION_WEB_PROXY_BASE="/proxy/application_1796324689886_0004"
export SHELL="/bin/bash"
export HADOOP_MAPRED_HOME="/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/hadoop"
export CLASSPATH="$PWD:$HADOOP_CONF_DIR:$HADOOP_COMMON_HOME/share/hadoop/common/*:$HADOOP_COMMON_HOME/share/hadoop/common/lib/*:$HADOOP_HDFS_HOME/share/hadoop/hdfs/*:$HADOOP_HDFS_HOME/share/hadoop/hdfs/lib/*:$HADOOP_YARN_HOME/share/hadoop/yarn/*:$HADOOP_YARN_HOME/share/hadoop/yarn/lib/*:$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/*:$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/lib/*:job.jar/*:job.jar/classes/:job.jar/lib/*:$PWD/*"
export APP_SUBMIT_TIME_ENV="1796324825181"
export LD_LIBRARY_PATH="$PWD:$HADOOP_COMMON_HOME/lib/native"
export MALLOC_ARENA_MAX="4"
echo "Setting up job resources"
ln -sf -- "/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0004/filecache/11/job.jar" "job.jar"
mkdir -p jobSubmitDir
ln -sf -- "/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0004/filecache/10/job.splitmetainfo" "jobSubmitDir/job.splitmetainfo"
mkdir -p jobSubmitDir
ln -sf -- "/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0004/filecache/12/job.split" "jobSubmitDir/job.split"
ln -sf -- "/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-local/usercache/jason92/appcache/application_1796324689886_0004/filecache/13/job.xml" "job.xml"
echo "Copying debugging information"
# Creating copy of launch script
cp "launch_container.sh" "/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/launch_container.sh"
chmod 640 "/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/launch_container.sh"
# Determining directory contents
echo "ls -l:" 1>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/directory.info"
ls -l 1>>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/directory.info"
echo "find -L . -maxdepth 5 -ls:" 1>>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/directory.info"
find -L . -maxdepth 5 -ls 1>>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/directory.info"
echo "broken symlinks(find -L . -maxdepth 5 -type l -ls):" 1>>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/directory.info"
find -L . -maxdepth 5 -type l -ls 1>>"/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/directory.info"
echo "Launching container"
exec /bin/bash -c "$JAVA_HOME/bin/java -Djava.io.tmpdir=$PWD/tmp -Dlog4j.configuration=container-log4j.properties -Dyarn.app.container.log.dir=/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001 -Dyarn.app.container.log.filesize=0 -Dhadoop.root.logger=INFO,CLA -Dhadoop.root.logfile=syslog  -Xmx2048m -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/gc.log  org.apache.hadoop.mapreduce.v2.app.MRAppMaster 1>/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/stdout 2>/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/nm-logs/application_1796324689886_0004/container_1796324689886_0004_01_000001/stderr "
