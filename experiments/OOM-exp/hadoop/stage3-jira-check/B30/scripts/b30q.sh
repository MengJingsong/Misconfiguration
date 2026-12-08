#!/bin/bash
# usage: b30q.sh <outname> <jql-after-P>   (read-only JIRA search, stage 3-a B30, 2026-12-07)
P='project in (HADOOP, HDFS, YARN, MAPREDUCE) AND '
D=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/stage3-jira-check/B30
S=/tmp/claude-20001/-proj-misconfiguration-PG0-git-repos-Misconfiguration/793cdcd5-7e6d-5dc6-afbb-c672925a49bc/scratchpad/b30-3a
out=$D/$1.json
curl -s -G --max-time 60 -A 'jira-readonly-search' 'https://issues.apache.org/jira/rest/api/2/search' \
  --data-urlencode "jql=${P}($2)" --data-urlencode 'maxResults=60' \
  --data-urlencode 'fields=summary,status,resolution,created,fixVersions' -o "$out"
echo "$1|$2" >> $D/queries.log
python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print("##",sys.argv[2], d.get("total"), d.get("errorMessages","")); [print(" ",i["key"],"|",i["fields"]["status"]["name"],"|",(i["fields"]["resolution"] or {}).get("name"),"|",i["fields"]["created"][:10],"|",",".join(v["name"] for v in i["fields"]["fixVersions"]),"|",i["fields"]["summary"][:100]) for i in d.get("issues",[])]' "$out" "$1" | tee -a $S/search-out.txt
sleep 3.2
