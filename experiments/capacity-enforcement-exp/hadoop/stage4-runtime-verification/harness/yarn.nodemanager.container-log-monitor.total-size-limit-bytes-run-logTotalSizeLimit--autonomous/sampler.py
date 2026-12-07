#!/usr/bin/env python3
"""B3d usage sampler (A6). Every 0.5 s, sum regular-file lstat sizes under <logdir>/<app>/<container ending _000002>
in each log dir, recursing and skipping symlinks as FileUtil.getDU does. Stops when <stopfile> exists.
Usage: sampler.py <out.csv> <stopfile> <logdir1> <logdir2> [...]
       sampler.py --once <logdir1> <logdir2> ...   (prints one row for the current/only shell container)"""
import glob, os, stat, sys, time, datetime


def getdu(p):
    try:
        st = os.lstat(p)
    except FileNotFoundError:
        return 0
    if stat.S_ISLNK(st.st_mode):
        return 0
    if not stat.S_ISDIR(st.st_mode):
        return st.st_size
    total = 0
    try:
        names = os.listdir(p)
    except FileNotFoundError:
        return 0
    for n in names:
        total += getdu(os.path.join(p, n))
    return total


def row(dirs):
    vals = []
    cid = ""
    for d in dirs:
        cs = sorted(glob.glob(os.path.join(d, "application_*", "container_*_000002")))
        if cs:
            cid = os.path.basename(cs[-1])
        vals.append(sum(getdu(c) for c in cs))
    now = time.time()
    utc = datetime.datetime.utcfromtimestamp(now).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]
    return "%.3f,%s,%s,%s,%d" % (now, utc, cid, ",".join(str(v) for v in vals), sum(vals))


if sys.argv[1] == "--once":
    print(row(sys.argv[2:]))
    sys.exit(0)
out, stop, dirs = sys.argv[1], sys.argv[2], sys.argv[3:]
with open(out, "w") as f:
    f.write("epoch,utc,container," + ",".join("dir%d" % (i + 1) for i in range(len(dirs))) + ",total\n")
    while not os.path.exists(stop):
        t0 = time.time()
        f.write(row(dirs) + "\n")
        f.flush()
        time.sleep(max(0.0, 0.5 - (time.time() - t0)))
