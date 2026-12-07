# Per-prefix ACL entry counts per inode from an `hdfs oiv -p XML` dump. Usage: oiv_count.py <oiv.xml>
import sys, collections, xml.etree.ElementTree as ET
name, nacl, ndef, kids = {}, {}, {}, collections.defaultdict(list)
for ev, el in ET.iterparse(sys.argv[1], events=("end",)):
    if el.tag == "inode":
        i = el.findtext("id"); name[i] = el.findtext("name") or ""
        acls = el.find("acls")
        a = [x.text for x in acls.findall("acl")] if acls is not None else []
        nacl[i] = len(a); ndef[i] = sum(1 for x in a if x.startswith("default:"))
        el.clear()
    elif el.tag == "directory" and el.find("parent") is not None:
        p = el.findtext("parent"); kids[p] += [c.text for c in el.findall("child")]
        el.clear()
root = [i for i in name if name[i] == "" and i in kids][0]
def child(p, n):
    for c in kids.get(p, []):
        if name.get(c) == n: return c
for top in ("acl", "b", "b16"):
    t = child(root, top)
    if t is None: continue
    for c in sorted(kids.get(t, []), key=lambda x: name[x]):
        sub = kids.get(c, [])
        if top == "acl":
            dist = collections.Counter(nacl[s] for s in sub)
            print("/%s/%s dirs=%d aclEntriesPerInode=%s maxDefault=%d" % (top, name[c], len(sub), dict(dist), max([ndef[s] for s in sub] or [0])))
        else:
            print("/%s/%s aclEntries=%d default=%d" % (top, name[c], nacl[c], ndef[c]))
