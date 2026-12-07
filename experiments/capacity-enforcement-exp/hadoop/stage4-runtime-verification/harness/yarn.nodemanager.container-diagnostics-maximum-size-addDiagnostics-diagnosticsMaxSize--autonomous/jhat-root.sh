#!/usr/bin/env bash
# jhat-root.sh <dump> <out-prefix> <port> <minlen>: referrer chain (12 levels, first non-Builder referrer) of every String with char[] >= minlen.
set -uo pipefail
DUMP=$1; OUT=$2; PORT=$3; MIN=$4
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
$JAVA_HOME/bin/jhat -J-Xmx16g -port $PORT "$DUMP" > "$OUT.jhat.log" 2>&1 &
JP=$!
for i in $(seq 1 180); do grep -q 'Server is ready' "$OUT.jhat.log" && break; kill -0 $JP 2>/dev/null || break; sleep 5; done
Q="select 'P|' + s.value.length + '|' + (function up(o, d){ var r = toArray(referrers(o)); var n = classof(o).name; if (r.length == 0) return n + ' [no referrers]'; if (d == 0) return n + ' ...'; var pick = r[0]; for (var i = 0; i < r.length; i++) { if (classof(r[i]).name.indexOf('Builder') < 0) { pick = r[i]; break; } } return n + ' <- ' + up(pick, d - 1); })(s, 12) from java.lang.String s where s.value.length >= $MIN"
curl -s --max-time 1200 -G "http://localhost:$PORT/oql/" --data-urlencode "query=$Q" -o "$OUT.oql.html"
kill $JP 2>/dev/null; wait $JP 2>/dev/null
python3 -I - "$OUT.oql.html" > "$OUT.oql.txt" <<'PY'
import re, sys, html
t = open(sys.argv[1], errors='replace').read()
for m in re.findall(r'<td>(.*?)</td>', t, re.S):
    s = html.unescape(re.sub(r'<[^>]+>', '', m)).strip()
    if s.startswith('P|'): print(s)
PY
cat "$OUT.oql.txt"; grep -o 'Caused by[^&]*' "$OUT.oql.html" | head -3
