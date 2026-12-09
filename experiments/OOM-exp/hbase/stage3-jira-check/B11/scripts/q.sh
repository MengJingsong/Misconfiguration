#!/bin/bash
# usage: q.sh <id> <jql-inside-project-clause>
OUT=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hbase/stage3-jira-check/B11
id=$1; shift
jql="project = HBASE AND ($1)"
enc=$(python3 -I -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))' "$jql")
sleep 3
curl -s --max-time 60 -o "$OUT/$id.json" "https://issues.apache.org/jira/rest/api/2/search?jql=$enc&maxResults=100&fields=summary,status,resolution,created,fixVersions"
tot=$(python3 -I -c 'import json,sys;d=json.load(open(sys.argv[1]));print(d.get("total","ERR"))' "$OUT/$id.json" 2>/dev/null || echo ERR)
echo -e "$(date -u +%FT%TZ)\t$id\t$tot\t$jql" >> "$OUT/queries.log"
echo "== $id total=$tot :: $jql"
python3 -I -c '
import json,sys
d=json.load(open(sys.argv[1]))
for i in d.get("issues",[]):
  f=i["fields"]; r=(f.get("resolution") or {}).get("name","Unresolved")
  print(" ",i["key"],"|",f["status"]["name"],"/",r,"|",f["created"][:10],"|",f["summary"][:110])
' "$OUT/$id.json" 2>/dev/null | head -${LIMIT:-40}
