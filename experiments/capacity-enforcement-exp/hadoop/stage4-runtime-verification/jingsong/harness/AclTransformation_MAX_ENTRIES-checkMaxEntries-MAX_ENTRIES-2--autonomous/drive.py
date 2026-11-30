# B3c driver, as written in the case file, with the 2026-11-25 amendment (acl-same uses jj = 32767).
import sys, urllib.request, urllib.error, collections
parent, k, M, phase, user = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
# phase: mkdir | acl (distinct ACL per dir) | acl-same (one ACL for all dirs)
P = ["---", "--x", "-w-", "-wx", "r--", "r-x", "rw-", "rwx"]
codes, last = collections.Counter(), None
for j in range(M):
    if phase == "mkdir":
        q = "op=MKDIRS"
    else:
        jj = 32767 if phase == "acl-same" else j
        spec = ",".join("default:user:u%d:%s" % (i, P[(jj >> (3 * i)) & 7] if i < 5 else "r-x")
                        for i in range(k))
        q = "op=MODIFYACLENTRIES&aclspec=" + spec
    url = "http://localhost:9870/webhdfs/v1%s/d%d?%s&user.name=%s" % (parent, j, q, user)
    try:
        codes[urllib.request.urlopen(urllib.request.Request(url, method="PUT")).status] += 1
    except urllib.error.HTTPError as e:
        codes[e.code] += 1; last = e.read()[:300]
print("parent=%s k=%d M=%d phase=%s codes=%s" % (parent, k, M, phase, dict(codes)))
if last: print("last error body:", last)
