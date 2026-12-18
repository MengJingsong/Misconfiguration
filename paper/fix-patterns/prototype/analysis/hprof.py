#!/usr/bin/env python3
"""hprof.py: minimal streaming HPROF (JAVA PROFILE 1.0.2) reader for fingerprint.py (imported, not run).

Adapted from the cases' heap-dump tools (experiments/OOM-exp/cassandra/.../harness/hprof_histo.py, hbase/.../harness/
hprof_scan.py: the record walk) and from harness/h13-fit.py (the size model). Standard library, mmap.
Size model (the ledger's Sizes model, HotSpot 64-bit, compressed oops): instance = align8(12 + field bytes, references
4 B) summed over the class chain; primitive array = align8(16 + n x element); object array = align8(16 + 4n).
Two passes: (1) strings, LOAD CLASS, CLASS DUMP (layouts); (2) instance and array positions for the classes asked for,
and every primitive array's (type, length).
"""
import mmap, struct

T_SIZE = {4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}
PRIM_NAME = {4: "boolean[]", 5: "char[]", 6: "float[]", 7: "double[]", 8: "byte[]", 9: "short[]", 10: "int[]",
             11: "long[]"}
PRIM_TYPE = {v: k for k, v in PRIM_NAME.items()}


def align8(n):
    return (n + 7) & ~7


class Hprof:
    def __init__(self, path):
        self.f = open(path, "rb")
        self.m = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        m = self.m
        end = m.find(b"\0")
        self.header = m[:end].decode("ascii", "replace")
        if not self.header.startswith("JAVA PROFILE"):
            raise ValueError("not an HPROF file: %r" % self.header[:40])
        self.ids = struct.unpack_from(">I", m, end + 1)[0]
        if self.ids not in (4, 8):
            raise ValueError("unsupported id size %d" % self.ids)
        self.idf = ">I" if self.ids == 4 else ">Q"
        self.start = end + 1 + 4 + 8
        self.strings, self.class_name, self.classes = {}, {}, {}
        self._pass1()

    def rid(self, p):
        return struct.unpack_from(self.idf, self.m, p)[0]

    def _records(self):
        m, p, L = self.m, self.start, len(self.m)
        while p + 9 <= L:
            tag = m[p]
            ln = struct.unpack_from(">I", m, p + 5)[0]
            yield tag, p + 9, ln
            p = p + 9 + ln

    def _subrecords(self, body, ln, on_class=None, on_inst=None, on_oarr=None, on_parr=None):
        m, ids, p, e = self.m, self.ids, body, body + ln
        u4 = struct.Struct(">I")
        while p < e:
            st = m[p]
            p += 1
            if st == 0x20:
                q = p
                cid = self.rid(q)
                sup = self.rid(q + ids + 4)
                q += ids + 4 + 6 * ids
                q += 4  # instance size (not used: the size model is computed from the fields)
                ncp = struct.unpack_from(">H", m, q)[0]
                q += 2
                for _ in range(ncp):
                    t = m[q + 2]
                    q += 3 + (ids if t == 2 else T_SIZE[t])
                nst = struct.unpack_from(">H", m, q)[0]
                q += 2
                for _ in range(nst):
                    t = m[q + ids]
                    q += ids + 1 + (ids if t == 2 else T_SIZE[t])
                nf = struct.unpack_from(">H", m, q)[0]
                q += 2
                fields = []
                for _ in range(nf):
                    fields.append((self.rid(q), m[q + ids]))
                    q += ids + 1
                if on_class:
                    on_class(cid, sup, fields)
                p = q
            elif st == 0x21:
                oid = self.rid(p)
                cid = self.rid(p + ids + 4)
                n = u4.unpack_from(m, p + 2 * ids + 4)[0]
                if on_inst:
                    on_inst(oid, cid, p + 2 * ids + 8, n)
                p += 2 * ids + 8 + n
            elif st == 0x22:
                oid = self.rid(p)
                n = u4.unpack_from(m, p + ids + 4)[0]
                acid = self.rid(p + ids + 8)
                if on_oarr:
                    on_oarr(oid, acid, p + 2 * ids + 8, n)
                p += 2 * ids + 8 + n * ids
            elif st == 0x23:
                oid = self.rid(p)
                n = u4.unpack_from(m, p + ids + 4)[0]
                t = m[p + ids + 8]
                if on_parr:
                    on_parr(oid, t, n)
                p += ids + 9 + n * T_SIZE[t]
            elif st in (0xFF, 0x05, 0x07):
                p += ids
            elif st == 0x01:
                p += 2 * ids
            elif st in (0x02, 0x03, 0x08):
                p += ids + 8
            elif st in (0x04, 0x06):
                p += ids + 4
            else:
                raise ValueError("unknown heap-dump sub-record 0x%02x at %d" % (st, p - 1))

    def _pass1(self):
        m, ids = self.m, self.ids
        name_sid = {}

        def on_class(cid, sup, fields):
            self.classes[cid] = (sup, fields)

        for tag, body, ln in self._records():
            if tag == 0x01:
                self.strings[self.rid(body)] = m[body + ids:body + ln].decode("utf-8", "replace")
            elif tag == 0x02:
                name_sid[self.rid(body + 4)] = self.rid(body + 8 + ids)
            elif tag in (0x0C, 0x1C):
                self._subrecords(body, ln, on_class=on_class)
        for cid, sid in name_sid.items():
            self.class_name[cid] = self.strings.get(sid, "?").replace("/", ".")
        self.cid_by_name = {}
        for cid, n in self.class_name.items():
            self.cid_by_name.setdefault(n, []).append(cid)
        self._layout = {}

    def layout(self, cid):
        """[(field name, type)] in instance-dump order (own class first, then super classes)."""
        if cid in self._layout:
            return self._layout[cid]
        out, c = [], cid
        while c and c in self.classes:
            sup, fields = self.classes[c]
            out.extend((self.strings.get(n, "?"), t) for n, t in fields)
            c = sup
        self._layout[cid] = out
        return out

    def instance_size(self, cid):
        return align8(12 + sum(4 if t == 2 else T_SIZE[t] for _, t in self.layout(cid)))

    def scan(self, inst_cids):
        """Pass 2: positions of the instances of inst_cids; (type, n) of every primitive array; object arrays."""
        self.inst = {}
        self.parr = {}
        self.oarr = {}
        want = set(inst_cids)

        def on_inst(oid, cid, off, n):
            if cid in want:
                self.inst[oid] = (cid, off)

        def on_parr(oid, t, n):
            self.parr[oid] = (t, n)

        def on_oarr(oid, acid, off, n):
            self.oarr[oid] = (acid, n)

        for tag, body, ln in self._records():
            if tag in (0x0C, 0x1C):
                self._subrecords(body, ln, on_inst=on_inst, on_parr=on_parr, on_oarr=on_oarr)

    def classes_of(self, oids):
        """Pass 3 (diagnostics): {oid: (class name, shallow bytes)} for the given object ids (instances, object and
        primitive arrays, class objects), ("?", 0) for ids not found in the dump records."""
        want = set(oids)
        out = {}

        def on_inst(oid, cid, off, n):
            if oid in want:
                out[oid] = (self.class_name.get(cid, "?"), self.instance_size(cid))

        def on_oarr(oid, acid, off, n):
            if oid in want:
                out[oid] = (self.class_name.get(acid, "?[]"), align8(16 + 4 * n))

        def on_parr(oid, t, n):
            if oid in want:
                out[oid] = (PRIM_NAME[t], align8(16 + n * T_SIZE[t]))

        def on_class(cid, sup, fields):
            if cid in want:
                out[cid] = ("java.lang.Class (%s)" % self.class_name.get(cid, "?"), 0)

        for tag, body, ln in self._records():
            if tag in (0x0C, 0x1C):
                self._subrecords(body, ln, on_class=on_class, on_inst=on_inst, on_oarr=on_oarr, on_parr=on_parr)
        return {o: out.get(o, ("?", 0)) for o in want}

    def fields(self, oid):
        """{name: (type, value)} of an instance found by scan()."""
        cid, off = self.inst[oid]
        out, p, m = {}, off, self.m
        for name, t in self.layout(cid):
            if t == 2:
                v = self.rid(p)
                p += self.ids
            else:
                sz = T_SIZE[t]
                v = int.from_bytes(m[p:p + sz], "big")
                p += sz
            out.setdefault(name, (t, v))
        return out

    def size_of(self, oid):
        if oid in self.inst:
            return self.instance_size(self.inst[oid][0])
        if oid in self.parr:
            t, n = self.parr[oid]
            return align8(16 + n * T_SIZE[t])
        if oid in self.oarr:
            return align8(16 + 4 * self.oarr[oid][1])
        return None

    def kind_name(self, oid):
        if oid in self.inst:
            return self.class_name.get(self.inst[oid][0], "?")
        if oid in self.parr:
            return PRIM_NAME[self.parr[oid][0]]
        if oid in self.oarr:
            return self.class_name.get(self.oarr[oid][0], "?[]")
        return None
