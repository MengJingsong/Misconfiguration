#!/bin/bash
# usage: u11iss.sh <KEY>...   (read-only JIRA issue read, stage 3-a U11, 2026-12-07)
D=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/stage3-jira-check/U11
for k in "$@"; do
curl -s --max-time 60 -A 'jira-readonly-search' "https://issues.apache.org/jira/rest/api/2/issue/$k?fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated" -o $D/$k.json
python3 -I -c '
import json,sys
d=json.load(open(sys.argv[1]));f=d["fields"]
print("=====",d["key"],f["summary"],"|",f["status"]["name"],"|",(f["resolution"] or {}).get("name"),"|",f["created"][:10],"|",f["updated"][:10],"|",[v["name"] for v in f["fixVersions"]])
print("DESC:",(f["description"] or "")[:3000])
for c in [c for c in f["comment"]["comments"] if c["author"]["displayName"] not in ("Hudson","Hadoop QA","ASF GitHub Bot","genericqa","hadoop qa")]: print("--",c["author"]["displayName"],c["created"][:10],":",c["body"][:900])
for l in f["issuelinks"]:
  o=l.get("outwardIssue") or l.get("inwardIssue"); print("LINK",l["type"]["name"],o["key"],o["fields"]["status"]["name"],o["fields"]["summary"])
' $D/$k.json
sleep 3.2
done
