#!/bin/bash
# usage: jq.sh <outname> <jql-after-P>   (read-only JIRA search; nothing is posted)
# Writes <case>/jira/<outname>.json next to this script's folder and prints the hit count and the hits.
P='project in (HADOOP, HDFS, YARN, MAPREDUCE) AND '
out=$(cd "$(dirname "$0")/.." && pwd)/jira/$1.json
curl -s -G --max-time 60 'https://issues.apache.org/jira/rest/api/2/search' \
  --data-urlencode "jql=${P}($2)" --data-urlencode 'maxResults=50' \
  --data-urlencode 'fields=summary,status,resolution,created,fixVersions' -o "$out"
python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(sys.argv[2], d.get("total"), d.get("errorMessages","")); [print(" ",i["key"],"|",i["fields"]["status"]["name"],"|",(i["fields"]["resolution"] or {}).get("name"),"|",i["fields"]["created"][:10],"|",i["fields"]["summary"][:110]) for i in d.get("issues",[])]' "$out" "$1"
sleep 3
