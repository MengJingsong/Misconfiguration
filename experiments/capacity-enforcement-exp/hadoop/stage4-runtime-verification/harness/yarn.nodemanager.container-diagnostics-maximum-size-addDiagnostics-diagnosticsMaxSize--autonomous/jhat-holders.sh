#!/usr/bin/env bash
# jhat-holders.sh <dump> <out-prefix> <port> <minlen>: every char[] of length >= minlen with its referrer chain (2-3 levels), by OQL.
set -uo pipefail
DUMP=$1; OUT=$2; PORT=$3; MIN=$4
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
$JAVA_HOME/bin/jhat -J-Xmx16g -port $PORT "$DUMP" > "$OUT.jhat.log" 2>&1 &
JP=$!
for i in $(seq 1 180); do grep -q 'Server is ready' "$OUT.jhat.log" && break; kill -0 $JP 2>/dev/null || break; sleep 5; done
Q="select 'H|' + a.length + '|' + toArray(map(referrers(a), function(r){ return classof(r).name + ' <- ' + toArray(map(referrers(r), function(q){ return classof(q).name + ' <- ' + toArray(map(referrers(q), function(z){ return classof(z).name; })).join('/'); })).join(' ; '); })).join(' || ') from [C a where a.length >= $MIN"
curl -s --max-time 1200 -G "http://localhost:$PORT/oql/" --data-urlencode "query=$Q" -o "$OUT.oql.html"
kill $JP 2>/dev/null; wait $JP 2>/dev/null
python3 -I - "$OUT.oql.html" > "$OUT.oql.txt" <<'PY'
import re, sys, html
t = open(sys.argv[1], errors='replace').read()
for m in re.findall(r'<td>(.*?)</td>', t, re.S):
    s = html.unescape(re.sub(r'<[^>]+>', '', m)).strip()
    if s.startswith('H|'): print(s)
PY
cat "$OUT.oql.txt"
