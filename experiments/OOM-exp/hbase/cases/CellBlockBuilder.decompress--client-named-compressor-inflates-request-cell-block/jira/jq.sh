#!/bin/bash
# usage: jq.sh <name> <jql>   (read-only JIRA search; caller sleeps between calls)
n=$1; shift
curl -s -m 60 -G 'https://issues.apache.org/jira/rest/api/2/search' --data-urlencode "jql=$1" \
  --data-urlencode 'fields=summary,status,resolution,created,fixVersions' --data-urlencode 'maxResults=100' -o "$n.json"
python3 -I -c "
import json,sys
d=json.load(open('$n.json'))
print('$n', 'total=',d.get('total'), '|', sys.argv[1])
for i in d.get('issues',[]):
  f=i['fields']; print('  ',i['key'],f['status']['name'],(f['resolution'] or {}).get('name'),f['created'][:10],f['summary'][:110])
print(d.get('errorMessages',''))
" "$1"
