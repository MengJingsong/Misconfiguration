# Prints BlocksTotal FilesTotal Snapshots SnapshottableDirectories from the live FSNamesystemState bean.
import json, sys, urllib.request
j = json.load(urllib.request.urlopen("http://localhost:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState", timeout=60))["beans"][0]
s = json.loads(j.get("SnapshotStats", "{}"))
print("BlocksTotal=%s FilesTotal=%s Snapshots=%s SnapshottableDirectories=%s" % (j["BlocksTotal"], j["FilesTotal"], s.get("Snapshots"), s.get("SnapshottableDirectories")))
