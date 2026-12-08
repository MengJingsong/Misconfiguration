#!/bin/bash
O=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/stage3-jira-check/C5
for k in "$@"; do
curl -s --max-time 60 -A 'jira-readonly-search' "https://issues.apache.org/jira/rest/api/2/issue/$k?fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated" -o $O/$k.json
python3 -I -c '
import json,sys
d=json.load(open(sys.argv[1])); f=d["fields"]
print("=====",d["key"],"|",f["summary"],"|",f["status"]["name"],"|",(f["resolution"] or {}).get("name"),"|",f["created"][:10],"|",f["updated"][:10],"|",",".join(v["name"] for v in f["fixVersions"]))
for l in f.get("issuelinks",[]):
  o=l.get("outwardIssue") or l.get("inwardIssue"); print("  link:",l["type"]["name"],o["key"],o["fields"]["status"]["name"],o["fields"]["summary"][:80])
print("DESC:",(f.get("description") or "")[:int(sys.argv[2])])
for c in f["comment"]["comments"]:
  print("--",c["author"]["displayName"],c["created"][:10],":",c["body"][:int(sys.argv[3])].replace("\n"," "))
' $O/$k.json ${DL:-2500} ${CL:-600}
sleep 3.5
done
