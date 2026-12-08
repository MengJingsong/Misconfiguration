#!/bin/bash
# usage: b10q.sh <outdir> <tsv: name<TAB>jql-inside-P-AND-()>  read-only JIRA search, stage 3-a B10, 2026-12-07
P='project in (HADOOP, HDFS, YARN, MAPREDUCE) AND '
while IFS=$'\t' read -r n j; do
  curl -s -G --max-time 60 -A 'jira-readonly-search' 'https://issues.apache.org/jira/rest/api/2/search' \
    --data-urlencode "jql=${P}(${j})" --data-urlencode 'maxResults=60' \
    --data-urlencode 'fields=summary,status,resolution,created,fixVersions' -o "$1/$n.json"
  sleep 3.5
done < "$2"
