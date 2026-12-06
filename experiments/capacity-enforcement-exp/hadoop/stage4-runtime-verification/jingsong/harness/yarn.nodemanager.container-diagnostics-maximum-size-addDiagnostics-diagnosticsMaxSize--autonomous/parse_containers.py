#!/usr/bin/env python3
# Reads the NM REST /ws/v1/node/containers JSON; prints one CSV row per container:
# label,t_s,containerId,state,L,endsWithTail,startsWithBracket,diagMd5
import json, sys, hashlib
f, label, t = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    d = json.load(open(f))
except Exception as e:
    print(f"{label},{t},PARSE-ERROR,{type(e).__name__},-1,,,"); sys.exit(0)
cs = (d.get('containers') or {}).get('container') or []
if isinstance(cs, dict): cs = [cs]
for c in cs:
    s = c.get('diagnostics') or ''
    print(f"{label},{t},{c.get('id')},{c.get('state')},{len(s)},{s.endswith('x' * 100 + chr(10))},{s.startswith('[')},{hashlib.md5(s.encode()).hexdigest()[:8]}")
