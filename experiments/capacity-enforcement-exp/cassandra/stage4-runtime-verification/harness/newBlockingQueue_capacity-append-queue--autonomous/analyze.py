#!/usr/bin/env python3
# o181 cluster tier, B3e step 3: per-arm baseline/peak/delta and probe readings. usage: python3 -I analyze.py <results dir> <arm>...
import sys, os, re, statistics
R = sys.argv[1]
def num(x):
    try: return float(x)
    except: return None
print("arm\tloader_exit\tload_s\tnmt_base_MiB\tnmt_peak_MiB\tnmt_delta_MiB\tnio_base_MiB\tnio_peak_MiB\tnio_delta_MiB\tnet_base_MiB\tnet_peak_MiB\tnet_delta_MiB\trss_delta_MiB\tmax_live\tmax_queued_bytes\tmax_queue_size\tise\tsettings\tqueue_full\tlive_space")
for A in sys.argv[2:]:
    d = os.path.join(R, A)
    ls = int(open(os.path.join(d, "load_start")).read()); le = int(open(os.path.join(d, "load_end")).read())
    rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(d, "samples.tsv"))][1:]
    def col(i, scale):
        pre = [num(r[i]) for r in rows if int(r[0]) < ls and len(r) > i and num(r[i]) is not None]
        win = [num(r[i]) for r in rows if ls <= int(r[0]) <= le + 15 and len(r) > i and num(r[i]) is not None]
        if not pre or not win: return (None, None, None)
        b = statistics.median(pre) * scale; p = max(win) * scale
        return (b, p, p - b)
    nmt = col(1, 1/1024); rss = col(2, 1/1024)
    nio = col(5, 1/2**20)
    # networking pool: UsedSize + OverflowSize per sample
    pre = [num(r[3]) + num(r[4]) for r in rows if int(r[0]) < ls and len(r) > 4 and num(r[3]) is not None and num(r[4]) is not None]
    win = [num(r[3]) + num(r[4]) for r in rows if ls <= int(r[0]) <= le + 15 and len(r) > 4 and num(r[3]) is not None and num(r[4]) is not None]
    net = (statistics.median(pre)/2**20, max(win)/2**20, (max(win)-statistics.median(pre))/2**20) if pre and win else (None,)*3
    probe = [l for l in open(os.path.join(d, "system.log"), errors="replace") if "[asip-probe]" in l]
    maxlive = max([int(m.group(1)) for l in probe for m in [re.search(r"live=(-?\d+)", l)] if m], default=None)
    last = probe[-1] if probe else ""
    g = lambda k: (re.search(k + r"=(\S+)", last).group(1) if re.search(k + r"=(\S+)", last) else "n/a")
    ts = open(os.path.join(d, "tablestats.txt")).read(); m = re.search(r"Space used \(live\): (\d+)", ts)
    f = lambda t: "n/a" if t[0] is None else "%.1f" % t
    out = [A, open(os.path.join(d, "loader_exit")).read().strip(), str(le - ls),
           *(f((x,)) for x in nmt), *(f((x,)) for x in nio), *(f((x,)) for x in net), f((rss[2],)),
           str(maxlive), g("max_queued_bytes"), g("max_queue_size"), g("ise"),
           "capacity=%s,autoread=%s,sleep_ms=%s" % (g("capacity"), g("autoread"), g("sleep_ms")),
           open(os.path.join(d, "queue_full_count")).read().strip(), m.group(1) if m else "n/a"]
    print("\t".join(out))
