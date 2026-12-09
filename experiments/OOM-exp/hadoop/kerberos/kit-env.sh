# Sourced by every script of the Kerberos kit (README.md). Not executable on its own.
# Overridable from the environment: KR (kit state), RD (run dir: conf, name/data/tmp, logs), HD (Hadoop dist),
# NN_HEAP / DN_HEAP (daemon -Xmx, default 2g), NN_OPTS / DN_OPTS (extra JVM flags), NOFILE (ulimit -n for daemons),
# DAEMON_WRAP (command prefix for daemon starts, e.g. a `sudo -n systemd-run --scope ...` wrapper).
KIT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
KR=${KR:-/mydata/jingsong-oom/kerberos}
RD=${RD:-$KR}
HD=${HD:-/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2}
SRC=${SRC:-/mydata/jingsong-s4/hadoop-base}
J8=/usr/lib/jvm/java-8-openjdk-amd64
FQDN=${FQDN:-$(hostname -f)}
REALM=EXAMPLE.COM
DUSER=$(id -un)                       # OS user that runs the daemons; nn/dn/HTTP principals map to it
KEYTAB=$KR/keytabs/all.keytab         # one keytab, all principals (MiniKdc main writes one file)
KRB5=$KR/kdc/krb5.conf
MJAR=$HOME/.m2/repository/org/apache/hadoop/hadoop-minikdc/3.4.2/hadoop-minikdc-3.4.2.jar
CPF=$KR/kdc/minikdc.classpath         # MiniKdc runtime deps (kerby), resolved by start-kdc.sh
PRINCIPALS="nn/$FQDN dn/$FQDN HTTP/$FQDN victim alice"
NN_HEAP=${NN_HEAP:-2g}; DN_HEAP=${DN_HEAP:-2g}
NN_OPTS=${NN_OPTS:-}; DN_OPTS=${DN_OPTS:-}
NOFILE=${NOFILE:-$(ulimit -n)}
DAEMON_WRAP=${DAEMON_WRAP:-}
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$RD/conf HADOOP_LOG_DIR=$RD/logs HADOOP_PID_DIR=$KR/pids
export KRB5_CONFIG=$KRB5
export HADOOP_OPTS="-Djava.security.krb5.conf=$KRB5${HADOOP_OPTS_EXTRA:+ $HADOOP_OPTS_EXTRA}"
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin:/sbin
NN_PID=$KR/pids/hadoop-$DUSER-namenode.pid
DN_PID=$KR/pids/hadoop-$DUSER-datanode.pid
KDC_PID=$KR/pids/kdc.pid
NNJMX="https://$FQDN:9871/jmx"
DNJMX="https://$FQDN:9865/jmx"
ts() { date '+%Y-%m-%d %H:%M:%S %Z'; }
alive() { [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
# principal for a short name: nn/dn/HTTP -> <name>/FQDN@REALM, anything else -> <name>@REALM
princ() { case "$1" in nn|dn|HTTP) echo "$1/$FQDN@$REALM" ;; */*|*@*) echo "$1" ;; *) echo "$1@$REALM" ;; esac; }
# ticket cache of a short name (written by kinit-as.sh); use as KRB5CCNAME=$(cc victim)
cc() { echo "$KR/ccache/${1//\//_}"; }
