#!/bin/bash
D=${D:-.}  # output folder (stage 3-a B10, 2026-12-07; read only)
for k in "$@"; do
curl -s -G --max-time 60 -A 'jira-readonly-search' "https://issues.apache.org/jira/rest/api/2/issue/$k" \
  --data-urlencode 'fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated' -o $D/$k.json
python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); f=d["fields"]; print("##",d["key"],f["status"]["name"],(f["resolution"] or {}).get("name"),f["created"][:10],f["updated"][:10],[v["name"] for v in f["fixVersions"]],f["summary"]); print("  links:",[(l["type"]["name"],(l.get("outwardIssue") or l.get("inwardIssue"))["key"]) for l in f["issuelinks"]], "comments:",len(f["comment"]["comments"]))' $D/$k.json
python3 -I -c "import time; time.sleep(3.3)"
done
