import sys,re
# join the test logger's printf fragments (thread [main], SubstituteLogger) into RESULT rows
for path in sys.argv[1:]:
    rows=[]; cur=None
    for line in open(path, errors='replace'):
        m=re.search(r'INFO  \[main\] \S+ SubstituteLogger\.java:\d+ - (.*)$', line.rstrip('\n'))
        if m:
            frag=m.group(1)
            if frag.startswith('RESULT'):
                if cur is not None: rows.append(cur)
                cur=frag[len('RESULT'):].strip()
            elif cur is not None:
                cur+=frag.strip()
        else:
            if cur is not None: rows.append(cur); cur=None
    if cur is not None: rows.append(cur)
    out=path.replace('unit-testsome-','unit-results-').replace('.log','.csv')
    open(out,'w').write('\n'.join(rows)+'\n'); print(out, len(rows))
