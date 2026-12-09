# Read-only JIRA issue reader (hbase:B4 stage 1, 2026-12-09). Usage: python3 -I ji.py HBASE-1 HBASE-2 ...
import json,sys,urllib.request,time
for k in sys.argv[1:]:
    url="https://issues.apache.org/jira/rest/api/2/issue/%s?fields=summary,description,comment,resolution,fixVersions,issuelinks,status,created,updated,versions"%k
    d=json.load(urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"research-client"}),timeout=60))
    f=d["fields"]
    print("=====",k,"|",f["summary"],"|",f["status"]["name"],"|",(f["resolution"] or {}).get("name"),"| fix:",[v["name"] for v in f.get("fixVersions") or []],"| affects:",[v["name"] for v in f.get("versions") or []],"|",f["created"][:10],"->",f["updated"][:10])
    print((f.get("description") or "")[:2500])
    for c in (f.get("comment") or {}).get("comments",[])[:12]:
        print("  --",c["author"]["displayName"],c["created"][:10],":",(c["body"] or "")[:600].replace("\n"," "))
    for l in f.get("issuelinks") or []:
        o=l.get("outwardIssue") or l.get("inwardIssue"); print("  link:",l["type"]["name"],o["key"],o["fields"]["summary"][:90])
    sys.stdout.flush(); time.sleep(2.5)
