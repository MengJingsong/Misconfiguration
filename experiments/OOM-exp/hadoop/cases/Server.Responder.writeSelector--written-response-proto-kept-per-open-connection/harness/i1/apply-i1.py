# U31 diagnostic build 1 (design §2.8, I1): in Server.Responder.processResponse, drop the written call's response object
# (rv) next to the HADOOP-8986 release of its buffer (rpcResponse = null, Server.java:1875-1876). Attribution patch,
# not a proposed fix. Usage: apply-i1.py <Server.java copy>
import sys
p = sys.argv[1]
s = open(p).read()
old = """            //Clear out the response buffer so it can be collected
            call.rpcResponse = null;
"""
new = """            //Clear out the response buffer so it can be collected
            call.rpcResponse = null;
            // DIAG-I1 (OOM-exp U31): drop the response object too once its last byte is written
            call.rv = null;
"""
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
open(p, "w").write(s)
print("patched", p)
