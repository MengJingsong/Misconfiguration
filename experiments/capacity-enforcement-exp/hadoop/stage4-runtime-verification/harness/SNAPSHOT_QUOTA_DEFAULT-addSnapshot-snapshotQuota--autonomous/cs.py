# WebHDFS GETCONTENTSUMMARY of one path: spaceConsumed (incl. snapshots), snapshotSpaceConsumed, length, fileCount.
import json, sys, urllib.request
p, user = sys.argv[1], sys.argv[2]
c = json.load(urllib.request.urlopen("http://localhost:9870/webhdfs/v1%s?op=GETCONTENTSUMMARY&user.name=%s" % (p, user), timeout=600))["ContentSummary"]
print("spaceConsumed=%s snapshotSpaceConsumed=%s length=%s fileCount=%s dirCount=%s spaceQuota=%s" % (
    c.get("spaceConsumed"), c.get("snapshotSpaceConsumed"), c.get("length"), c.get("fileCount"), c.get("directoryCount"), c.get("spaceQuota")))
