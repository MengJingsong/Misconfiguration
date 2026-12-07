#!/bin/bash
# usage: ji.sh <KEY>   (read-only JIRA issue fetch; nothing is posted) -> <case>/jira/<KEY>.json
out=$(cd "$(dirname "$0")/.." && pwd)/jira/$1.json
curl -s --max-time 60 "https://issues.apache.org/jira/rest/api/2/issue/$1?fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated" -o "$out"
python3 -I -c 'import json,sys; f=json.load(open(sys.argv[1]))["fields"]; print(sys.argv[2], "|", f["status"]["name"], "|", (f["resolution"] or {}).get("name"), "|", [v["name"] for v in f["fixVersions"]], "|", f["summary"])' "$out" "$1"
sleep 3
