# B40 harness notes (stage 1, 2026-12-11; implementation help, not part of the frozen design)

Everything here is a sketch: nothing was compiled or run at stage 1. Stage 2 checks each piece in R0 before any
counted run (design §2.5). Mac only: loopback, no DataNode, no native binaries, no Maven needed.

## Files
- `harness/AclFlood.java` - raw-socket attacker (shapes A / U / CA, `--pattern sorted|alternate`, `--conns`, `--calls`,
  `--gap`, `--after-oom`, `--duration`, `--stagger`, `--frame-max` (default 134217728), `--n`, `--method`, `--user`, `--path`).
- `harness/StockAcl.java` - stock-client reachability (R0(a)), `-Xmx3g`.
- `harness/NnProbe.java` - U4's victim probe (user `victim`).
- `harness/hprof-histo.py` - streaming HPROF histogram (run with `python3 -I`); validate on the R0 dump first.
- `harness/i1/oc127-i1.diff` - I1 pre-decode guard for `ProtobufRpcEngine2.java`.
- `scripts/arith.py`, `scripts/bands.py` - the §2.1/§2.4 numbers.

## Build (on the Mac)
    export HADOOP_HOME=<built 3.4.2 distribution>; export PATH=$HADOOP_HOME/bin:$PATH
    CP="$(hadoop classpath)"
    mkdir -p build && javac -d build -cp "$CP" harness/AclFlood.java harness/StockAcl.java harness/NnProbe.java

I1 overlay (NameNode only):

    cp ~/yang-oom/src/hadoop-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/ProtobufRpcEngine2.java i1/
    (cd i1 && patch -p0 ProtobufRpcEngine2.java < ../harness/i1/oc127-i1.diff)   # or patch -p1 from the source root copy
    mkdir -p i1/classes && javac -d i1/classes -cp "$CP" i1/ProtobufRpcEngine2.java
    (cd i1/classes && jar cf ../oc127-i1.jar org/apache/hadoop/ipc/ProtobufRpcEngine2*.class)
    shasum -a 256 i1/oc127-i1.jar
    unzip -p $HADOOP_HOME/share/hadoop/common/hadoop-common-3.4.2.jar META-INF/MANIFEST.MF | grep -i sealed   # expect none
    # start: HADOOP_CLASSPATH=$PWD/i1/oc127-i1.jar HADOOP_USER_CLASSPATH_FIRST=true hdfs --daemon start namenode
    # check: the NameNode log shows "OC-127 I1 guard: rejected setAcl ..." on the first attacker call (else O5)

## NameNode per run
    R=~/yang-oom/runs/B40/<run>; mkdir -p $R/conf $R/name $R/logs
    # conf: copy $HADOOP_HOME/etc/hadoop, then set only
    #   core-site: fs.defaultFS=hdfs://localhost:8020, hadoop.tmp.dir=$R/tmp
    #   hdfs-site: dfs.namenode.name.dir=$R/name, dfs.namenode.http-address=localhost:9870
    #   (I2 adds ipc.maximum.data.length=16777216; X-OFF adds dfs.namenode.acls.enabled=false)
    export HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R
    export HADOOP_NAMENODE_OPTS="-Xmx<H> -Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps \
      -XX:+PrintGCApplicationStoppedTime -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"   # dump flags at 1-2 GiB only
    hdfs namenode -format -force -nonInteractive
    hdfs --daemon start namenode
    hdfs dfs -mkdir -p /user/mallory /user/victim; hdfs dfs -chown mallory /user/mallory; hdfs dfs -chown victim /user/victim
    for k in ipc.maximum.data.length ipc.server.read.threadpool.size ipc.server.handler.queue.size ipc.server.max.connections \
      ipc.backoff.enable dfs.namenode.handler.count dfs.namenode.acls.enabled hadoop.security.authentication \
      hadoop.security.authorization; do echo "$k=$(hdfs getconf -confKey $k)"; done > $R/effective-conf.txt

## Samplers (each in the background, killed at the end of the run)
    jstat -gc <pid> 1000 > $R/jstat.txt
    while :; do date +%s; ps -o rss= -p <pid>; sleep 1; done > $R/rss.txt
    while :; do date +%s; curl -s 'http://localhost:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020'; sleep 5; done > $R/rpc.jsonl
    while :; do date +%s; vm_stat | egrep 'Swapins|Swapouts|Pages free|compressor'; sysctl vm.swapusage; sleep 10; done > $R/vm.txt

## Clients
    HADOOP_USER_NAME=victim java -Xmx256m -cp build:"$CP" NnProbe hdfs://localhost:8020 > $R/probe.log &
    java -Xmx512m -cp build:"$CP" AclFlood --host localhost --port 8020 --user mallory --path /user/mallory \
      --shape A --pattern sorted --conns 2 --calls 10 --after-oom 5 > $R/attacker.jsonl
    HADOOP_USER_NAME=mallory java -Xmx3g -cp build:"$CP" StockAcl hdfs://localhost:8020 /user/mallory 16700000   # R0(a)

## After every run
    hdfs --daemon stop namenode; jps; ps aux | grep -i '[N]ameNode'    # nothing left
    python3 -I harness/hprof-histo.py $R/*.hprof > $R/dump-histo.txt; ls -l $R/*.hprof; shasum -a 256 $R/*.hprof | cut -c1-16
    rm -f $R/*.hprof; rm -rf $R/name $R/tmp
