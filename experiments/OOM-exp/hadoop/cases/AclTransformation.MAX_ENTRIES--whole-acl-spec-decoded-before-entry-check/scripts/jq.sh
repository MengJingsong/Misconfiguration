#!/bin/bash
# Read-only JIRA search for OC-127 stage 1. Usage: jq.sh <outfile> '<JQL after the project clause>'
P='project in (HADOOP, HDFS, YARN, MAPREDUCE)'
curl -s -m 30 -G "https://issues.apache.org/jira/rest/api/2/search" \
  --data-urlencode "jql=$P AND $2" \
  --data-urlencode 'fields=summary,status,resolution,fixVersions,created' \
  --data-urlencode 'maxResults=100' -o "$1"
python3 -I -c "
import json,sys
d=json.load(open('$1'))
print('$1', d.get('total'), d.get('errorMessages',''))
for i in d.get('issues',[]): print('  ',i['key'],i['fields']['status']['name'],(i['fields']['resolution'] or {}).get('name'),'|',i['fields']['summary'][:110])
"
