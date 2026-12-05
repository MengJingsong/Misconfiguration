#!/bin/bash

set -o pipefail -e
export PRELAUNCH_OUT="/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/prelaunch.out"
exec >"${PRELAUNCH_OUT}"
export PRELAUNCH_ERR="/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/prelaunch.err"
exec 2>"${PRELAUNCH_ERR}"
echo "Setting up env variables"
export JAVA_HOME=${JAVA_HOME:-"/usr/lib/jvm/java-8-openjdk-amd64"}
export HADOOP_COMMON_HOME=${HADOOP_COMMON_HOME:-"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/hadoop"}
export HADOOP_HDFS_HOME=${HADOOP_HDFS_HOME:-"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/hadoop"}
export HADOOP_CONF_DIR=${HADOOP_CONF_DIR:-"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/conf"}
export HADOOP_YARN_HOME=${HADOOP_YARN_HOME:-"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/hadoop"}
export HADOOP_HOME=${HADOOP_HOME:-"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/hadoop"}
export PATH=${PATH:-"/usr/lib/jvm/java-8-openjdk-amd64/bin:/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/hadoop/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/usr/games:/usr/local/games:/snap/bin"}
export LANG=${LANG:-"en_US.UTF-8"}
export HADOOP_TOKEN_FILE_LOCATION="/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/local/usercache/jason92/appcache/application_1796509813732_0001/container_1796509813732_0001_01_000001/container_tokens"
export CONTAINER_ID="container_1796509813732_0001_01_000001"
export NM_PORT="33247"
export NM_HOST="pc72.cloudlab.umass.edu"
export NM_HTTP_PORT="8042"
export LOCAL_DIRS="/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/local/usercache/jason92/appcache/application_1796509813732_0001"
export LOCAL_USER_DIRS="/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/local/usercache/jason92/"
export LOG_DIRS="/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001"
export USER="jason92"
export LOGNAME="jason92"
export HOME="/home/"
export PWD="/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/local/usercache/jason92/appcache/application_1796509813732_0001/container_1796509813732_0001_01_000001"
export LOCALIZATION_COUNTERS="82863,0,1,0,392"
export JVM_PID="$$"
export DISTRIBUTEDSHELLSCRIPTTIMESTAMP="1796509822853"
export DISTRIBUTEDSHELLSCRIPTLOCATION="file:/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/dshome/DistributedShell/application_1796509813732_0001/ExecScript"
export APPLICATION_WEB_PROXY_BASE="/proxy/application_1796509813732_0001"
export CLASSPATH="$CLASSPATH:./*:$HADOOP_CONF_DIR:$HADOOP_COMMON_HOME/share/hadoop/common/*:$HADOOP_COMMON_HOME/share/hadoop/common/lib/*:$HADOOP_HDFS_HOME/share/hadoop/hdfs/*:$HADOOP_HDFS_HOME/share/hadoop/hdfs/lib/*:$HADOOP_YARN_HOME/share/hadoop/yarn/*:$HADOOP_YARN_HOME/share/hadoop/yarn/lib/*:./log4j.properties"
export APP_SUBMIT_TIME_ENV="1796509822971"
export DISTRIBUTEDSHELLSCRIPTLEN="413"
export MALLOC_ARENA_MAX="4"
echo "Setting up job resources"
ln -sf -- "/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/local/usercache/jason92/appcache/application_1796509813732_0001/filecache/10/AppMaster.jar" "AppMaster.jar"
echo "Copying debugging information"
# Creating copy of launch script
cp "launch_container.sh" "/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/launch_container.sh"
chmod 640 "/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/launch_container.sh"
# Determining directory contents
echo "ls -l:" 1>"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/directory.info"
ls -l 1>>"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/directory.info"
echo "find -L . -maxdepth 5 -ls:" 1>>"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/directory.info"
find -L . -maxdepth 5 -ls 1>>"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/directory.info"
echo "broken symlinks(find -L . -maxdepth 5 -type l -ls):" 1>>"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/directory.info"
find -L . -maxdepth 5 -type l -ls 1>>"/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/directory.info"
echo "Launching container"
exec /bin/bash -c ""$JAVA_HOME/bin/java" -Xmx512m  org.apache.hadoop.yarn.applications.distributedshell.ApplicationMaster --container_type GUARANTEED --container_memory 256 --container_vcores 1 --num_containers 1 --priority 0 --appname DistributedShell --homedir file:/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/dshome 1>/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/AppMaster.stdout 2>/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/nmdisk/logs/application_1796509813732_0001/container_1796509813732_0001_01_000001/AppMaster.stderr "
