# Sourced by every script of the HBase Kerberos kit (README.md). Not executable on its own.
# Overridable from the environment:
#   KR   kit state (KDC, keytab, ccaches, compiled helpers)   default /mydata/jingsong-oom-hbase/U12/kit
#   RD   run dir (conf, hbase.tmp.dir, logs, pids)            default $KR/run
#   HB   HBase distribution used by this run (a per-run COPY of the base; never the base itself)
#   RS_HEAP / RS_OFFHEAP  -> HBASE_HEAPSIZE / HBASE_OFFHEAPSIZE of the RegionServer only (unset = shipped default)
#   RS_OPTS / MASTER_OPTS -> extra JVM flags (appended to the kit's krb5.conf flag)
#   RS_WRAP   command prefix for the RegionServer start (e.g. systemd-run --user --scope -q -p MemorySwapMax=0 --)
KIT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
KR=${KR:-/mydata/jingsong-oom-hbase/U12/kit}
RD=${RD:-$KR/run}
HB=${HB:-$KR/hbase}
HBASE_BASE=/mydata/jingsong-s4-hbase/hbase-2.6.7            # read-only, copied by start-hbase.sh if $HB is absent
HSRC=${HSRC:-/mydata/jingsong-s4/hadoop-base}              # Hadoop 3.4.2 build tree (resolves MiniKdc's classpath)
J8=/usr/lib/jvm/java-8-openjdk-amd64
FQDN=${FQDN:-$(hostname -f)}
REALM=EXAMPLE.COM
KEYTAB=$KR/keytabs/all.keytab
KRB5=$KR/kdc/krb5.conf
MJAR=$HOME/.m2/repository/org/apache/hadoop/hadoop-minikdc/3.4.2/hadoop-minikdc-3.4.2.jar
CPF=$KR/kdc/minikdc.classpath
# hbase/<fqdn>: HMaster + RegionServer (maps to short name "hbase" = the HBase superuser);
# victim, alice: ordinary principals (no grants unless a setup step grants them)
PRINCIPALS="hbase/$FQDN victim alice"
KRBOPT="-Djava.security.krb5.conf=$KRB5"
export JAVA_HOME=$J8 HBASE_CONF_DIR=$RD/conf HBASE_LOG_DIR=$RD/logs HBASE_PID_DIR=$RD/pids KRB5_CONFIG=$KRB5
export PATH=$J8/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
unset HADOOP_HOME HBASE_OPTS HBASE_CLASSPATH SERVER_GC_OPTS   # HBASE_OPTS unset keeps bin/hbase's CMS default
KDC_PID=$KR/pids/kdc.pid
ZK_PID=$RD/pids/hbase-$(id -un)-zookeeper.pid
M_PID=$RD/pids/hbase-$(id -un)-master.pid
RS_PID=$RD/pids/hbase-$(id -un)-regionserver.pid
ts() { date -u '+%Y-%m-%d %H:%M:%S UTC'; }
alive() { [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
princ() { case "$1" in hbase) echo "hbase/$FQDN@$REALM" ;; */*|*@*) echo "$1" ;; *) echo "$1@$REALM" ;; esac; }
cc() { echo "$KR/ccache/${1//\//_}"; }
# client classpath: the run's conf + the distribution's jars + the kit's compiled helpers
kitcp() { echo "$RD/conf:$HB/lib/*:$HB/lib/client-facing-thirdparty/*:$KR/classes"; }
