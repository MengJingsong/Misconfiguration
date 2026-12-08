#!/bin/bash
D=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/stage3-jira-check/B8
out=$D/$1.json
curl -s -G --max-time 60 -A 'jira-readonly-search' "https://issues.apache.org/jira/rest/api/2/issue/$1" \
  --data-urlencode 'fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated' -o "$out"
python3 -I -c '
import json,sys
d=json.load(open(sys.argv[1])); f=d["fields"]
print(sys.argv[2],"|",f["status"]["name"],"|",(f["resolution"] or {}).get("name"),"|",[v["name"] for v in f.get("fixVersions") or []],"|",f["created"][:10],"|",f["updated"][:10],"|",f["summary"])
print((f.get("description") or "")[:int(sys.argv[3])])
print("links:",[ (l.get("type",{}).get("name"), (l.get("outwardIssue") or l.get("inwardIssue") or {}).get("key"), (l.get("outwardIssue") or l.get("inwardIssue") or {}).get("fields",{}).get("summary")) for l in f.get("issuelinks") or []])
cs=f["comment"]["comments"]; print("comments:",len(cs))
for c in cs: print("--",c["author"]["displayName"],c["created"][:10],":",c["body"][:int(sys.argv[4])].replace("\n"," "))
' "$out" "$1" "${2:-2500}" "${3:-400}"
sleep 3.5
