import json,sys,re
d=json.load(open(sys.argv[1]));f=d["fields"]
pat=sys.argv[2] if len(sys.argv)>2 else r"."
print("=====",d["key"],f["summary"],"|",f["status"]["name"],"|",(f["resolution"] or {}).get("name"),"|",f["created"][:10],"|",f["updated"][:10],"|",[v["name"] for v in f["fixVersions"]])
print("DESC:",(f["description"] or "")[:1000].replace("\n"," "))
cs=[c for c in f["comment"]["comments"] if c["author"]["displayName"] not in ("Hudson","Hadoop QA","ASF GitHub Bot","genericqa")]
print("ncomments",len(f["comment"]["comments"]))
for c in cs:
  b=c["body"]
  if re.search(pat,b,re.I): print("--",c["author"]["displayName"],c["created"][:10],":",b[:500].replace("\n"," "))
for l in f["issuelinks"]:
  o=l.get("outwardIssue") or l.get("inwardIssue"); print("LINK",l["type"]["name"],o["key"],o["fields"]["status"]["name"],o["fields"]["summary"])
