# V4 common environment (sourced). Node pc89; run data under /mydata/bl1-verify/V4.
BASE=/mydata/bl1-verify/V4
HD=$BASE/dist/hadoop                 # copy of /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
HN=$BASE/harness
CB=$BASE/conf-base                   # HDFS/YARN/MR base conf (bring-up settings only)
J8=/usr/lib/jvm/java-8-openjdk-amd64
FQ=$(hostname -f)
ME=$(id -un)
export JAVA_HOME=$J8 HADOOP_HOME=$HD
export PATH=$HD/bin:$HD/sbin:$J8/bin:/usr/bin:/bin:/usr/sbin:/sbin
unset HADOOP_HEAPSIZE_MAX HADOOP_HEAPSIZE HADOOP_OPTS HADOOP_JOB_HISTORYSERVER_HEAPSIZE MAPRED_HISTORYSERVER_OPTS
now() { date +%s%3N; }
