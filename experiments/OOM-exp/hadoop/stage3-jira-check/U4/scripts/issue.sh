#!/bin/bash
W=/tmp/claude-20001/-proj-misconfiguration-PG0-git-repos-Misconfiguration/793cdcd5-7e6d-5dc6-afbb-c672925a49bc/scratchpad/u4-3a-zq81
k=$1
curl -s -G --max-time 60 -A 'jira-readonly-search' "https://issues.apache.org/jira/rest/api/2/issue/$k" \
  --data-urlencode 'fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated' -o $W/raw/$k.json
python3 -I -c '
import json,sys
d=json.load(open(sys.argv[1])); f=d["fields"]
print("=====",d["key"],f["summary"],"|",f["status"]["name"],"|",(f["resolution"] or {}).get("name"),"|",f["created"][:10],"|",f["updated"][:10],"|",[v["name"] for v in f["fixVersions"]])
print("LINKS:",[(l["type"]["name"],(l.get("outwardIssue") or l.get("inwardIssue"))["key"],(l.get("outwardIssue") or l.get("inwardIssue"))["fields"]["summary"][:60]) for l in f["issuelinks"]])
print("DESC:",(f["description"] or "")[:int(sys.argv[2])])
for c in f["comment"]["comments"]:
    print("--",c["author"]["displayName"],c["created"][:10],":",c["body"][:int(sys.argv[3])].replace("\n"," "))
' $W/raw/$k.json ${2:-1500} ${3:-400}
python3 -I -c "import time; time.sleep(3.3)"
