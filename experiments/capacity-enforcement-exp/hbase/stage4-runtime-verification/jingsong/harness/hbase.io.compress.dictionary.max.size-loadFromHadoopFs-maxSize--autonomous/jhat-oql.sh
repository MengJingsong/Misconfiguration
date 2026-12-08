#!/usr/bin/env bash
# Instrument (b) of B3d (amended A5): list every live byte[] of length >= 8 MiB in a heap dump, with the class
# names of the objects that reference it, using JDK 8 jhat's OQL. Starts jhat, queries, stops jhat (waits for its pid).
# Usage: jhat-oql.sh <hprof> <out-file>      (port 7401)
set -uo pipefail
HPROF=$1 OUT=$2
J=/usr/lib/jvm/java-8-openjdk-amd64/bin
PORT=7401
setsid $J/jhat -J-Xmx3g -port $PORT "$HPROF" > "$OUT.jhat.log" 2>&1 < /dev/null &
JP=$!
ok=0
for i in $(seq 1 300); do
  if curl -s -o /dev/null "http://localhost:$PORT/"; then ok=1; break; fi
  kill -0 $JP 2>/dev/null || break
  sleep 1
done
if [ $ok = 1 ]; then
  Q='select a.length + " REFS " + toArray(map(referrers(a), "classof(it).name")).join("|") from [B a where a.length >= 8388608'
  curl -s -G "http://localhost:$PORT/oql/" --data-urlencode "query=$Q" > "$OUT.html"
  # one line per array: "<length> REFS <class>|<class>..."
  python3 -I -c '
import re,sys,html
t=open(sys.argv[1]).read()
rows=[html.unescape(re.sub(r"<[^>]+>","",m)).strip() for m in re.findall(r"<td>(.*?)</td>",t,re.S)]
rows=[r for r in rows if " REFS " in r]
print("ARRAYS_GE_8MiB", len(rows))
for r in rows: print("ARRAY", r)
' "$OUT.html" > "$OUT"
else
  echo "JHAT_FAILED" > "$OUT"
fi
kill $JP 2>/dev/null
for i in $(seq 1 30); do kill -0 $JP 2>/dev/null || break; sleep 1; done
kill -9 $JP 2>/dev/null
cat "$OUT"
