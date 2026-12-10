#!/usr/bin/env bash
# Start Hadoop's MiniKdc (an ordinary user JVM; no krb5 packages, no /etc change) for the HBase kit, detached.
# Each start is a fresh in-memory KDC: krb5.conf, keytab and all ticket caches are (re)created.
# Idempotent: if the recorded KDC is alive, prints its port and exits 0.
set -euo pipefail
. "$(dirname "$0")/kit-env.sh"
mkdir -p "$KR"/{kdc,keytabs,pids,ccache,logs,classes}
if alive "$KDC_PID"; then echo "$(ts) KDC already running: pid $(cat "$KDC_PID") port $(cat "$KR/kdc/port")"; exit 0; fi
if alive "$M_PID" || alive "$RS_PID"; then
  echo "KDC is down but kit HBase daemons run; a new KDC has new keys. Run stop-all.sh first." >&2; exit 1; fi
if [ ! -s "$CPF" ]; then
  ( cd "$HSRC/hadoop-common-project/hadoop-minikdc" &&
    mvn -B -q -o dependency:build-classpath -Dmdep.includeScope=runtime -Dmdep.outputFile="$CPF" ) \
    || { echo "could not resolve the MiniKdc classpath (needs $HSRC and ~/.m2)" >&2; exit 1; }
fi
[ -f "$MJAR" ] || { echo "missing $MJAR" >&2; exit 1; }
rm -rf "$KR/kdc/work" "$KEYTAB" "$KR/ccache"/* "$KRB5"
mkdir -p "$KR/kdc/work"
cat > "$KR/kdc/minikdc.properties" <<EOP
org.name=EXAMPLE
org.domain=COM
kdc.bind.address=localhost
kdc.port=${KDC_PORT:-0}
transport=TCP
max.ticket.lifetime=86400000
max.renewable.lifetime=604800000
debug=false
EOP
# shellcheck disable=SC2086
nohup "$J8/bin/java" -Xmx256m -cp "$MJAR:$(cat "$CPF")" \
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
"$J8/bin/javac" -nowarn -d "$KR/classes" -cp "$MJAR:$(cat "$CPF")" "$KIT/KitKinit.java"
echo "$(ts) KDC up: pid $(cat "$KDC_PID") realm $REALM port $PORT (localhost, TCP) krb5.conf $KRB5 keytab $KEYTAB"
"$J8/bin/java" -cp "$KR/classes:$MJAR:$(cat "$CPF")" KitKinit --list "$KEYTAB" 2>/dev/null | sed "s/^/  keytab: /"
