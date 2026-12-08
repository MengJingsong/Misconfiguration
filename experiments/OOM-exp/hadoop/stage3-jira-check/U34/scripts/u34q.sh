#!/bin/bash
# usage: u34q.sh <outname> <jql-after-P>   (read-only JIRA search, stage 3-a U34, 2026-12-08)
P='project in (HADOOP, HDFS, YARN, MAPREDUCE) AND '
D=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/stage3-jira-check/U34
out=$D/$1.json
curl -s -G --max-time 60 -A 'oom-exp-reader/1.0' 'https://issues.apache.org/jira/rest/api/2/search' \
  --data-urlencode "jql=${P}($2)" --data-urlencode 'maxResults=60' \
  --data-urlencode 'fields=summary,status,resolution,created,fixVersions' -o "$out"
tot=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1])).get("total"))' "$out")
printf '%s\t%s\t%s\t%s\n' "$1" "$tot" "$(date -u +%FT%TZ)" "$2" >> $D/queries.tsv
python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print("##",sys.argv[2], d.get("total"), d.get("errorMessages","")); [print(" ",i["key"],"|",i["fields"]["status"]["name"],"|",(i["fields"]["resolution"] or {}).get("name"),"|",i["fields"]["created"][:10],"|",",".join(v["name"] for v in i["fields"]["fixVersions"]),"|",i["fields"]["summary"][:100]) for i in d.get("issues",[])]' "$out" "$1"
sleep 3.2
