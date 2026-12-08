#!/usr/bin/env python3
"""Stage-4 o40 cluster sampler (B3d as amended A5). Adapted from the o35 sampler.
Usage: sample.py once <label> <cachefile|-> <rs-pidfile>     -> one key=value line
       sample.py loop <secs> <cachefile|-> <rs-pidfile>      -> TSV rows until killed (header first)
       sample.py bean                                         -> the full RegionServer sub=Server bean (JSON)
Reads: cache file physical bytes (st_blocks*512) and apparent size (os.stat), RegionServer JMX (info port 16131)
l2Cache* and blockCache* from sub=Server (values are refreshed by the metrics system about every 10 s), and VmRSS.
Missing values print NA."""
import json, os, sys, time, urllib.request

PORT = 16131
SRV = "Hadoop:service=HBase,name=RegionServer,sub=Server"
KEYS = ["l2CacheSize", "l2CacheFreeSize", "l2CacheCount", "l2CacheEvictionCount", "blockCacheFailedInsertionCount",
        "l2CacheMissCount", "l2CacheHitCount", "blockCacheCount", "regionCount", "storeFileCount", "storeFileSize"]


def jmx(qry):
    try:
        with urllib.request.urlopen("http://localhost:%d/jmx?qry=%s" % (PORT, qry), timeout=5) as r:
            beans = json.load(r).get("beans", [])
            return beans[0] if beans else {}
    except Exception:
        return {}


def fstat(path):
    if path == "-" or not os.path.exists(path):
        return "NA", "NA"
    s = os.stat(path)
    return str(s.st_blocks * 512), str(s.st_size)


def rss(pidfile):
    try:
        pid = open(pidfile).read().strip()
        for line in open("/proc/%s/status" % pid):
            if line.startswith("VmRSS:"):
                return str(int(line.split()[1]) * 1024)
    except Exception:
        pass
    return "NA"


def row(path, pidfile):
    phys, app = fstat(path)
    s = jmx(SRV)
    vals = [("epoch", "%.3f" % time.time()), ("physical", phys), ("apparent", app)]
    vals += [(k, str(s.get(k, "NA"))) for k in KEYS]
    vals += [("rssBytes", rss(pidfile))]
    return vals


def main():
    mode = sys.argv[1]
    if mode == "once":
        label, path, pidfile = sys.argv[2], sys.argv[3], sys.argv[4]
        print("READING %s %s" % (label, " ".join("%s=%s" % kv for kv in row(path, pidfile))), flush=True)
    elif mode == "bean":
        print(json.dumps(jmx(SRV), indent=1, sort_keys=True))
    elif mode == "loop":
        secs, path, pidfile = float(sys.argv[2]), sys.argv[3], sys.argv[4]
        first = True
        while True:
            r = row(path, pidfile)
            if first:
                print("\t".join(k for k, _ in r), flush=True)
                first = False
            print("\t".join(v for _, v in r), flush=True)
            time.sleep(secs)


if __name__ == "__main__":
    main()
