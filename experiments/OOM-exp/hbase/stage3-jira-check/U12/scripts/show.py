import json,sys,re
d=json.load(open(sys.argv[1])); f=d["fields"]
lim=int(sys.argv[2]) if len(sys.argv)>2 else 3000
print(d["key"],"|",f["summary"],"|",f["status"]["name"],"/",(f.get("resolution") or {}).get("name","Unresolved"),"| created",f["created"][:10],"| updated",f["updated"][:10],"| fix",[v["name"] for v in f.get("fixVersions",[])])
for l in f.get("issuelinks",[]):
  o=l.get("outwardIssue") or l.get("inwardIssue"); t=l["type"]["outward" if "outwardIssue" in l else "inward"]
  print("  link:",t,o["key"],o["fields"]["summary"][:90],"|",o["fields"]["status"]["name"])
print("DESC:",(f.get("description") or "")[:lim])
for c in f["comment"]["comments"]:
  print("--",c["author"]["displayName"],c["created"][:10],":",c["body"][:lim].replace("\r",""))
