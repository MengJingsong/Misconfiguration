#!/bin/bash
# Stage-1 JIRA prior-art queries for hbase:B2 (read only). Usage: jq.sh <id> '<JQL>'
curl -s -G "https://issues.apache.org/jira/rest/api/2/search" --data-urlencode "jql=$2" \
  --data-urlencode "fields=key,summary,status,resolution,fixVersions" --data-urlencode "maxResults=30" -o "$1.json"
python3 -I -c "
import json,sys
d=json.load(open(sys.argv[1]+'.json'))
print(sys.argv[1], '| total', d.get('total'), '|', sys.argv[2])
for i in d.get('issues',[]):
  f=i['fields']; print('  ', i['key'], '|', f['summary'][:100], '|', f['status']['name'], '|', (f['resolution'] or {}).get('name'), '|', [v['name'] for v in f['fixVersions']])
" "$1" "$2"
sleep 3
