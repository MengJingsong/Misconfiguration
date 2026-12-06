#!/bin/bash
# usage: issue.sh <KEY>   (read-only)
out=$HOME/writeup-hadoop/oom/OC-184/jira/$1.json
curl -s -G --max-time 60 "https://issues.apache.org/jira/rest/api/2/issue/$1" \
  --data-urlencode 'fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated' -o "$out"
sleep 3
