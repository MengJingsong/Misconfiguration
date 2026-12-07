# Prints the valid (written) byte count of the NameNode's in-progress edits file(s) in <dir>:
# file length up to the last byte that is not the 0xFF (OP_INVALID) preallocation fill. Usage: python3 -I validlen.py <name/current>
import os, sys
d = sys.argv[1]; tot = 0
for n in sorted(os.listdir(d)):
    if not n.startswith('edits_inprogress_'): continue
    p = os.path.join(d, n)
    with open(p, 'rb') as f:
        f.seek(0, 2); end = f.tell(); v = 0
        while end > 0:
            k = min(65536, end); f.seek(end - k); s = f.read(k).rstrip(b'\xff')
            if s: v = end - k + len(s); break
            end -= k
    tot += v
print(tot)
