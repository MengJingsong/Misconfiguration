#!/bin/bash
# usage: ji.sh <KEY>   (read-only JIRA issue fetch)
out=$HOME/writeup-hadoop/oom/OC-183/jira/$1.json
curl -s -G --max-time 60 "https://issues.apache.org/jira/rest/api/2/issue/$1" \
  --data-urlencode 'fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated' -o "$out"
python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); f=d["fields"]; print(sys.argv[2],"|",f["status"]["name"],"|",(f["resolution"] or {}).get("name"),"|",[v["name"] for v in f.get("fixVersions") or []],"|",f["created"][:10],"|",f["summary"]); print((f.get("description") or "")[:1500]); print("links:",[ (l.get("type",{}).get("name"), (l.get("outwardIssue") or l.get("inwardIssue") or {}).get("key")) for l in f.get("issuelinks") or []]); print("comments:",len(f["comment"]["comments"]))' "$out" "$1"
sleep 3
