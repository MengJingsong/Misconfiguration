# Set top-level scalar keys in cassandra.yaml: replace an uncommented "key:" line, else append. Usage: edit-yaml.py file key=value ...
import sys, re
path = sys.argv[1]; kv = [a.split('=', 1) for a in sys.argv[2:]]
lines = open(path).read().split('\n')
for k, v in kv:
    pat = re.compile(r'^' + re.escape(k) + r':')
    idx = [i for i, l in enumerate(lines) if pat.match(l)]
    if k == 'data_file_directories':
        assert not idx
        lines += ['data_file_directories:', '    - ' + v]
    elif idx:
        assert len(idx) == 1, k
        lines[idx[0]] = k + ': ' + v
    else:
        lines.append(k + ': ' + v)
open(path, 'w').write('\n'.join(lines))
