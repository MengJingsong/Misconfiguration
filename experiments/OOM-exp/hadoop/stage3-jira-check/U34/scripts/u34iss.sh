#!/bin/bash
# usage: [PAT=<regex>] u34iss.sh <KEY>...   (read-only JIRA issue read, stage 3-a U34, 2026-12-08)
D=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/stage3-jira-check/U34
for k in "$@"; do
curl -s --max-time 60 -A 'oom-exp-reader/1.0' "https://issues.apache.org/jira/rest/api/2/issue/$k?fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated" -o $D/$k.json
python3 -I $D/scripts/u34show.py $D/$k.json "${PAT:-.}"
sleep 3.2
done
