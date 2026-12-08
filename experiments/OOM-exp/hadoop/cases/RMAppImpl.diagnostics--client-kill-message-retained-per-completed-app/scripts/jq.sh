#!/bin/bash
# usage: jq.sh <outdir> <name> <jql-after-P>
out=$1; name=$2; jql="project in (HADOOP, HDFS, YARN, MAPREDUCE) AND ($3)"
curl -s -m 30 -G 'https://issues.apache.org/jira/rest/api/2/search' --data-urlencode "jql=$jql" --data-urlencode 'fields=summary,status,resolution,created,fixVersions' --data-urlencode 'maxResults=60' > "$out/$name.json"
python3 - "$out/$name.json" "$jql" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
print("##", sys.argv[1].split('/')[-1], "|", sys.argv[2], "| hits", d.get("total"), d.get("errorMessages",""))
for i in d.get("issues",[]):
    f=i["fields"]; print(" ", i["key"], f["status"]["name"], (f["resolution"] or {}).get("name"), f["created"][:10], "|", f["summary"][:110])
PY
sleep 3
