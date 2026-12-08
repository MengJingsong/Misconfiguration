# Stage-4 harness o12: insert TestAsyncProcess-o12-block.java before the last '}' of TestAsyncProcess.java (per-case copy).
import sys
path, block = sys.argv[1], open(sys.argv[2]).read()
s = open(path).read()
assert 'testSubmittedHeapSizeCap' not in s, 'already inserted'
i = s.rstrip().rfind('}')
open(path, 'w').write(s[:i] + '\n' + block + '}\n')
print('inserted', len(block), 'chars into', path)
