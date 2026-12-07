# P2 driver (S4-A7): WebHDFS CREATESNAPSHOT on one keep-alive connection.
# Usage: python3 -I p2drive.py <dir> <first> <last> <user> <out-file>
import http.client, sys, time, collections
d, a, b, user, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
codes = collections.Counter(); first_bad = None
c = http.client.HTTPConnection("localhost", 9870, timeout=60)
t0 = time.time()
for i in range(a, b + 1):
    url = "/webhdfs/v1%s?op=CREATESNAPSHOT&snapshotname=s%06d&user.name=%s" % (d, i, user)
    for attempt in range(3):
        try:
            c.request("PUT", url); r = c.getresponse(); body = r.read(); break
        except (http.client.HTTPException, OSError):
            c.close(); c = http.client.HTTPConnection("localhost", 9870, timeout=60)
    codes[r.status] += 1
    if r.status != 200 and first_bad is None:
        first_bad = (i, r.status, body[:400].decode("utf-8", "replace"))
        break
with open(out, "a") as f:
    f.write("P2DRIVE dir=%s first=%d last=%d codes=%s first_bad=%s seconds=%.1f\n"
            % (d, a, b, dict(codes), first_bad, time.time() - t0))
print(dict(codes), first_bad)
sys.exit(0 if first_bad is None else 1)
