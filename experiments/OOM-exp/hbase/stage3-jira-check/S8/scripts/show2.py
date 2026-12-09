import json,sys
lim=int(sys.argv[1]); maxc=int(sys.argv[2])
for k in sys.argv[3:]:
    d=json.load(open(k+".json")); f=d["fields"]
    print(d["key"],"|",f["summary"],"|",f["status"]["name"],"/",(f.get("resolution") or {}).get("name","Unresolved"),"| created",f["created"][:10],"| updated",f["updated"][:10],"| fix",[v["name"] for v in f.get("fixVersions",[])])
    for l in f.get("issuelinks",[]):
        o=l.get("outwardIssue") or l.get("inwardIssue"); t=l["type"]["outward" if "outwardIssue" in l else "inward"]
        print("  link:",t,o["key"],o["fields"]["summary"][:80],"|",o["fields"]["status"]["name"])
    print("DESC:",(f.get("description") or "")[:lim*2])
    n=0
    for c in f["comment"]["comments"]:
        a=c["author"]["displayName"]
        if a in ("Hadoop QA","Hudson","HBase QA","ASF GitHub Bot","Apache HBase Bot","Apache Spark"): continue
        print("--",a,c["created"][:10],":",c["body"][:lim].replace("\r",""))
        n+=1
        if n>=maxc: break
    print("=========")
