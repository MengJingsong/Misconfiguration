#!/bin/bash
# (copied from U12 scripts/jq.sh) usage: jq.sh <name> <jql>   (read-only JIRA search, saves JSON)
n=$1; shift
curl -s -m 60 -G "https://issues.apache.org/jira/rest/api/2/search" --data-urlencode "jql=$1" --data-urlencode "fields=summary,status,resolution,fixVersions,created" --data-urlencode "maxResults=50" -o "$n.json"
python3 -I -c "
import json,sys
d=json.load(open('$n.json'))
print('$n', d.get('total'), '|', '$1')
for i in d.get('issues',[]):
  f=i['fields']; print('  ',i['key'],'|',f['summary'][:110],'|',f['status']['name'],'|',(f['resolution'] or {}).get('name'),'|',f['created'][:10])
" 2>&1 | head -40
sleep 3
