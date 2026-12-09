#!/usr/bin/env bash
# Start Hadoop's MiniKdc (an ordinary user JVM, no system Kerberos packages) for the kit, detached.
# Each start makes a fresh in-memory KDC: krb5.conf, the keytab and all ticket caches are (re)created.
# Idempotent: if the recorded KDC is alive, prints its port and exits 0.
set -euo pipefail
. "$(dirname "$0")/kit-env.sh"
mkdir -p "$KR"/{kdc,keytabs,pids,ccache,logs}
if alive "$KDC_PID"; then
  echo "$(ts) KDC already running: pid $(cat "$KDC_PID") port $(cat "$KR/kdc/port")"; exit 0
fi
if alive "$NN_PID" || alive "$DN_PID"; then
  echo "KDC is down but HDFS daemons of the kit run; a new KDC has new keys. Run stop-all.sh first." >&2; exit 1
fi
[ -x "$HD/bin/hdfs" ] || { echo "no Hadoop distribution at $HD" >&2; exit 1; }
# classpath: hadoop-minikdc + its runtime deps (kerby), resolved once from ~/.m2 with the build's own pom
if [ ! -s "$CPF" ]; then
  ( cd "$SRC/hadoop-common-project/hadoop-minikdc" &&
    mvn -B -q -o dependency:build-classpath -Dmdep.includeScope=runtime -Dmdep.outputFile="$CPF" ) \
    || { echo "could not resolve the MiniKdc classpath" >&2; exit 1; }
fi
[ -f "$MJAR" ] || { echo "missing $MJAR (build not installed?)" >&2; exit 1; }
# fresh state: the old keytab would be appended to, old caches hold tickets of the old keys
rm -rf "$KR/kdc/work" "$KEYTAB" "$KR/ccache"/* "$KRB5"
mkdir -p "$KR/kdc/work"
cat > "$KR/kdc/minikdc.properties" <<EOF
org.name=EXAMPLE
org.domain=COM
kdc.bind.address=localhost
kdc.port=${KDC_PORT:-0}
transport=TCP
max.ticket.lifetime=86400000
max.renewable.lifetime=604800000
debug=false
EOF
# The work dir is $KR/kdc/work; MiniKdc moves its krb5.conf to $KR/kdc/work/krb5.conf.
# shellcheck disable=SC2086
nohup "$J8/bin/java" -Xmx256m -cp "$MJAR:$(cat "$CPF")" \
  -Dlog4j.configuration=file:"$HD/etc/hadoop/log4j.properties" -Dhadoop.root.logger=INFO,console \
  org.apache.hadoop.minikdc.MiniKdc "$KR/kdc/work" "$KR/kdc/minikdc.properties" "$KEYTAB" $PRINCIPALS \
  > "$KR/logs/kdc.out" 2>&1 < /dev/null &
echo $! > "$KDC_PID"
for i in $(seq 60); do
  grep -q 'Standalone MiniKdc Running' "$KR/logs/kdc.out" 2>/dev/null && [ -s "$KEYTAB" ] && break
  alive "$KDC_PID" || { echo "MiniKdc exited:" >&2; tail -20 "$KR/logs/kdc.out" >&2; exit 1; }
  sleep 1
done
grep -q 'Standalone MiniKdc Running' "$KR/logs/kdc.out" || { echo "MiniKdc not up after 60 s" >&2; exit 1; }
cp "$KR/kdc/work/krb5.conf" "$KRB5"
PORT=$(grep -oE 'kdc = [^:]+:[0-9]+' "$KRB5" | head -1 | grep -oE '[0-9]+$')
echo "$PORT" > "$KR/kdc/port"
chmod 600 "$KEYTAB"
mkdir -p "$KR/classes"
"$J8/bin/javac" -nowarn -d "$KR/classes" -cp "$MJAR:$(cat "$CPF")" "$KIT/KitKinit.java"
echo "$(ts) KDC up: pid $(cat "$KDC_PID") realm $REALM port $PORT (localhost, TCP) krb5.conf $KRB5 keytab $KEYTAB"
echo "  keytab entries:"
"$J8/bin/java" -cp "$KR/classes:$MJAR:$(cat "$CPF")" KitKinit --list "$KEYTAB" 2>/dev/null | sed "s/^/    /"
