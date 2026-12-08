#!/bin/bash
# usage: q.sh <outname> <jql-inside-P-AND-()>   (read-only JIRA search, stage 3-a B8, 2026-12-07)
P='project in (HADOOP, HDFS, YARN, MAPREDUCE) AND '
D=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/stage3-jira-check/B8
out=$D/$1.json
curl -s -G --max-time 60 -A 'jira-readonly-search' 'https://issues.apache.org/jira/rest/api/2/search' \
  --data-urlencode "jql=${P}($2)" --data-urlencode 'maxResults=60' \
  --data-urlencode 'fields=summary,status,resolution,created,fixVersions' -o "$out"
echo "$1|$2" >> /tmp/claude-20001/-proj-misconfiguration-PG0-git-repos-Misconfiguration/793cdcd5-7e6d-5dc6-afbb-c672925a49bc/scratchpad/b8-3a-mUcwqm/queries.log
python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print("##",sys.argv[2], d.get("total"), d.get("errorMessages",""))' "$out" "$1"
sleep 3.5
