#!/bin/bash
# usage: issue.sh KEY  (read-only JIRA issue fetch)
out=$HOME/writeup-hadoop/oom/OC-151/jira/$1.json
curl -s --max-time 60 "https://issues.apache.org/jira/rest/api/2/issue/$1?fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated" -o "$out"
python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); f=d["fields"]; print(sys.argv[2],"|",f["status"]["name"],"|",(f["resolution"] or {}).get("name"),"|",[v["name"] for v in f["fixVersions"]],"|",f["summary"]); print("  DESC:", (f.get("description") or "")[:1500].replace("\n"," ")); print("  NCOMMENTS:", f["comment"]["total"]); print("  LINKS:", [(l["type"]["name"], (l.get("outwardIssue") or l.get("inwardIssue"))["key"]) for l in f["issuelinks"]])' "$out" "$1"
sleep 3
