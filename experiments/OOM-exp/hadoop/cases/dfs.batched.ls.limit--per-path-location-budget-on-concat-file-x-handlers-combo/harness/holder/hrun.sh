#!/bin/bash
# S1 amendment A4 (post-verdict holder diagnostic) - one run on pc85. Env:
#   RUN HEAP(2g|4g|def) STEPS(step file) [EXTRA_HDFS("k=v ..." hdfs-site) EXTRA_CORE("k=v ..." core-site) DEBUGIPC(1)]
# Fresh distribution copy + the golden name directory (copied); DataNode on <golden>/data; NameNode in a transient scope
# with swap 0 (as S1 run.sh). Stock settings except the bring-up ones and the EXTRA_* of a variation run.
# DEBUGIPC=1 sets log4j.logger.org.apache.hadoop.ipc.Server=DEBUG (handler per call, "Wrote partial" = response handed to
# the Responder's write selector). The HolderClient is driven by the step file, one step per line:
#   C <client command>      (open/batch/gbl/small/close, see HolderClient.java); waits until done
#   H <tag>                 full-GC class histogram (jcmd GC.class_histogram) -> histo-<tag>.txt + one summary line
#   D <tag>                 jmap -dump:live -> analysed by hprof-paths.py -> paths-<tag>.txt, then deleted (size, sha256)
#   T <tag>                 thread dump
#   S <seconds>             sleep
# The steps stop after the first C step that leaves an OutOfMemoryError in the NameNode .log/.out.
set -u
RUN=${RUN:?}; HEAP=${HEAP:?}; STEPS=${STEPS:?}; DEBUGIPC=${DEBUGIPC:-1}
export EXTRA_HDFS=${EXTRA_HDFS:-}; EXTRA_CORE=${EXTRA_CORE:-}
BASE=/mydata/jingsong-oom/S1-holder; HN=$BASE/harness; HH=$HN/holder; G=$BASE/golden
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,cmd}
cp -a $BASE/dist-base $R/hadoop
cp -a $G/name $R/name
HD=$R/hadoop
cp -r $HD/etc/hadoop/. $R/conf/
bash $HN/mkconf.sh $R/conf $H $R/name $G/data $R/tmp
if [ -n "$EXTRA_CORE" ]; then
  X=""; for kv in $EXTRA_CORE; do X="$X<property><name>${kv%%=*}</name><value>${kv#*=}</value></property>"; done
  sed -i "s#</configuration>#$X</configuration>#" $R/conf/core-site.xml
fi
[ "$DEBUGIPC" = 1 ] && echo "log4j.logger.org.apache.hadoop.ipc.Server=DEBUG" >> $R/conf/log4j.properties
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
unset HADOOP_HEAPSIZE_MAX HADOOP_HEAPSIZE HADOOP_OPTS HDFS_NAMENODE_OPTS
ulimit -n 65536
log() { echo "$(date +%s.%N | cut -c1-14) $(date +%T) $*" | tee -a $R/run.log; }
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN HEAP=$HEAP STEPS=$STEPS EXTRA_HDFS=$EXTRA_HDFS EXTRA_CORE=$EXTRA_CORE DEBUGIPC=$DEBUGIPC"
cp $STEPS $R/steps.txt
INSTR="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"
$SCOPE HDFS_NAMENODE_OPTS="$INSTR" $HD/bin/hdfs --daemon start namenode
sleep 3; PID=$(cat $R/pids/hadoop-*-namenode.pid)
HADOOP_HEAPSIZE_MAX=2g hdfs --daemon start datanode
timeout 900 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
log "victim pid $PID; $(tail -1 $R/safemode.log)"
NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log); NNOUT=${NNLOG%.log}.out
jinfo -flag MaxHeapSize $PID > $R/vmflags.txt 2>&1
for k in ipc.server.max.connections ipc.client.idlethreshold ipc.client.connection.maxidletime ipc.server.purge.interval \
  ipc.client.kill.max dfs.namenode.handler.count ipc.server.read.threadpool.size dfs.ls.limit dfs.batched.ls.limit \
  ipc.server.max.response.size; do echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt
CP=$HN:$HH:$(hadoop classpath)
java -Xmx2g -cp $CP HolderClient --host $H --port 8020 --cmd-dir $R/cmd > $R/client.jsonl 2> $R/client.err &
CPID=$!
sleep 20
N=0
summ() { # one line per histogram: count of the classes that tell the trees apart
  local f=$1
  awk 'function p(k,v){printf "%s=%s ", k, v}
       $4=="org.apache.hadoop.hdfs.protocol.proto.HdfsProtos$LocatedBlockProto"{p("LBP",$2)}
       $4=="org.apache.hadoop.hdfs.protocol.LocatedBlock"{p("LB",$2)}
       $4=="org.apache.hadoop.hdfs.protocol.proto.ClientNamenodeProtocolProtos$GetBatchedListingResponseProto"{p("GBLResp",$2)}
       $4=="org.apache.hadoop.hdfs.protocol.proto.ClientNamenodeProtocolProtos$GetBlockLocationsResponseProto"{p("GBlkLocResp",$2)}
       $4=="org.apache.hadoop.ipc.Server$RpcCall"{p("RpcCall",$2)}
       $4=="org.apache.hadoop.ipc.Server$Connection"{p("Connection",$2)}
       $4=="sun.nio.ch.SelectionKeyImpl"{p("SelKey",$2)}
       $1=="Total"{p("liveMB", sprintf("%.1f",$3/1048576))}' $f
}
histo() { timeout 600 jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1; log "H $1: $(summ $R/histo-$1.txt)"; }
while read -r op rest; do
  [ -z "$op" ] && continue; case "$op" in \#*) continue;; esac
  [ -e /proc/$PID ] || { log "NameNode gone, stopping steps"; break; }
  case $op in
    C) echo "$rest" > $R/cmd/cmd-$N.tmp; mv $R/cmd/cmd-$N.tmp $R/cmd/cmd-$N
       while [ ! -e $R/cmd/done-$N ] && kill -0 $CPID 2>/dev/null && [ -e /proc/$PID ]; do sleep 0.2; done
       log "C $rest -> $(grep "\"n\":$N," $R/client.jsonl | cut -c1-330)"; N=$((N+1))
       grep -q OutOfMemoryError $NNLOG $NNOUT 2>/dev/null && { log "OutOfMemoryError in the NameNode log/.out: steps stop"; break; };;
    H) histo $rest;;
    T) timeout 60 jcmd $PID Thread.print > $R/threads-$rest.txt 2>&1; log "T $rest";;
    S) sleep $rest;;
    D) f=$R/$rest.hprof; t0=$(date +%s); timeout 900 jmap -dump:live,format=b,file=$f $PID > $R/jmap-$rest.log 2>&1
       log "D $rest: $(tail -1 $R/jmap-$rest.log) size $(stat -c %s $f) in $(( $(date +%s) - t0 )) s"
       t0=$(date +%s); python3 -I $HH/hprof-paths.py $f > $R/paths-$rest.txt 2>&1
       log "D $rest analysed in $(( $(date +%s) - t0 )) s: $(grep -m1 '^SUMMARY' $R/paths-$rest.txt)"
       echo "$RUN $rest.hprof size $(stat -c %s $f) sha256 $(sha256sum $f | cut -c1-16) deleted $(date '+%F %T')" >> $BASE/deleted-dumps.txt
       rm -f "$f";;
  esac
done < $STEPS
grep -q OutOfMemoryError $NNLOG $NNOUT 2>/dev/null && log "OOM seen: $(grep -m1 -h OutOfMemoryError $NNOUT $NNLOG | cut -c1-200)"
[ -e /proc/$PID ] && { timeout 60 jcmd $PID Thread.print > $R/threads-end.txt 2>&1; histo end; }
echo exit > $R/cmd/cmd-$N; sleep 2; kill $CPID 2>/dev/null
hdfs --daemon stop datanode; [ -e /proc/$PID ] && hdfs --daemon stop namenode
sleep 3
for p in $(ps -u $(id -un) -o pid=,args= | grep -F "$R/" | grep -v -E 'hrun\.sh|grep' | awk '{print $1}'); do kill -9 $p 2>/dev/null; done
# the IPC debug lines that matter (handler per call, partial writes, connection open/close)
grep -E 'for RpcKind|Wrote partial|Wrote [0-9]+ bytes|responding to .*Wrote|disconnecting client|Exiting with status|OutOfMemoryError|Out of Memory in server select|connection aborted' $NNLOG \
  | grep -v -E 'getServiceStatus|sendHeartbeat|blockReport|blockReceivedAndDeleted|versionRequest|registerDatanode|cacheReport|getTransactionID|getFileInfo.*safemode' \
  | cut -c1-260 > $R/ipc-debug.txt
rm -rf "${R:?}"/hadoop "${R:?}"/name "${R:?}"/tmp
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[H]olderClient' | grep -c .)"
