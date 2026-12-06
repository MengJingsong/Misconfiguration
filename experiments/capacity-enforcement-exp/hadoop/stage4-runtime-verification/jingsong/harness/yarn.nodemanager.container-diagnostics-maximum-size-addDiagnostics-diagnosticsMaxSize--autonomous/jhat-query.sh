#!/usr/bin/env bash
# jhat-query.sh <dump.hprof> <out-prefix> <port>: per ContainerImpl, diagnostics count and backing-array length (OQL).
set -uo pipefail
DUMP=$1; OUT=$2; PORT=${3:-7001}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
$JAVA_HOME/bin/jhat -J-Xmx16g -port $PORT "$DUMP" > "$OUT.jhat.log" 2>&1 &
JP=$!
for i in $(seq 1 180); do grep -q 'Server is ready' "$OUT.jhat.log" && break; kill -0 $JP 2>/dev/null || break; sleep 5; done
Q='select "C|" + c.diagnostics.count + "|" + c.diagnostics.value.length + "|" + c.diagnosticsMaxSize from org.apache.hadoop.yarn.server.nodemanager.containermanager.container.ContainerImpl c'
[ "${4:-}" = "--ka" ] && Q='select "KA|" + s.count + "|" + s.value.length from java.lang.StringBuilder s where s.count == 600'
curl -s --max-time 900 -G "http://localhost:$PORT/oql/" --data-urlencode "query=$Q" -o "$OUT.oql.html"
kill $JP 2>/dev/null; wait $JP 2>/dev/null
python3 -I - "$OUT.oql.html" > "$OUT.oql.txt" <<'PY'
import re, sys, html
t = open(sys.argv[1], errors='replace').read()
for m in re.findall(r'<td>(.*?)</td>', t, re.S):
    s = html.unescape(re.sub(r'<[^>]+>', '', m)).strip()
    if '|' in s: print(s)
PY
cat "$OUT.oql.txt"
