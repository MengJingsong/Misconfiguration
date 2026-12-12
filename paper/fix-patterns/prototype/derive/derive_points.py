#!/usr/bin/env python3
"""A18 charge-point derivation tool (DESIGN.md v3, section 3.1).  Python 3 standard library only.

Inputs per case (allow-listed in allowlist.py; nothing else is opened):
  * the case `.md` (OOM / thrower stacks, dump and histogram units with holder chains, protection-map rows, the
    Summary's root-cause bullet; E7 and held-out filters applied),
  * the stage-5 clue rows that name the case (Clue column only),
  * `systems/<sys>/source` (*.java).

Output per case (written only under --out, which must be outside the repository):
  * points/<case>.raw.yaml  -- ranked candidate charge points, size expressions (pre-known / post-hoc), release
                               candidates (or `phantom`), existing points (SIMPLE counters; per-item checks for BREAKER),
                               the THROWER row set, the allow-list drop log and the inputs log (every file opened,
                               with line ranges).  Deterministic for a given repository state and tool version.
  * points/<case>.raw.yaml.sha256
  * points/<case>.inputs.log  -- the inputs log as plain text (also embedded in the YAML, so it is hashed)
  * points/<case>.meta.json   -- run time and command line (kept out of the YAML so the hash is reproducible)

The tool is read-only on its inputs: files are opened with mode "r" only and only through allowlist.InputGuard.
"""

import argparse
import collections
import hashlib
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import allowlist as AL  # noqa: E402
import yamlmini  # noqa: E402

TOOL_VERSION = "a18-derive 1.0 (pre-F1)"
TOOL_FILES = ("derive_points.py", "allowlist.py", "yamlmini.py")

WINDOW = 15                      # section 3.1 step 4: +-15 lines of each frame
DUMP_TOP_N = 10                  # holder classes in the dump "top-N" (order of first mention in dump units)

# Ranking weights (section 3.1 step 3).  Fixed a priori, before any scoring; never tuned to reference rows.
W_THROWER = 4.0                  # contributes W_THROWER / (1 + d), d = frame distance from the thrower (0 = thrower)
W_THROWER_MENTION = 0.5          # frame named in a thrower unit but not in a <- chain
W_DUMP = 3.0                     # holder class (or its array element type) in the dump top-N
W_DUMP_TAIL = 1.5                # holder class named in dump units beyond the top-N
W_CLUE = 2.0                     # named in a stage-5 clue row
W_PROTMAP = 2.0                  # named in the protection map's allocation column
W_ROOTCAUSE = 1.0                # named in the Summary's root-cause bullet
W_KIND = {"array": 1.0, "buffer": 1.0, "copy": 0.8, "string": 0.6, "collection": 0.5, "object": 0.2}

# ---------------------------------------------------------------------------------------------------------------------
# Token patterns for frames and references in the allowed text
# ---------------------------------------------------------------------------------------------------------------------

FRAME_TOK = re.compile(
    r"(?<![\w$])(?P<cls>[A-Z][\w$]*(?:[.$][A-Z][\w$]*)*)\.(?P<meth><init>|<clinit>|[a-z_][\w$]*)"
    r"(?:\((?P<pfile>[\w$]+)\.java:(?P<pline>\d+)\)|:(?P<line>\d+))?")
FILE_TOK = re.compile(r"(?P<file>[A-Z][\w$]*)\.java(?::(?P<l1>\d+)(?:\s*[-–]\s*(?P<l2>\d+))?)?")
BARE_TOK = re.compile(r"(?<![\w.:/$])`?:(?P<l1>\d{1,5})(?:\s*[-–]\s*(?P<l2>\d+))?")
METH_LINE_TOK = re.compile(r"(?<![\w.$])(?P<meth>[a-z_][\w$]*):(?P<line>\d{1,5})\b")
CLASS_TOK = re.compile(r"(?<![\w$.])(?P<cls>[A-Z][a-z0-9]+[A-Z][\w$]*|[A-Z][\w]*(?:Buffer|Response|Request|Builder|"
                       r"Chunk|Iterator|Handler|Resolver|Cache|Queue|Message|Entry|Record|Call|Status))(?![\w$])")
ARRAY_TOK = re.compile(r"\b(byte|char|int|long|short|Object|String)\s*\[\]|\[B\b|\[C\b")
JDK_HINT = re.compile(r"^(java|javax|sun|jdk)\.")

# Allocation expressions (section 3.1 step 4).  (kind, regex, size group or None, pre-known default)
ALLOC_RES = [
    ("array", re.compile(r"\bnew\s+(?P<t>byte|char|int|long|short|float|double|boolean|Object|[A-Z][\w$.]*)\s*"
                         r"(?:<[^>]*>)?\s*\[(?P<size>[^\]]+)\]"), True),
    ("buffer", re.compile(r"\b(?:ByteBuffer|CharBuffer)\.(?:allocate|allocateDirect)\s*\("), True),
    ("buffer", re.compile(r"\b(?:\w*[Aa]llocator\w*|alloc\(\)|\w*[Pp]ool\w*)\.(?:allocate|buffer|heapBuffer|"
                          r"directBuffer|ioBuffer|get|getBuffer|take)\s*\("), True),
    ("buffer", re.compile(r"\b(?:allocate|allocateBuffer|allocateDirect|expandToFit|ensureCapacity|ensureRemaining|"
                          r"reallocate|grow|resize|getOrMakeChunk|createChunk|getChunk)\s*\("), False),
    ("copy", re.compile(r"\bArrays\.copyOf(?:Range)?\s*\("), False),
    ("copy", re.compile(r"\.(?:toByteArray|getBytes|toCharArray|array|duplicate|copy|retainedSlice|"
                        r"readBytes|readRetainedSlice)\s*\("), False),
    ("copy", re.compile(r"\bByteBufferUtil\.(?:read\w*|clone|bytes|getArray|readBytes\w*)\s*\("), False),
    ("string", re.compile(r"\bnew\s+(?:String|StringBuilder|StringBuffer)\s*\("), False),
    ("string", re.compile(r"\.(?:append|toString|concat)\s*\("), False),
    ("string", re.compile(r"\"[^\"]*\"\s*\+\s*[\w(]|[\w)]\s*\+\s*\"[^\"]*\""), False),   # string concatenation
    ("collection", re.compile(r"\bnew\s+(?:ArrayList|LinkedList|ArrayDeque|HashMap|LinkedHashMap|TreeMap|HashSet|"
                              r"ConcurrentHashMap|ConcurrentLinkedQueue|LinkedBlockingQueue|PriorityQueue|"
                              r"CopyOnWriteArrayList)\b"), False),
    ("collection", re.compile(r"\.(?:add|addAll|put|putIfAbsent|offer|push|addLast|addFirst|enqueue|computeIfAbsent)"
                              r"\s*\("), False),
    ("object", re.compile(r"\bnew\s+(?P<t>[A-Z][\w$.]*)\s*(?:<[^>]*>)?\s*\("), False),
]

# Release candidates (section 3.1 step 5).
RELEASE_RES = [
    ("release", re.compile(r"\.release\s*\(|\brelease\w*\s*\(")),
    ("close", re.compile(r"\.close\s*\(|\bclose\s*\(")),
    ("remove", re.compile(r"\.remove\w*\s*\(|\bremove\w*\s*\(")),
    ("clear", re.compile(r"\.clear\s*\(|\bclear\w*\s*\(")),
    ("null", re.compile(r"\b[\w.]+\s*=\s*null\s*;")),
    ("finally", re.compile(r"\bfinally\b")),
    ("evict", re.compile(r"evict", re.I)),
    ("discard", re.compile(r"\bdiscard\w*\s*\(|setDiscarded\s*\(", re.I)),
    ("flush", re.compile(r"\bon\w*Flush\w*\s*\(|\bflush\w*\s*\(|Flush\w*Callback|postFlush|afterFlush")),
    ("poll", re.compile(r"\.(?:poll|take|pop|removeFirst|dequeue)\s*\(")),
]

# Existing accounting points (section 3.1 step 6).
LIMIT_WORD = r"\w*(?:[Ll]imit|[Mm]ax|MAX|[Cc]apacity|[Tt]hreshold|[Bb]ound|[Bb]udget|[Qq]uota|[Cc]ap)\w*"
AMOUNT_WORD = r"[\w.()]*(?:[Bb]ytes|[Ss]ize|[Uu]sed|[Uu]sage|[Cc]ount|[Tt]otal|[Ii]nFlight|[Ii]nflight|[Ll]ength|" \
              r"[Ll]en|[Cc]urrent|[Ss]um|[Ww]eight)[\w.()]*"
CMP_RES = [
    re.compile(r"(?P<amt>%s)\s+(?:[<>]=?)\s+(?P<lim>%s)" % (AMOUNT_WORD, LIMIT_WORD)),
    re.compile(r"(?P<lim>%s)\s+(?:[<>]=?)\s+(?P<amt>%s)" % (LIMIT_WORD, AMOUNT_WORD)),
]
ACQ_RE = re.compile(r"\b(?:tryReserve|tryAcquire|tryAllocate|tryAdd|reserve|acquireCapacity|tryAcquireBytes|"
                    r"allocateBytes|addAndGet|getAndAdd)\s*\(")

METHOD_DECL_TMPL = (r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:public|private|protected|static|final|synchronized|"
                    r"abstract|native|default|strictfp)\s+)*(?:<[^>]+>\s+)?(?:[\w$.<>\[\],?\s]+\s+)?%s\s*\(")
ANY_METHOD_DECL = re.compile(r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:public|private|protected|static|final|"
                             r"synchronized|abstract|native|default)\s+)+(?:<[^>]+>\s+)?[\w$.<>\[\],?\s]+\s+"
                             r"(?P<name>[\w$]+)\s*\([^;]*$|^\s*(?:[\w$.<>\[\],?]+\s+)(?P<name2>[a-z][\w$]*)\s*\("
                             r"[^;]*\)\s*(?:throws [\w$.,\s]+)?\{?\s*$|"
                             r"^\s*(?:(?:public|private|protected)\s+)?(?P<ctor>[A-Z][\w$]*)\s*\([^;]*$")


# ---------------------------------------------------------------------------------------------------------------------
# Source index
# ---------------------------------------------------------------------------------------------------------------------

class SourceIndex:
    def __init__(self, guard, repo, sys_):
        self.guard = guard
        self.repo = repo
        self.sys = sys_
        self.root = os.path.join(repo, AL.SOURCE_DIR.format(sys=sys_))
        self.by_class = collections.defaultdict(list)
        self.files = {}
        self.used = collections.defaultdict(set)     # relpath -> line numbers consumed
        n = 0
        for dp, dns, fns in os.walk(self.root):
            dns[:] = sorted(d for d in dns if not d.startswith("."))
            for fn in sorted(fns):
                if fn.endswith(".java"):
                    rel = os.path.relpath(os.path.join(dp, fn), repo).replace(os.sep, "/")
                    self.by_class[fn[:-5]].append(rel)
                    n += 1
        for k in self.by_class:
            self.by_class[k].sort(key=lambda p: (("/test/" in p or "/tests/" in p or "/test-" in p), len(p), p))
        self.n_files = n
        self.log_listing()

    def log_listing(self):
        self.guard.note(AL.SOURCE_DIR.format(sys=self.sys), "source",
                        "directory listing only (file names of %d .java files, no contents)" % self.n_files)

    def reset_for_case(self, guard):
        """Reuse the file-name listing for another case; contents are re-read (and re-logged) per case."""
        self.guard = guard
        self.files = {}
        self.used = collections.defaultdict(set)
        self.log_listing()

    def has(self, cls):
        return cls in self.by_class

    def path_for(self, cls):
        """Main-source path for a simple class name (outer class of inner classes).  A nested class with no file of
        its own is looked up as 'class <Name>' in the files already loaded for this case."""
        outer = re.split(r"[.$]", cls)[0]
        for name in (cls.split(".")[-1].split("$")[0], outer):
            ps = self.by_class.get(name)
            if ps:
                return ps[0]
        inner = re.split(r"[.$]", cls)[-1]
        rx = re.compile(r"\b(?:class|interface|enum|record)\s+%s\b" % re.escape(inner))
        for rel in sorted(self.files):
            if any(rx.search(t) for t in self.files[rel]):
                return rel
        return None

    def frame_key(self, cls, meth):
        """(file, method name) of a frame; constructors are named by their (inner) class."""
        rel = self.path_for(cls)
        if rel is None:
            return None
        name = re.split(r"[.$]", cls)[-1] if meth == "<init>" else meth
        return (rel, name)

    def lines(self, rel):
        if rel not in self.files:
            self.files[rel] = self.guard.open_text(os.path.join(self.repo, rel), note="source file")
        return self.files[rel]

    def mark(self, rel, lo, hi):
        n = len(self.lines(rel))
        for k in range(max(1, lo), min(n, hi) + 1):
            self.used[rel].add(k)

    def method_lines(self, rel, meth, cls=None):
        L = self.lines(rel)
        if meth in ("<init>",):
            name = re.split(r"[.$]", cls or "")[-1] or os.path.basename(rel)[:-5]
        elif meth == "<clinit>":
            return [i + 1 for i, t in enumerate(L) if re.match(r"^\s*static\s*\{", t)][:3]
        else:
            name = meth
        rx = re.compile(METHOD_DECL_TMPL % re.escape(name))
        hits = []
        for i, t in enumerate(L):
            if rx.match(t) and not t.strip().startswith(("return", "new ", "//", "*", "if", "else", "throw")) \
                    and not t.rstrip().endswith(";"):
                hits.append(i + 1)
        return hits[:3]

    def enclosing_method(self, rel, line):
        L = self.lines(rel)
        for k in range(min(line, len(L)) - 1, max(-1, line - 400), -1):
            m = ANY_METHOD_DECL.match(L[k])
            if m and not re.search(r"\bnew\s|\breturn\b|=", L[k]):
                name = m.group("name") or m.group("name2") or m.group("ctor")
                if name not in ("if", "for", "while", "switch", "catch", "synchronized", "return", "new"):
                    return name, k + 1
        return None, None


# ---------------------------------------------------------------------------------------------------------------------
# Evidence model
# ---------------------------------------------------------------------------------------------------------------------

class Ref:
    """A reference to code named in the allowed text."""

    def __init__(self, source, lineno, cls=None, meth=None, file=None, line=None, line2=None, text=""):
        self.source = source          # thrower / thrower-chain / dump / protmap / rootcause / clue
        self.lineno = lineno          # line in the input file (case .md or clue list)
        self.cls, self.meth, self.file, self.line, self.line2 = cls, meth, file, line, line2
        self.text = text
        self.dist = None              # thrower-chain distance (resolvable frames only)

    def key(self):
        return (self.cls, self.meth, self.file, self.line)


def refs_from_text(text, source, lineno, ctx_file=None):
    """Extract frame / file:line / bare :line references.  ctx_file: last named file for bare references."""
    out = []
    taken = []
    for m in FRAME_TOK.finditer(text):
        if m.group("meth") in ("java", "class", "jar", "md", "txt", "py", "sh", "log", "xml", "yaml", "options"):
            continue
        line = m.group("pline") or m.group("line")
        out.append(Ref(source, lineno, cls=m.group("cls"), meth=m.group("meth"),
                       file=m.group("pfile"), line=int(line) if line else None, text=m.group(0)))
        taken.append(m.span())
    for m in FILE_TOK.finditer(text):
        if any(a <= m.start() < b for a, b in taken):
            continue
        ctx_file = m.group("file")
        if m.group("l1"):
            out.append(Ref(source, lineno, file=m.group("file"), line=int(m.group("l1")),
                           line2=int(m.group("l2")) if m.group("l2") else None, text=m.group(0)))
        taken.append(m.span())
    for m in METH_LINE_TOK.finditer(text):
        if any(a <= m.start() < b for a, b in taken):
            continue
        out.append(Ref(source, lineno, meth=m.group("meth"), file=ctx_file, line=int(m.group("line")),
                       text=m.group(0)))
        taken.append(m.span())
    for m in BARE_TOK.finditer(text):
        if any(a <= m.start() < b for a, b in taken):
            continue
        if ctx_file:
            out.append(Ref(source, lineno, file=ctx_file, line=int(m.group("l1")),
                           line2=int(m.group("l2")) if m.group("l2") else None, text=m.group(0)))
    return out, ctx_file


def thrower_chains(units):
    """units: list of (first_lineno, text) of thrower-category units.  Returns list of chains (list of (cls, meth,
    line, lineno)), innermost (thrower) first."""
    chains = []
    for lineno, text in units:
        flat = " ".join(text.split())
        stack = [l for l in text.split("\n") if re.match(r"^\s*at\s+[\w$.<>]+\(", l)]
        if stack:
            ch = []
            for l in stack:
                m = FRAME_TOK.search(l)
                if m:
                    ln = m.group("pline") or m.group("line")
                    ch.append((m.group("cls"), m.group("meth"), int(ln) if ln else None, lineno))
            if ch:
                chains.append(ch)
        for sep, rev in (("←", False), ("<-", False), ("→", True)):
            if sep not in flat:
                continue
            # each maximal run "a sep b sep c" is one chain
            for seg in re.split(r"(?<=[.;:])\s+(?=[A-Z(])", flat):
                if sep not in seg:
                    continue
                parts = seg.split(sep)
                ch = []
                for p in parts:
                    ms = list(FRAME_TOK.finditer(p))
                    if not ms:
                        if "…" in p or "..." in p:
                            ch.append(None)   # elided frames keep their distance unknown
                        continue
                    # in "x ← y" pieces, the frame nearest to the separator belongs to the chain
                    m = ms[-1] if parts.index(p) == 0 else ms[0]
                    ln = m.group("pline") or m.group("line")
                    ch.append((m.group("cls"), m.group("meth"), int(ln) if ln else None, lineno))
                if rev:
                    ch.reverse()
                if sum(1 for c in ch if c) >= 2:
                    chains.append(ch)
    return chains


# ---------------------------------------------------------------------------------------------------------------------
# Helpers on source text
# ---------------------------------------------------------------------------------------------------------------------

def balanced_arg(s, start):
    """s[start] is '(' ; return the text inside the balanced parens."""
    depth, i = 0, start
    while i < len(s):
        c = s[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return s[start + 1:i]
        i += 1
    return s[start + 1:]


def split_args(a):
    out, depth, cur = [], 0, ""
    for c in a:
        if c in "([{<":
            depth += 1
        elif c in ")]}>":
            depth -= 1
        if c == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += c
    if cur.strip():
        out.append(cur.strip())
    return out


GROWTH_RE = re.compile(r"<<|\*\s*2\b|\*\s*1\.5|newCapacity|[Nn]ewSize|grow|Math\.max\(|capacity\s*\*|"
                       r"length\s*\*\s*2|\+\s*\(?\w+\s*>>\s*1")


def alloc_in_line(text):
    """All allocation matches in one source line: list of (kind, expr, size_expr, size_flag, type)."""
    code = re.sub(r"//.*$", "", text)
    if code.strip().startswith(("*", "/*", "import ", "package ", "@")):
        return []
    if ANY_METHOD_DECL.match(code) and not re.search(r"=|\breturn\b", code):
        return []                      # a method declaration, not an allocation
    out, seen = [], []
    for kind, rx, prek in ALLOC_RES:
        for m in rx.finditer(code):
            if any(a <= m.start() < b for a, b in seen):
                continue
            t = m.groupdict().get("t")
            if kind == "object" and t in ("String", "StringBuilder", "StringBuffer", "ArrayList", "HashMap",
                                          "Object", "IllegalArgumentException", "IllegalStateException",
                                          "RuntimeException", "IOException", "AssertionError",
                                          "UnsupportedOperationException", "NullPointerException") or \
                    (kind == "object" and t and t.endswith(("Exception", "Error"))):
                continue
            size = m.groupdict().get("size")
            if size is None:
                p = code.find("(", m.start(), m.end() + 1)
                if p >= 0:
                    args = split_args(balanced_arg(code, p))
                    if kind == "copy" and code[m.start():m.end()].startswith("Arrays.copyOf") and len(args) >= 2:
                        size = args[1]
                    elif kind in ("buffer", "string") and args:
                        size = args[0]
                    elif kind == "collection" and args:
                        size = "sizeof(%s)" % args[-1]
            size = size.strip() if size else None
            if kind in ("array", "buffer") and size and prek and not GROWTH_RE.search(size):
                flag = "pre-known"
            elif kind == "buffer" and size and not GROWTH_RE.search(size) and \
                    re.search(r"(?i)len|size|length|count|bytes|remaining", size):
                flag = "pre-known"
            else:
                flag = "post-hoc"
            out.append((kind, code[m.start():m.end()].strip(), size, flag, t))
            seen.append((m.start(), m.end()))
    return out


def holder_var(text):
    m = re.search(r"(?:this\.)?(?P<v>[a-z_][\w$]*)\s*(?:\[[^\]]*\])?\s*=[^=]", text)
    if m and m.group("v") not in ("return", "int", "long", "final"):
        return m.group("v")
    m = re.search(r"(?P<v>[a-z_][\w$]*)\.(?:add|put|offer|append|push|addLast)\s*\(", text)
    if m:
        return m.group("v")
    if re.search(r"\breturn\b", text):
        return "<returned>"
    return None


# ---------------------------------------------------------------------------------------------------------------------
# Main derivation per case
# ---------------------------------------------------------------------------------------------------------------------

def find_case_file(guard, repo, sys_, case):
    base = os.path.join(repo, AL.CASES_DIR.format(sys=sys_))
    hits = []
    h1 = re.compile(r"^#\s+%s\s+(?:—|-|–)" % re.escape(case))
    for dp, dns, fns in os.walk(base):
        dns[:] = sorted(d for d in dns if d not in AL.FORBIDDEN_DIRS and not d.startswith("."))
        for fn in sorted(fns):
            if not fn.endswith(".md") or fn in AL.NON_CASE_BASENAMES:
                continue
            p = os.path.join(dp, fn)
            try:
                first = guard.read_first_line(p)
            except AL.ForbiddenInput:
                continue
            if h1.match(first):
                hits.append(p)
    return hits


def derive_case(repo, sys_, case, group, case_file=None, index=None, guard=None):
    guard = guard or AL.InputGuard(repo)
    if case_file is None:
        hits = find_case_file(guard, repo, sys_, case)
        if len(hits) != 1:
            raise SystemExit("case file for %s/%s: %d candidates %r; pass --case-file" % (sys_, case, len(hits),
                                                                                            hits))
        case_file = hits[0]
    case_rel = guard.rel(case_file)
    lines = guard.open_text(case_file, note="case file")
    kept, dropped = AL.select_case_lines(lines, sys_, case)
    guard.note(case_rel, "case", "lines used: %s" % (AL.ranges([k[0] for k in kept]) or "none"))
    if dropped:
        guard.note(case_rel, "case", "lines dropped by filters: %s" % AL.ranges([d[0] for d in dropped]))

    clue_rel = AL.CLUE_FILE.format(sys=sys_)
    clue_lines = guard.open_text(os.path.join(repo, clue_rel), note="stage-5 clue list")
    clues, clue_drops = AL.select_clue_rows(clue_lines, sys_, [case])
    guard.note(clue_rel, "clue", "rows used (Clue column only): %s" %
               (", ".join("%s@%d" % (c[1], c[0]) for c in clues) or "none"))

    if index is None:
        index = SourceIndex(guard, repo, sys_)
    else:
        index.reset_for_case(guard)

    # ---- group kept lines into contiguous units per category --------------------------------------------------------
    units = []      # (category, first_lineno, text)
    for lineno, cat, text in kept:
        if units and units[-1][0] == cat and units[-1][3] == lineno - 1:
            u = units[-1]
            units[-1] = (cat, u[1], u[2] + "\n" + text, lineno)
        else:
            units.append((cat, lineno, text, lineno))

    refs = []
    for cat, first, text, _last in units:
        ctx = None
        for off, t in enumerate(text.split("\n")):
            rs, ctx = refs_from_text(t, cat, first + off, ctx)
            refs.extend(rs)
    for lineno, rid, text in clues:
        rs, _ = refs_from_text(text, "clue", lineno)
        refs.extend(rs)

    # ---- dump top-N holder classes and array fingerprints ------------------------------------------------------------
    dump_classes, dump_arrays = [], []
    for cat, first, text, _ in units:
        if cat not in ("dump", "thrower"):
            continue
        for m in CLASS_TOK.finditer(text):
            c = m.group("cls").split("$")[0]
            if index.has(c) and c not in dump_classes and cat == "dump":
                dump_classes.append(c)
        for m in ARRAY_TOK.finditer(text):
            t = m.group(0)
            t = {"[B": "byte", "[C": "char"}.get(t, m.group(1))
            if t not in dump_arrays:
                dump_arrays.append(t)
    for r in refs:
        if r.source == "dump" and r.cls:
            c = re.split(r"[.$]", r.cls)[0]
            if index.has(c) and c not in dump_classes:
                dump_classes.append(c)
    top_n = dump_classes[:DUMP_TOP_N]

    # ---- protection-map rows: columns ---------------------------------------------------------------------------------
    protmap_rows = []
    header = None
    for lineno, cat, text in kept:
        if cat != "protmap":
            continue
        cells = AL._cells(text)
        if all(re.match(r"^:?-{2,}:?$", c) for c in cells if c):
            continue
        if header is None or re.match(r"^\|\s*(Domain|Holder|Allocation|Site|Row)\b", text):
            if re.match(r"^\|\s*(Domain|Holder|Allocation|Site|Row|Item|Limit)\b", text):
                header = [c.lower() for c in cells]
                continue
        if header is None or len(cells) != len(header):
            protmap_rows.append({"lineno": lineno, "alloc": text, "release": "", "quantity": "", "raw": text})
            continue

        def col(*keys):
            for k in keys:
                for i, h in enumerate(header):
                    if k in h:
                        return cells[i]
            return ""
        protmap_rows.append({"lineno": lineno,
                             "alloc": col("allocation", "holder", "alloc"),
                             "release": col("release", "lifetime", "reuse"),
                             "quantity": col("charged", "counter", "coverage", "contract", "quantity"),
                             "raw": text})

    # ---- thrower chains -----------------------------------------------------------------------------------------------
    chains = thrower_chains([(first, text) for cat, first, text, _ in units if cat == "thrower"])
    frame_dist = {}
    thrower_votes = collections.Counter()
    thrower_first_seen = {}
    # load the files of the resolvable chain frames first, so nested classes can be found in them
    for ch in chains:
        for item in ch:
            if item and index.has(re.split(r"[.$]", item[0])[0]):
                index.lines(index.path_for(item[0]))
    for ch in chains:
        d = 0
        unknown = False
        for item in ch:
            if item is None:
                unknown = True
                continue
            cls, meth, ln, lineno = item
            if JDK_HINT.match(cls):
                continue
            key = index.frame_key(cls, meth)
            if key is None:
                continue
            dd = d + (1 if unknown else 0)
            if key not in frame_dist or dd < frame_dist[key][0]:
                frame_dist[key] = (dd, ln, lineno)
            if d == 0:
                thrower_votes[key] += 1
                thrower_first_seen.setdefault(key, lineno)
            d += 1
    for ch in chains:
        for item in ch:
            if item:
                refs.append(Ref("thrower-chain", item[3], cls=item[0], meth=item[1], line=item[2], text="chain"))

    # ---- resolve every reference to (file, line windows) --------------------------------------------------------------
    sites = collections.OrderedDict()   # (rel, line) -> site record
    frames_without_alloc = []
    resolved_refs = []

    def evid_for(r):
        return {"source": r.source, "input_line": r.lineno, "text": r.text}

    for r in refs:
        rel = None
        if r.file:
            rel = index.path_for(r.file)
        if rel is None and r.cls:
            rel = index.path_for(r.cls)
        if rel is None:
            continue
        anchor_lines = []
        by_method = False
        if r.line:
            anchor_lines = [r.line] if not r.line2 else list(range(r.line, r.line2 + 1))
        elif r.meth:
            anchor_lines = index.method_lines(rel, r.meth, r.cls)
            by_method = True
        if not anchor_lines:
            continue
        cls_simple = os.path.basename(rel)[:-5]
        meth = r.meth
        resolved_refs.append((r, rel, anchor_lines))
        for al in anchor_lines[:3] if not r.line2 else [anchor_lines[0], anchor_lines[-1]]:
            L = index.lines(rel)
            if by_method:
                # frame known by method only: the window of the same width starts at the declaration and only
                # allocations inside that method count
                lo, hi = al, min(len(L), al + 2 * WINDOW)
            else:
                lo, hi = max(1, al - WINDOW), min(len(L), al + WINDOW)
            index.mark(rel, lo, hi)
            if r.line2:
                lo, hi = max(1, r.line - WINDOW), min(len(L), r.line2 + WINDOW)
                index.mark(rel, lo, hi)
            found = False
            want = (re.split(r"[.$]", r.cls or "")[-1] if meth == "<init>" else meth) if by_method else None
            for k in range(lo, hi + 1):
                allocs_here = alloc_in_line(L[k - 1])
                if allocs_here and want and index.enclosing_method(rel, k)[0] != want:
                    continue
                for kind, expr, size, flag, typ in allocs_here:
                    found = True
                    key = (rel, k)
                    s = sites.get(key)
                    if s is None:
                        em, _ = index.enclosing_method(rel, k)
                        s = {"rel": rel, "line": k, "class": cls_simple, "method": em, "allocs": [],
                             "evidence": [], "frame_dist": None, "line_offset": abs(k - al), "src": L[k - 1].strip(),
                             "types": set()}
                        sites[key] = s
                    if (kind, expr) not in [(a[0], a[1]) for a in s["allocs"]]:
                        s["allocs"].append((kind, expr, size, flag, typ))
                    if typ:
                        s["types"].add(typ)
                    s["line_offset"] = min(s["line_offset"], abs(k - al))
                    e = evid_for(r)
                    if e not in s["evidence"]:
                        s["evidence"].append(e)
                    em_k = index.enclosing_method(rel, k)[0]
                    fk = (rel, em_k)
                    if fk in frame_dist:
                        d = frame_dist[fk][0]
                        s["frame_dist"] = d if s["frame_dist"] is None else min(s["frame_dist"], d)
            if not found:
                frames_without_alloc.append({"ref": r.text, "source": r.source, "input_line": r.lineno,
                                             "site": "%s:%d" % (rel, al)})

    # holder classes of the dump top-N: allocation sites inside the holder's own constructors
    for c in top_n:
        rel = index.path_for(c)
        if not rel:
            continue
        for al in index.method_lines(rel, "<init>", c):
            r = Ref("dump", None, cls=c, meth="<init>", text="%s.<init> (dump holder)" % c)
            L = index.lines(rel)
            lo, hi = max(1, al - WINDOW), min(len(L), al + WINDOW)
            index.mark(rel, lo, hi)
            for k in range(lo, hi + 1):
                for kind, expr, size, flag, typ in alloc_in_line(L[k - 1]):
                    key = (rel, k)
                    s = sites.setdefault(key, {"rel": rel, "line": k, "class": c,
                                               "method": index.enclosing_method(rel, k)[0], "allocs": [],
                                               "evidence": [], "frame_dist": None, "line_offset": abs(k - al),
                                               "src": L[k - 1].strip(), "types": set()})
                    if (kind, expr) not in [(a[0], a[1]) for a in s["allocs"]]:
                        s["allocs"].append((kind, expr, size, flag, typ))
                    e = evid_for(r)
                    if e not in s["evidence"]:
                        s["evidence"].append(e)

    # ---- score ----------------------------------------------------------------------------------------------------------
    clue_text = " ".join(c[2] for c in clues)
    rc_text = " ".join(t for _, cat, t in kept if cat == "rootcause")
    pm_alloc_text = " ".join(r["alloc"] for r in protmap_rows)

    def _has(text, n):
        return bool(n and len(n) > 2 and re.search(r"(?<![\w$])%s(?![\w$])" % re.escape(n), text))

    def named_in(text, s):
        """1.0 if the site's method (with its class) or its allocated type is named, 0.5 if only its class is."""
        types = [a[4] for a in s["allocs"] if a[4]]
        if any(_has(text, t) for t in types):
            return 1.0
        if s["method"] and _has(text, s["method"]) and _has(text, s["class"]):
            return 1.0
        if s["method"] and re.search(r"(?<![\w$])%s\.%s(?![\w$])" % (re.escape(s["class"]), re.escape(s["method"])),
                                     text):
            return 1.0
        if _has(text, s["class"]):
            return 0.5
        return 0.0

    rows = []
    for key, s in sites.items():
        srcs = {e["source"] for e in s["evidence"]}
        score, why = 0.0, []
        if s["frame_dist"] is not None:
            score += W_THROWER / (1 + s["frame_dist"])
            why.append("thrower-distance=%d" % s["frame_dist"])
        elif "thrower" in srcs or "thrower-chain" in srcs:
            score += W_THROWER_MENTION
            why.append("thrower-mention")
        types = s["types"] | {a[4] for a in s["allocs"] if a[4]}
        arr_match = any((a[0] == "array" and a[4] in dump_arrays) or
                        (a[0] in ("buffer", "copy") and "byte" in dump_arrays) or
                        (a[0] == "string" and "char" in dump_arrays) for a in s["allocs"])
        if s["class"] in top_n or (types & set(top_n)):
            score += W_DUMP
            why.append("dump-top-N holder")
        elif s["class"] in dump_classes or "dump" in srcs:
            score += W_DUMP_TAIL
            why.append("dump mention")
        if arr_match and ("dump" in srcs or s["class"] in dump_classes):
            score += 0.5
            why.append("array fingerprint")
        for src, text, w, label in (("clue", clue_text, W_CLUE, "clue"),
                                    ("protmap", pm_alloc_text, W_PROTMAP, "protection map"),
                                    ("rootcause", rc_text, W_ROOTCAUSE, "root cause")):
            f = 1.0 if src in srcs else named_in(text, s)
            if f:
                score += w * f
                why.append(label if f == 1.0 else label + " (class only)")
        kind_w = max(W_KIND.get(a[0], 0) for a in s["allocs"])
        score += kind_w
        rows.append((s, round(score, 3), why))
    rows.sort(key=lambda x: (-x[1], x[0]["line_offset"], x[0]["rel"], x[0]["line"]))

    # ---- release candidates --------------------------------------------------------------------------------------------
    pm_release_refs = []
    for pr in protmap_rows:
        rs, _ = refs_from_text(pr["release"], "protmap-release", pr["lineno"])
        for r in rs:
            rel = index.path_for(r.file or r.cls or "") if (r.file or r.cls) else None
            if rel and r.line:
                pm_release_refs.append((pr, rel, r.line, r.text))
            elif rel and r.meth:
                for ml in index.method_lines(rel, r.meth, r.cls)[:1]:
                    pm_release_refs.append((pr, rel, ml, r.text))

    def protmap_for(s):
        best = None
        for pr in protmap_rows:
            t = pr["alloc"] + " " + pr["raw"]
            if named_in(t, s) >= 1.0 or re.search(r"(?<![\w$]):%d(?!\d)" % s["line"], t):
                best = pr
                break
        return best

    def release_for(s):
        rel = s["rel"]
        L = index.lines(rel)
        var = holder_var(s["src"])
        cands = []
        pr = protmap_for(s)
        if pr:
            for p, prel, pl, ptxt in pm_release_refs:
                if p is pr:
                    PL = index.lines(prel)
                    index.mark(prel, pl - 2, pl + 2)
                    cands.append({"site": "%s:%d" % (prel, pl), "kind": "protection-map",
                                  "code": PL[pl - 1].strip() if 0 < pl <= len(PL) else "",
                                  "score": 3.0, "evidence": "protection-map release column: %s" % ptxt})
        for k, t in enumerate(L, 1):
            code = re.sub(r"//.*$", "", t)
            if code.strip().startswith(("*", "/*")):
                continue
            for kind, rx in RELEASE_RES:
                if rx.search(code):
                    sc = 0.0
                    if var and var != "<returned>" and re.search(r"(?<![\w$])%s(?![\w$])" % re.escape(var), code):
                        sc += 2.0
                    em, _ = index.enclosing_method(rel, k) if abs(k - s["line"]) < 400 else (None, None)
                    if s["method"] and em == s["method"]:
                        sc += 1.0
                    if sc == 0.0:
                        continue
                    sc += max(0.0, 0.5 - abs(k - s["line"]) / 2000.0)
                    cands.append({"site": "%s:%d" % (rel, k), "kind": kind, "code": t.strip()[:160],
                                  "score": round(sc, 3),
                                  "evidence": "holder variable %r" % var if sc >= 2 else "same method"})
                    index.mark(rel, k, k)
                    break
        cands.sort(key=lambda c: (-c["score"], c["site"]))
        out = cands[:5]
        lifetime = pr["release"] if pr else ""
        if not out:
            return {"phantom": True, "candidates": [], "holder_variable": var, "protection_map_lifetime": lifetime}
        return {"phantom": False, "candidates": out, "holder_variable": var, "protection_map_lifetime": lifetime}

    # ---- existing points (SIMPLE) and per-item checks (BREAKER) --------------------------------------------------------
    scan_files = []
    for s, _, _ in rows[:10]:
        if s["rel"] not in scan_files:
            scan_files.append(s["rel"])
    for r, rel, _ in resolved_refs:
        if r.source in ("protmap", "rootcause") and rel not in scan_files:
            scan_files.append(rel)
    counters, per_item = [], []
    for rel in scan_files:
        L = index.lines(rel)
        body = "\n".join(L)
        for k, t in enumerate(L, 1):
            code = re.sub(r"//.*$", "", t)
            if code.strip().startswith(("*", "/*", "import ")):
                continue
            hit = None
            for rx in CMP_RES:
                m = rx.search(code)
                if m:
                    hit = m
                    break
            acq = ACQ_RE.search(code)
            if not hit and not acq:
                continue
            index.mark(rel, k, k)
            entry = {"site": "%s:%d" % (rel, k), "code": t.strip()[:160]}
            if acq:
                entry["kind"] = "counter (acquire/reserve)"
                counters.append(entry)
                continue
            ids = re.findall(r"[A-Za-z_][\w$]*", hit.group("amt"))
            amt = next((i for i in ids if re.search(r"(?i)bytes|size|used|usage|count|total|inflight|length|len|"
                                                    r"current|sum|weight", i)), ids[0] if ids else "")
            accumulated = amt and re.search(r"(?<![\w$])%s\s*(?:\+=|-=|\+\+|\.(?:addAndGet|getAndAdd|add|"
                                            r"incrementAndGet|accumulate))" % re.escape(amt), body)
            if accumulated:
                entry["kind"] = "counter vs limit"
                entry["counter"] = amt
                counters.append(entry)
            else:
                entry["kind"] = "per-item check"
                per_item.append(entry)

    # ---- THROWER row set ----------------------------------------------------------------------------------------------
    thrower_rows = []
    if thrower_votes:
        best = sorted(thrower_votes.items(), key=lambda kv: (-kv[1], thrower_first_seen[kv[0]]))[0][0]
        rel, meth = best
        cls = os.path.basename(rel)[:-5]
        dist_line = frame_dist.get(best, (0, None, None))[1]
        anchors = [dist_line] if dist_line else index.method_lines(rel, meth, meth if meth[:1].isupper() else cls)
        L = index.lines(rel)
        cand = []
        for al in anchors[:3]:
            for k in range(max(1, al - WINDOW), min(len(L), al + WINDOW) + 1):
                for kind, expr, size, flag, typ in alloc_in_line(L[k - 1]):
                    em, _ = index.enclosing_method(rel, k)
                    pen = 0 if em == meth else 1
                    cand.append((pen, abs(k - al), k, kind, expr, size, flag))
        cand.sort()
        if cand:
            pen, off, k, kind, expr, size, flag = cand[0]
            thrower_rows.append({"site": "%s:%d" % (rel, k), "class": os.path.basename(rel)[:-5],
                                 "method": index.enclosing_method(rel, k)[0], "frame": "%s.%s" % (cls, meth),
                                 "allocation": expr, "alloc_kind": kind, "size_expr": size, "size_flag": flag,
                                 "release": "phantom", "code": L[k - 1].strip()[:200],
                                 "votes": thrower_votes[best]})
        else:
            thrower_rows.append({"site": "%s:%s" % (rel, anchors[0] if anchors else "?"),
                                 "frame": "%s.%s" % (cls, meth), "allocation": None, "release": "phantom",
                                 "note": "no allocation expression within +-%d lines" % WINDOW,
                                 "votes": thrower_votes[best]})

    # ---- assemble -------------------------------------------------------------------------------------------------------
    out_rows = []
    for rank, (s, score, why) in enumerate(rows, 1):
        kind, expr, size, flag, typ = sorted(s["allocs"], key=lambda a: -W_KIND.get(a[0], 0))[0]
        out_rows.append(collections.OrderedDict([
            ("rank", rank),
            ("score", score),
            ("site", "%s:%d" % (s["rel"], s["line"])),
            ("class", s["class"]),
            ("method", s["method"]),
            ("code", s["src"][:200]),
            ("allocation", expr),
            ("alloc_kind", kind),
            ("size_expr", size),
            ("size_flag", flag),
            ("other_allocs_on_line", ["%s [%s, %s]" % (a[1], a[0], a[3]) for a in s["allocs"]
                                      if (a[0], a[1]) != (kind, expr)]),
            ("ranking", why),
            ("evidence", s["evidence"]),
            ("release", release_for(s) if rank <= 25 else {"phantom": None, "note": "not analysed (rank > 25)"}),
        ]))

    tool_hashes = collections.OrderedDict()
    for f in TOOL_FILES:
        with open(os.path.join(HERE, f), "rb") as fh:
            tool_hashes[f] = hashlib.sha256(fh.read()).hexdigest()

    # inputs log, with consumed source line ranges
    for rel in sorted(index.used):
        guard.note(rel, "source", "lines used: %s" % AL.ranges(index.used[rel]))
    log = ["%s\t%s\t%s" % e for e in guard.entries]

    doc = collections.OrderedDict([
        ("tool", TOOL_VERSION),
        ("tool_sha256", tool_hashes),
        ("design", "paper/fix-patterns/prototype/DESIGN.md v3 section 3.1"),
        ("group", group),
        ("system", sys_),
        ("case", case),
        ("case_file", case_rel),
        ("parameters", collections.OrderedDict([("window", WINDOW), ("dump_top_n", DUMP_TOP_N)])),
        ("dump_top_n_holders", top_n),
        ("dump_array_fingerprints", dump_arrays),
        ("thrower_chains", [" <- ".join("%s.%s%s" % (c[0], c[1], ":%d" % c[2] if c[2] else "") if c else "..."
                                         for c in ch) for ch in chains]),
        ("points", out_rows),
        ("thrower", thrower_rows),
        ("existing_points", collections.OrderedDict([("simple_counters", counters),
                                                     ("breaker_per_item_checks", per_item),
                                                     ("protection_map_quantities",
                                                      [{"input_line": r["lineno"], "text": r["quantity"]}
                                                       for r in protmap_rows if r["quantity"]])])),
        ("frames_without_allocation", frames_without_alloc),
        ("allowlist_drops", [{"file": case_rel, "line": d[0], "reason": d[1]} for d in dropped] +
         [{"file": clue_rel, "line": d[0], "reason": d[1]} for d in clue_drops]),
        ("inputs_log", log),
    ])
    return doc, index


def write_outputs(doc, outdir, name, argv):
    pdir = os.path.join(outdir, "points")
    os.makedirs(pdir, exist_ok=True)
    text = yamlmini.dump(doc)
    p = os.path.join(pdir, "%s.raw.yaml" % name)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    with open(p + ".sha256", "w") as fh:
        fh.write("%s  %s.raw.yaml\n" % (h, name))
    with open(os.path.join(pdir, "%s.inputs.log" % name), "w", encoding="utf-8") as fh:
        fh.write("\n".join(doc["inputs_log"]) + "\n")
    with open(os.path.join(pdir, "%s.meta.json" % name), "w") as fh:
        json.dump({"argv": argv, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "sha256": h}, fh,
                  indent=1)
    return p, h


def check_outdir(outdir, repo):
    o = os.path.realpath(outdir)
    r = os.path.realpath(repo)
    if o == r or o.startswith(r + os.sep):
        raise SystemExit("--out must be outside the repository (%s)" % repo)


def parse_groups(path):
    """Groups file (prepared by the session; the tool does not read labels): one group per line,
    'GROUP<TAB>SYSTEM<TAB>CASE[,CASE...]' or just 'GROUP' for single-case groups named X-<case>."""
    pref = {"C": "cassandra", "H": "hadoop", "HB": "hbase"}
    out = []
    with open(path) as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            parts = ln.split("\t")
            if len(parts) >= 3:
                out.append((parts[0], parts[1], [c.strip() for c in parts[2].split(",") if c.strip()]))
            else:
                g = parts[0]
                p, _, c = g.partition("-")
                if p not in pref or not c:
                    raise SystemExit("cannot infer system/case for group %r; use the TSV form" % g)
                out.append((g, pref[p], [c]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default="/proj/misconfiguration-PG0/git-repos/Misconfiguration")
    ap.add_argument("--out", default=HERE)
    ap.add_argument("--system", choices=AL.SYSTEMS)
    ap.add_argument("--case", help="case id within the system, e.g. C10, B2")
    ap.add_argument("--group", help="group id, e.g. C-C10 (default: <prefix>-<case>)")
    ap.add_argument("--case-file", help="explicit case .md (otherwise found by its '# <case> —' title)")
    ap.add_argument("--groups-file", help="run over every group listed (completeness mode)")
    ap.add_argument("--exclude", default="", help="comma-separated group ids to skip in --groups-file mode")
    a = ap.parse_args(argv)
    check_outdir(a.out, a.repo)
    argv_s = sys.argv[:] if argv is None else ["derive_points.py"] + list(argv)
    pref = {"cassandra": "C", "hadoop": "H", "hbase": "HB"}
    if a.groups_file:
        excl = {x.strip() for x in a.exclude.split(",") if x.strip()}
        indexes = {}
        summary = []
        for g, s, cases in parse_groups(a.groups_file):
            if g in excl:
                continue
            for c in cases:
                guard = AL.InputGuard(a.repo)
                try:
                    doc, idx = derive_case(a.repo, s, c, g, index=indexes.get(s), guard=guard)
                except SystemExit as e:
                    summary.append("%s\t%s\tERROR\t%s" % (g, c, e))
                    continue
                indexes[s] = idx
                name = "%s__%s" % (g, c)
                p, h = write_outputs(doc, a.out, name, argv_s)
                summary.append("%s\t%s\t%d points\t%s" % (g, c, len(doc["points"]), h))
                print(summary[-1])
        with open(os.path.join(a.out, "points", "_groups-run.tsv"), "w") as fh:
            fh.write("\n".join(summary) + "\n")
        return
    if not (a.system and a.case):
        ap.error("--system and --case (or --groups-file) are required")
    group = a.group or "%s-%s" % (pref[a.system], a.case)
    doc, _ = derive_case(a.repo, a.system, a.case, group, case_file=a.case_file)
    p, h = write_outputs(doc, a.out, group, argv_s)
    print("%s  %s  (%d points, %d THROWER rows)" % (h, p, len(doc["points"]), len(doc["thrower"])))


if __name__ == "__main__":
    main()
