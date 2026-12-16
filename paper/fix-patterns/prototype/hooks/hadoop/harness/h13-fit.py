#!/usr/bin/env python3
"""A18 F2 measurement for the H-B13 D1 listing charge (owner ruling 2026-12-16).

Parses a STOCK NodeManager heap dump (HPROF, JDK 8) taken during an H-B13 listing, measures for every listed entry
(root class, default RawLocalFileSystem$DeprecatedRawLocalFileStatus) the bytes of its exclusive object graph, and
fits   bytes = shell + perchar x chars   where chars = length of the entry's path string (FileStatus.path ->
Path.uri -> URI.path, i.e. parent path + "/" + name; the same quantity the hook uses: localf.getPath().length() + 1 +
name.length()). Writes {"shell": int, "perchar": float, ...} to the JSON file given with --out; the run scripts pass
them as H13_SHELL / H13_PERCHAR (-Da18.h13.shell / -Da18.h13.perchar).

Graph and sizes:
  * From each root, references are followed only into objects of the followed classes (--follow; default the
    FileStatus classes, org.apache.hadoop.fs.Path, java.net.URI, java.lang.String,
    org.apache.hadoop.fs.permission.FsPermission) and into primitive arrays. Other referenced objects are not
    followed or counted; the number of such references is reported ("unfollowed_refs").
  * An object counts for a root only if no other root reaches it (exclusive bytes); objects reached by two or
    more roots (shared owner/group strings, enum constants, ...) are reported as "shared_bytes" and not charged.
  * Sizes are HotSpot 64-bit with compressed oops (the ledger's Sizes model): instance = align8(12 + fields, refs
    4 B), array = align8(16 + n x element). The array of references holding the entries (array(4n)) is not part
    of the per-entry bytes (the hook charges it separately).
Names array (reported, not in the primary values): during the listing the NM also holds FileUtil.list's String[]
of names, which is not part of the FileStatus graph. If the dump holds a String[] with at least as many elements as
there are roots, its bytes per name (4 B slot + String + char[], not reached from any root) are fitted against the
name length and reported as "names" and as "with_names" {shell, perchar} in the same path-length form (the parent
path length P is read from the first root's path).
The fit needs at least two distinct path lengths: create the listing with mixed name lengths (h13-measure.sh,
mkfiles.py lens argument). With one length only, the script fails unless --perchar is given (then only shell is
fitted).

Usage: h13-fit.py <dump.hprof> --out h13.json [--root CLASS] [--follow CLASS ...] [--perchar K] [--max-roots N]
Pure Python 3, no third-party modules; memory about 100 B per followed object (run on the node with the dump).
"""
import argparse, hashlib, json, mmap, os, struct, sys, time
from collections import Counter, defaultdict

T_SIZE = {2: None, 4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}  # 2 = object (id size)
T_HEAP = {4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}            # primitive sizes in the heap
PRIM_NAME = {4: "[Z", 5: "[C", 6: "[F", 7: "[D", 8: "[B", 9: "[S", 10: "[I", 11: "[J"}
DEFAULT_FOLLOW = ["org.apache.hadoop.fs.Path", "java.net.URI", "java.lang.String",
                  "org.apache.hadoop.fs.permission.FsPermission"]
DEFAULT_ROOT = "org.apache.hadoop.fs.RawLocalFileSystem$DeprecatedRawLocalFileStatus"


def align8(n):
    return (n + 7) & ~7


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dump")
    ap.add_argument("--out", required=True)
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--follow", nargs="*", default=None,
                    help="followed classes besides every class whose name contains 'FileStatus'")
    ap.add_argument("--perchar", type=float, default=None, help="fix perchar, fit shell only")
    ap.add_argument("--max-roots", type=int, default=0, help="use at most N roots (0 = all)")
    a = ap.parse_args()
    follow_names = set(DEFAULT_FOLLOW if a.follow is None else a.follow)
    t0 = time.time()

    f = open(a.dump, "rb")
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    end = mm.find(b"\0")
    header = mm[:end].decode()
    pos = end + 1
    idsz = struct.unpack_from(">I", mm, pos)[0]
    pos += 12
    if idsz not in (4, 8):
        sys.exit("unsupported id size %d" % idsz)
    idfmt = ">I" if idsz == 4 else ">Q"
    T_SIZE[2] = idsz

    def rid(p):
        return struct.unpack_from(idfmt, mm, p)[0]

    strings = {}          # string id -> text (class and field names only are looked up)
    class_name_id = {}    # class object id -> name string id
    classes = {}          # class id -> (super id, [(name id, type)] own instance fields)
    objs = {}             # followed instance id -> (class id, data offset)
    prims = {}            # primitive array id -> (type, length)
    roots = []            # instance ids of the root class
    followed_cids = set()
    root_cid = None
    pending = []
    objarrays = []        # (id, length, element class id, element offset) of object arrays with >= 1000 elements          # instances seen before their class could be classified (not expected with HotSpot)

    def cname(cid):
        nid = class_name_id.get(cid)
        return strings.get(nid, "?").replace("/", ".") if nid is not None else "?"

    def classify(cid):
        nonlocal root_cid
        n = cname(cid)
        if n == a.root:
            root_cid = cid
        if "FileStatus" in n or n in follow_names:
            followed_cids.add(cid)

    size = len(mm)
    while pos < size:
        tag = mm[pos]
        ln = struct.unpack_from(">I", mm, pos + 5)[0]
        body = pos + 9
        pos = body + ln
        if tag == 0x01:
            sid = rid(body)
            strings[sid] = mm[body + idsz:body + ln].decode("utf-8", "replace")
        elif tag == 0x02:
            cid = rid(body + 4)
            class_name_id[cid] = rid(body + 8 + idsz)
            classify(cid)
        elif tag in (0x0C, 0x1C):
            p, e = body, body + ln
            while p < e:
                st = mm[p]
                p += 1
                if st == 0x21:   # INSTANCE_DUMP
                    oid = rid(p)
                    cid = rid(p + idsz + 4)
                    nb = struct.unpack_from(">I", mm, p + 2 * idsz + 4)[0]
                    data = p + 2 * idsz + 8
                    if cid in followed_cids:
                        objs[oid] = (cid, data)
                        if cid == root_cid:
                            roots.append(oid)
                    elif cid not in class_name_id:
                        pending.append((oid, cid, data))
                    p = data + nb
                elif st == 0x23:  # PRIM_ARRAY_DUMP
                    oid = rid(p)
                    n, t = struct.unpack_from(">IB", mm, p + idsz + 4)
                    prims[oid] = (t, n, p + idsz + 9)
                    p += idsz + 9 + n * T_HEAP[t]
                elif st == 0x22:  # OBJ_ARRAY_DUMP
                    n = struct.unpack_from(">I", mm, p + idsz + 4)[0]
                    if n >= 1000:
                        objarrays.append((rid(p), n, rid(p + idsz + 8), p + 2 * idsz + 8))
                    p += 2 * idsz + 8 + n * idsz
                elif st == 0x20:  # CLASS_DUMP
                    cid = rid(p)
                    sup = rid(p + idsz + 4)
                    q = p + 7 * idsz + 4 + 4
                    ncp = struct.unpack_from(">H", mm, q)[0]
                    q += 2
                    for _ in range(ncp):
                        t = mm[q + 2]
                        q += 3 + T_SIZE[t]
                    nst = struct.unpack_from(">H", mm, q)[0]
                    q += 2
                    for _ in range(nst):
                        t = mm[q + idsz]
                        q += idsz + 1 + T_SIZE[t]
                    nin = struct.unpack_from(">H", mm, q)[0]
                    q += 2
                    fields = []
                    for _ in range(nin):
                        fields.append((rid(q), mm[q + idsz]))
                        q += idsz + 1
                    classes[cid] = (sup, fields)
                    p = q
                elif st in (0xFF, 0x05, 0x07):
                    p += idsz
                elif st == 0x01:
                    p += 2 * idsz
                elif st in (0x02, 0x03, 0x08):
                    p += idsz + 8
                elif st in (0x04, 0x06):
                    p += idsz + 4
                else:
                    sys.exit("unknown heap sub-record 0x%02x at %d" % (st, p - 1))
    for oid, cid, data in pending:
        if cid in followed_cids:
            objs[oid] = (cid, data)
            if cid == root_cid:
                roots.append(oid)
    if root_cid is None or not roots:
        sys.exit("no instances of root class %s in the dump" % a.root)
    t_parse = time.time() - t0

    # field layouts: list of (name, type, offset in instance data) over the class chain (own fields first)
    layout_cache, shallow_cache = {}, {}

    def layout(cid):
        if cid in layout_cache:
            return layout_cache[cid]
        out, off, heap_bytes, c = [], 0, 0, cid
        while c and c in classes:
            sup, fields = classes[c]
            for nid, t in fields:
                out.append((strings.get(nid, "?"), t, off))
                off += T_SIZE[t]
                heap_bytes += 4 if t == 2 else T_HEAP[t]
            c = sup
        layout_cache[cid] = out
        shallow_cache[cid] = align8(12 + heap_bytes)
        return out

    def refs(oid):
        cid, data = objs[oid]
        for name, t, off in layout(cid):
            if t == 2:
                r = rid(data + off)
                if r:
                    yield name, r

    def field(oid, fname):
        if oid not in objs:
            return None
        for name, r in refs(oid):
            if name == fname:
                return r
        return None

    def osize(oid):
        if oid in objs:
            layout(objs[oid][0])
            return shallow_cache[objs[oid][0]]
        t, n, _ = prims[oid]
        return align8(16 + n * T_HEAP[t])

    if a.max_roots and len(roots) > a.max_roots:
        roots = roots[:a.max_roots]
    reach = {}
    count = Counter()
    not_followed = Counter()
    for r in roots:
        seen, stack = {r}, [r]
        while stack:
            o = stack.pop()
            if o not in objs:
                continue
            for _, x in refs(o):
                if x in seen:
                    continue
                if x in objs or x in prims:
                    seen.add(x)
                    stack.append(x)
                else:
                    not_followed["(unfollowed id)"] += 1
        reach[r] = seen
        for o in seen:
            count[o] += 1

    xs, ys, skipped = [], [], 0
    shared = set()
    for r in roots:
        y = 0
        for o in reach[r]:
            if count[o] == 1:
                y += osize(o)
            else:
                shared.add(o)
        path = field(r, "path")
        uri = field(path, "uri") if path else None
        ps = field(uri, "path") if uri else None
        val = field(ps, "value") if ps else None
        if val is None or val not in prims:
            skipped += 1
            continue
        xs.append(prims[val][1])
        ys.append(y)
    n = len(xs)
    if n == 0:
        sys.exit("no root with a resolvable path string (FileStatus.path.uri.path.value)")
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if a.perchar is not None:
        k = a.perchar
    elif sxx == 0:
        sys.exit("all %d entries have path length %d: no per-char fit possible; list mixed name lengths "
                 "(mkfiles.py lens) or pass --perchar" % (n, xs[0]))
    else:
        k = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    shell = my - k * mx
    res = [y - (shell + k * x) for x, y in zip(xs, ys)]

    def ols(xv, yv):
        m1, m2 = sum(xv) / len(xv), sum(yv) / len(yv)
        sx = sum((u - m1) ** 2 for u in xv)
        b = sum((u - m1) * (v - m2) for u, v in zip(xv, yv)) / sx if sx else 0.0
        return m2 - b * m1, b

    # names array (FileUtil.list) if present: not reached from any root
    names = None
    # OBJ_ARRAY_DUMP carries the array class ([Ljava.lang.String;), not the element class
    sarr_cid = next((c for c in class_name_id if cname(c) == "[Ljava.lang.String;"), None)
    cands = [o for o in objarrays if o[2] == sarr_cid and o[1] >= len(roots)]
    if cands:
        aid, an, _, aoff = max(cands, key=lambda o: o[1])
        lx, ly = [], []
        for i in range(an):
            sid = rid(aoff + i * idsz)
            if not sid or sid not in objs or count[sid]:
                continue
            val = field(sid, "value")
            if val is None or val not in prims or count[val]:
                continue
            lx.append(prims[val][1])
            ly.append(4 + osize(sid) + osize(val))
        if lx:
            a_n, b_n = ols(lx, ly)
            # parent path length P from the first resolvable root: last '/' in its path chars
            r0 = roots[0]
            pv = field(field(field(field(r0, "path"), "uri"), "path"), "value")
            t, pn, poff = prims[pv]
            chars = mm[poff:poff + 2 * pn].decode("utf-16-be")
            P = chars.rfind("/")
            names = {"array_length": an, "n_names": len(lx), "shell": a_n, "perchar_name": b_n,
                     "parent_path_length": P,
                     "with_names": {"shell": int(round(shell + a_n - b_n * (P + 1))),
                                    "perchar": round(k + b_n, 4)}}
    syy = sum((y - my) ** 2 for y in ys)
    r2 = 1 - sum(e * e for e in res) / syy if syy else 1.0
    by_len = defaultdict(list)
    for x, y in zip(xs, ys):
        by_len[x].append(y)
    h = hashlib.sha256()
    with open(a.dump, "rb") as g:
        for blk in iter(lambda: g.read(1 << 24), b""):
            h.update(blk)
    out = {
        # owner ruling 2026-12-16 (v3): the F2 per-entry pair counts the names array -> "candidate" = with_names;
        # the FileStatus-graph-only pair is kept for the record as "fs_graph_only" (also "shell"/"perchar").
        "candidate": ({"shell": names["with_names"]["shell"], "perchar": names["with_names"]["perchar"],
                       "source": "with_names (FileStatus graph + FileUtil.list names)"} if names else None),
        "fs_graph_only": {"shell": int(round(shell)), "perchar": round(k, 4)},
        "shell": int(round(shell)),
        "perchar": round(k, 4),
        "shell_exact": shell,
        "perchar_fixed": a.perchar is not None,
        "n_entries": n,
        "skipped_roots": skipped,
        "r2": r2,
        "max_abs_residual": max(abs(e) for e in res),
        "x_definition": "len(FileStatus.path.uri.path) = parent path + '/' + name (hook: localf.getPath().length() + 1 + name.length())",
        "y_definition": "exclusive object-graph bytes per entry, HotSpot 64-bit compressed oops, followed classes only",
        "by_path_length": {str(x): {"n": len(v), "mean_bytes": sum(v) / len(v)} for x, v in sorted(by_len.items())},
        "mean_bytes_per_entry": my,
        "shared_objects": len(shared),
        "shared_bytes": sum(osize(o) for o in shared),
        "followed_classes": sorted({cname(c) for c in followed_cids}),
        "unfollowed_refs": not_followed["(unfollowed id)"],
        "names": names,
        "root_class": a.root,
        "roots_in_dump": len(reach),
        "dump": os.path.abspath(a.dump),
        "dump_sha256": h.hexdigest(),
        "dump_header": header,
        "parse_seconds": round(t_parse, 1),
        "total_seconds": round(time.time() - t0, 1),
        "script": "h13-fit.py (A18 Hadoop hooks harness)",
    }
    with open(a.out, "w") as g:
        json.dump(out, g, indent=1, sort_keys=True)
    print("h13-fit: n=%d shell=%d perchar=%.4f r2=%.6f mean=%.1f B/entry by length: %s; names: %s -> %s" % (
        n, out["shell"], out["perchar"], r2, my,
        " ".join("%s:%.0f" % (x, v["mean_bytes"]) for x, v in out["by_path_length"].items()),
        names["with_names"] if names else "no names array in the dump", a.out))
    if not names:
        print("h13-fit: NO CANDIDATE: the dump holds no String[] of names with >= %d elements" % n)
        sys.exit(4)


if __name__ == "__main__":
    main()
