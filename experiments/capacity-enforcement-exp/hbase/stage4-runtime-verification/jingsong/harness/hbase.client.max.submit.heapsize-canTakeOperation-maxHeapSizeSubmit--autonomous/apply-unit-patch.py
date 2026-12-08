#!/usr/bin/env python3
# Appends submitcap-snippet.java before the final '}' of the local TestAsyncProcess.java (per-case source copy only).
import sys
t, snip = sys.argv[1], sys.argv[2]
s = open(t).read()
assert 'SubmitCapCountingController' not in s, 'already patched'
i = s.rstrip().rindex('}')
s = s[:i] + open(snip).read() + '\n}\n'
open(t, 'w').write(s)
print('patched', t)
