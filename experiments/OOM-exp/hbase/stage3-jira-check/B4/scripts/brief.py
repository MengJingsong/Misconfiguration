import json,sys
d=json.load(open(sys.argv[1])); f=d["fields"]
dl=int(sys.argv[2]) if len(sys.argv)>2 else 800; cl=int(sys.argv[3]) if len(sys.argv)>3 else 300
print(d["key"],"|",f["summary"],"|",f["status"]["name"],"/",(f.get("resolution") or {}).get("name","Unresolved"),"| created",f["created"][:10],"| fix",[v["name"] for v in f.get("fixVersions",[])])
for l in f.get("issuelinks",[]):
  o=l.get("outwardIssue") or l.get("inwardIssue"); t=l["type"]["outward" if "outwardIssue" in l else "inward"]
  print("  link:",t,o["key"],o["fields"]["summary"][:80],"|",o["fields"]["status"]["name"])
print("DESC:",(f.get("description") or "")[:dl].replace("\r",""))
for c in f["comment"]["comments"]:
  a=c["author"]["displayName"]; b=c["body"]
  if a in("Hudson","Hadoop QA","HBase QA","ASF GitHub Bot","Apache Yetus") or "Integrated in" in b[:200] or "Results for branch" in b[:100]: continue
  print("--",a,c["created"][:10],":",b[:cl].replace("\r","").replace("\n"," "))
