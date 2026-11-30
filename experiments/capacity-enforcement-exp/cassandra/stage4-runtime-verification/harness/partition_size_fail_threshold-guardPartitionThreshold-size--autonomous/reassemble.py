# S4-A5 (extended): the test's System.out goes through a logger that writes one log line per print fragment;
# join the [main] SubstituteLogger fragments and split them back into the O208 report lines.
import sys, re
frags = []
for line in open(sys.argv[1], errors='replace'):
    m = re.match(r'\[junit-timeout\] INFO  \[main\] \S+ SubstituteLogger\.java:222 - (.*)$', line.rstrip('\n'))
    if m: frags.append(m.group(1))
text = ''.join(frags)
for part in text.split('O208 ')[1:]:
    if re.match(r'[PSCT]', part): print('O208 ' + part.strip())
