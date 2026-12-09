# Read-only JIRA search (hbase:B4 stage 1, 2026-12-09). Usage: python3 -I jq.py queries.txt
# One JQL per line; prints hit count and up to 15 issues per query; requests >= 2.5 s apart.
import json,sys,urllib.request,urllib.parse,time
qs=[l.strip() for l in open(sys.argv[1]) if l.strip()]
for q in qs:
    url="https://issues.apache.org/jira/rest/api/2/search?"+urllib.parse.urlencode({"jql":q,"maxResults":"15","fields":"summary,status,resolution,fixVersions,created"})
    try:
        d=json.load(urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"research-client"}),timeout=60))
        print("Q:",q,"| hits:",d.get("total"))
        for i in d.get("issues",[]):
            f=i["fields"]; print("   ",i["key"],"|",f["summary"][:110],"|",f["status"]["name"],"|",(f["resolution"] or {}).get("name"),"|",",".join(v["name"] for v in f.get("fixVersions") or []),"|",f["created"][:10])
    except Exception as e:
        print("Q:",q,"| ERROR",e)
    sys.stdout.flush(); time.sleep(2.5)
