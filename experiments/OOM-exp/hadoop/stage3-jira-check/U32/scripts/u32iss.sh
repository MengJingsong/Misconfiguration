#!/bin/bash
# usage: u32iss.sh <KEY>...   (read-only JIRA issue read, stage 3-a U32, 2026-12-08)
D=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/stage3-jira-check/U32
for k in "$@"; do
curl -s --max-time 60 -A 'oom-exp-reader/1.0' "https://issues.apache.org/jira/rest/api/2/issue/$k?fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated" -o $D/$k.json
python3 -I -c '
import json,sys
d=json.load(open(sys.argv[1]));f=d["fields"]
print("=====",d["key"],f["summary"],"|",f["status"]["name"],"|",(f["resolution"] or {}).get("name"),"|",f["created"][:10],"|",f["updated"][:10],"|",[v["name"] for v in f["fixVersions"]])
print("DESC:",(f["description"] or "")[:int(sys.argv[2])])
for c in [c for c in f["comment"]["comments"] if c["author"]["displayName"] not in ("Hudson","Hadoop QA","ASF GitHub Bot")]: print("--",c["author"]["displayName"],c["created"][:10],":",c["body"][:int(sys.argv[3])])
for l in f["issuelinks"]:
  o=l.get("outwardIssue") or l.get("inwardIssue"); print("LINK",l["type"]["name"],o["key"],o["fields"]["status"]["name"],o["fields"]["summary"])
' $D/$k.json ${DL:-3000} ${CL:-700}
sleep 3.2
done
