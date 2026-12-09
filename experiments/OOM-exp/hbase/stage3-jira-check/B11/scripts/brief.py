import json,sys
d=json.load(open(sys.argv[1])); f=d["fields"]
lim=int(sys.argv[2]) if len(sys.argv)>2 else 800
print(d["key"],"|",f["summary"],"|",f["status"]["name"],"/",(f.get("resolution") or {}).get("name","Unresolved"),"| created",f["created"][:10],"| fix",[v["name"] for v in f.get("fixVersions",[])])
for l in f.get("issuelinks",[]):
  o=l.get("outwardIssue") or l.get("inwardIssue"); t=l["type"]["outward" if "outwardIssue" in l else "inward"]
  print("  link:",t,o["key"],o["fields"]["summary"][:90],"|",o["fields"]["status"]["name"])
print("DESC:",(f.get("description") or "")[:lim].replace("\r",""))
for c in f["comment"]["comments"]:
  a=c["author"]["displayName"]
  if a in ("Hudson","Hadoop QA","HBase QA","ASF GitHub Bot","Apache Yetus"): continue
  print("--",a,c["created"][:10],":",c["body"][:lim//2].replace("\r","").replace("\n"," "))
