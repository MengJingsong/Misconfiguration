#!/bin/bash
# U33 (U12's dump-analyze.sh; jhat heap 64 GB per U33 §2.6) heap-dump analysis with JDK 8 jhat: histogram (top 15 by bytes; the OOM dump is taken without a GC, so it
# includes unreachable objects), the local-resource / env proto classes, and per RMAppImpl (OQL) the path
# RMAppImpl.submissionContext -> proto -> amContainerSpec_ -> localResources_ / environment_ with its entry counts,
# whether the PB wrapper's cached amContainer is set, and the size of applicationSchedulingEnvs.
# Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7432}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $(basename $D) size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" >> $OUT
T0=$(date +%s)
nice $J8/bin/jhat -J-Xmx64g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 1800); do curl -sf -m 5 http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
echo "jhat ready after $(( $(date +%s) - T0 )) s" >> $OUT
curl -s -m 1800 "http://localhost:$P/histo/" | python3 -I -c '
import re,sys
rows=re.findall(r"class ([^<]+)</a>\s*</td>\s*<td>\s*(\d+)\s*</td>\s*<td>\s*(\d+)", sys.stdin.read())
rows=[(c,int(n),int(b)) for c,n,b in rows]; rows.sort(key=lambda r:-r[2])
tot=sum(r[2] for r in rows)
print("--- histogram: %d classes, %d objects, %d bytes in dump" % (len(rows), sum(r[1] for r in rows), tot))
for c,n,b in rows[:15]: print("  %-75s %11d %12d" % (c,n,b))
print("--- proto / env classes")
for c,n,b in rows:
  if re.search(r"(StringLocalResourceMapProto|LocalResourceProto|URLProto|StringStringMapProto|ContainerLaunchContextProto|ApplicationSubmissionContextProto|RMAppImpl|LiteralByteString)$", c):
    print("  %-75s %11d %12d" % (c,n,b))' >> $OUT
q() { curl -s -m 1800 --data-urlencode "query=$1" -G http://localhost:$P/oql/ | python3 -I -c '
import re,sys,html
t=html.unescape(re.sub(r"<[^>]*>"," ",sys.stdin.read())); t=t.split("OQL Help",1)[-1]
print(" ".join(t.split())[:6000])'; }
echo "--- OQL per RMAppImpl: id lr env amContainerCached schedEnvs" >> $OUT
q 'select (function(o){ var c=o.submissionContext; var pr=c.proto; var am=null; try{am=pr.amContainerSpec_;}catch(e){}
 var n=-1, e2=-1; function sz(l){ try{return l.list.size;}catch(x){} try{return l.size;}catch(x){} return -2; }
 if (am!=null){ n=sz(am.localResources_); e2=sz(am.environment_); }
 var env=-1; try{ env=o.applicationSchedulingEnvs.size; }catch(x){}
 var id="?"; try{ id=o.applicationId.proto.id_; }catch(x){}
 return "[app " + id + " lr=" + n + " env=" + e2 + " amCached=" + (c.amContainer!=null) + " schedEnvs=" + env + "]"; })(o)
 from org.apache.hadoop.yarn.server.resourcemanager.rmapp.RMAppImpl o' >> $OUT
kill $JP 2>/dev/null; wait $JP 2>/dev/null
echo "analysis took $(( $(date +%s) - T0 )) s" >> $OUT
exit 0
