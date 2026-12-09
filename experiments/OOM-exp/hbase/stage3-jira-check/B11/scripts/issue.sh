#!/bin/bash
OUT=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hbase/stage3-jira-check/B11
for k in "$@"; do
sleep 3
curl -s --max-time 60 -o "$OUT/$k.json" "https://issues.apache.org/jira/rest/api/2/issue/$k?fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated"
echo -e "$(date -u +%FT%TZ)\tissue\t$k" >> "$OUT/queries.log"
done
