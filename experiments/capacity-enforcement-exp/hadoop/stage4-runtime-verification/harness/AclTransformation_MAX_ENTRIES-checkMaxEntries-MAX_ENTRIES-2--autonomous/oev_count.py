# Count OP_SET_ACL records per /acl/<prefix> (and /b, /b16) in oev XML files; entries per record.
# Usage: oev_count.py <oev.xml>...
import sys, collections, xml.etree.ElementTree as ET
recs = collections.Counter(); ents = collections.defaultdict(collections.Counter)
dflt = collections.defaultdict(collections.Counter); ops = collections.Counter()
for f in sys.argv[1:]:
    for ev, el in ET.iterparse(f, events=("end",)):
        if el.tag != "RECORD": continue
        op = el.findtext("OPCODE"); ops[op] += 1
        if op == "OP_SET_ACL":
            d = el.find("DATA"); src = d.findtext("SRC")
            parts = src.split("/"); pref = "/".join(parts[:3]) if src.startswith("/acl/") else "/".join(parts[:3])
            es = d.findall("ENTRY"); n = len(es)
            nd = sum(1 for e in es if e.findtext("SCOPE") == "DEFAULT")
            recs[pref] += 1; ents[pref][n] += 1; dflt[pref][nd] += 1
        el.clear()
print("opcodes:", dict(ops))
for p in sorted(recs):
    print("prefix=%s OP_SET_ACL=%d entriesPerRecord=%s defaultPerRecord=%s" % (p, recs[p], dict(ents[p]), dict(dflt[p])))
