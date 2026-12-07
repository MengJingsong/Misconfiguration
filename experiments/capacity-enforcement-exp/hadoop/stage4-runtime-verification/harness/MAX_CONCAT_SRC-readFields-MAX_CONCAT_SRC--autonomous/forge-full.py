# B3c full-op forgery: replace the <SOURCES> element of the (first) OP_CONCAT_DELETE record of an oev XML
# with N children <SOURCEi>/c/x%07d</SOURCEi> (i = 1..N). Usage: python3 -I forge-full.py <in.xml> <out.xml> <N>
import sys, re
src, dst, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
x = open(src).read()
i = x.index('<OPCODE>OP_CONCAT_DELETE</OPCODE>')
a = x.index('<SOURCES>', i); e = x.index('</SOURCES>', a) + len('</SOURCES>')
old = len(re.findall(r'<SOURCE\d+>', x[a:e]))
with open(dst, 'w') as f:
    f.write(x[:a]); f.write('<SOURCES>')
    for k in range(1, n + 1):
        f.write('<SOURCE%d>/c/x%07d</SOURCE%d>' % (k, k, k))
    f.write('</SOURCES>'); f.write(x[e:])
print('sources', old, '->', n)
