#!/usr/bin/env python3
"""k0 from one `ss -tmni` snapshot: (server Send-Q + client Recv-Q of the attacker connection) / r.
Usage: k0.py <ss.txt> <client.log> <r bytes> [-v]. The attacker's local port comes from the client log CONNECTED line.
With an ss.txt holding several '### epoch' blocks, the last block is used."""
import re, sys
ss, cl, r = sys.argv[1], sys.argv[2], float(sys.argv[3])
port = re.search(r'CONNECTED local=\S*:(\d+)', open(cl).read()).group(1)
txt = open(ss).read().split('### ')[-1]
sq = rq = 0
for line in txt.splitlines():
    f = line.split()
    if len(f) >= 5 and f[0] in ('ESTAB', 'FIN-WAIT-1', 'CLOSE-WAIT', 'FIN-WAIT-2', 'LAST-ACK'):
        loc, peer = f[3], f[4]
        if loc.endswith(':16020') and peer.endswith(':' + port): sq = int(f[2])
        if loc.endswith(':' + port) and peer.endswith(':16020'): rq = int(f[1])
if '-v' in sys.argv: print('port', port, 'server SendQ', sq, 'client RecvQ', rq)
print(int(round((sq + rq) / r)))
