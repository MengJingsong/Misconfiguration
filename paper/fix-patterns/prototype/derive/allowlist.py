"""A18 charge-point derivation: input allow-list (DESIGN.md v3 section 3.1 steps 1-2, E7).

Every file the derivation tool opens goes through `InputGuard.open_text` (or `InputGuard.read_first_line`).
The guard
  * accepts only the path classes of section 3.1 step 1 (case .md, stage-5 clue list, system source),
  * rejects the forbidden inputs of step 2 by path (diffs, patches, harness/, amendments, jira/, drafts,
    stage-3, fix-pattern labels, coverage, fix-arms, the design and case-selection documents, raw.jsonl),
  * opens read-only and records every open with the line ranges consumed (the "inputs log").

Within an allowed case `.md`, `select_case_lines` keeps only
  * the OOM / thrower stacks,
  * the dump and histogram units with their holder chain,
  * the protection-map rows,
  * the Summary's root-cause bullet,
then applies the E7 filter (drop and log any kept line naming an intervention, a diff, or the words fix/patch) and the
held-out filter (drop and log the rows of the held-out side arms of H-C1 and HB-B3).

Within the clue list, `select_clue_rows` keeps the rows whose Status column names the case and only their "Clue"
column, with E7 applied per sentence.

Python 3 standard library only.  Frozen at F1 together with derive_points.py.
"""

import os
import re

# --------------------------------------------------------------------------------------------------------------------
# Path classes
# --------------------------------------------------------------------------------------------------------------------

SYSTEMS = ("cassandra", "hadoop", "hbase")

# Relative to the repository root.
CASES_DIR = "experiments/OOM-exp/{sys}/cases"
CLUE_FILE = "experiments/capacity-enforcement-exp/{sys}/stage5-oom-clue-find/phase1-oom-candidates.md"
SOURCE_DIR = "systems/{sys}/source"

# Basenames inside a case directory that are never case files (and are never opened).
NON_CASE_BASENAMES = {"amendments.md", "PROGRESS.md", "history.md", "_INDEX.md", "README.md"}

# Directory names below a case directory that are never entered.
FORBIDDEN_DIRS = {"harness", "jira", "logs", "fix-arms", "drafts", "patches", "stage3-a", "upstream"}

# Forbidden path patterns (section 3.1 step 2 plus the integrity rules of the A18 implementation brief).
FORBIDDEN_PATH_RES = [
    re.compile(r"\.diff$"),
    re.compile(r"\.patch$"),
    re.compile(r"(^|/)harness(/|$)"),
    re.compile(r"(^|/)amendments\.md$"),
    re.compile(r"(^|/)jira(/|$)"),
    re.compile(r"(^|/)logs(/|$)"),
    re.compile(r"(^|/)drafts(/|$)"),
    re.compile(r"(^|/)fix-arms(/|$)"),
    re.compile(r"(^|/)stage3[^/]*(/|$)"),
    re.compile(r"(^|/)labels\.jsonl$"),
    re.compile(r"(^|/)relabels\.jsonl$"),
    re.compile(r"(^|/)raw\.jsonl$"),
    re.compile(r"(^|/)coverage\.(md|csv)$"),
    re.compile(r"(^|/)DESIGN[^/]*\.md$"),
    re.compile(r"(^|/)case-selection\.md$"),
    re.compile(r"(^|/)paper/"),
    re.compile(r"(^|/)PROGRESS\.md$"),
    re.compile(r"(^|/)history\.md$"),
]

SOURCE_EXTS = (".java",)


class ForbiddenInput(Exception):
    pass


class InputGuard:
    """Read-only, allow-listed file access with a per-case log of every open and the line ranges used."""

    def __init__(self, repo_root):
        self.repo_root = os.path.realpath(repo_root)
        self.entries = []          # (relpath, kind, note)
        self._opened = {}          # relpath -> index in entries

    # -- classification -------------------------------------------------------------------------------------------
    def rel(self, path):
        real = os.path.realpath(path)
        if not (real == self.repo_root or real.startswith(self.repo_root + os.sep)):
            raise ForbiddenInput("outside the repository: %s" % path)
        return os.path.relpath(real, self.repo_root).replace(os.sep, "/")

    def classify(self, relpath):
        for rx in FORBIDDEN_PATH_RES:
            if rx.search(relpath):
                raise ForbiddenInput("forbidden by pattern %r: %s" % (rx.pattern, relpath))
        for sys_ in SYSTEMS:
            if relpath == CLUE_FILE.format(sys=sys_):
                return "clue"
            src = SOURCE_DIR.format(sys=sys_) + "/"
            if relpath.startswith(src):
                if relpath.endswith(SOURCE_EXTS):
                    return "source"
                raise ForbiddenInput("non-source file under the source tree: %s" % relpath)
            cases = CASES_DIR.format(sys=sys_) + "/"
            if relpath.startswith(cases) and relpath.endswith(".md"):
                parts = relpath[len(cases):].split("/")
                if any(p in FORBIDDEN_DIRS for p in parts[:-1]):
                    raise ForbiddenInput("forbidden directory: %s" % relpath)
                if parts[-1] in NON_CASE_BASENAMES:
                    raise ForbiddenInput("not a case file: %s" % relpath)
                return "case"
        raise ForbiddenInput("not on the allow-list: %s" % relpath)

    # -- access ---------------------------------------------------------------------------------------------------
    def _log(self, relpath, kind, note):
        self.entries.append((relpath, kind, note))

    def read_first_line(self, path):
        relpath = self.rel(path)
        kind = self.classify(relpath)
        with open(os.path.join(self.repo_root, relpath), "r", encoding="utf-8", errors="replace") as fh:
            line = fh.readline()
        self._log(relpath, kind, "probe: line 1 only (case-file discovery)")
        return line

    def open_text(self, path, note="full file"):
        """Return the file's lines (no newline). The caller later reports which line ranges it used."""
        relpath = self.rel(path)
        kind = self.classify(relpath)
        with open(os.path.join(self.repo_root, relpath), "r", encoding="utf-8", errors="replace") as fh:
            lines = fh.read().split("\n")
        self._log(relpath, kind, "%s (lines 1-%d loaded)" % (note, len(lines)))
        return lines

    def note(self, relpath, kind, note):
        """Add a note (e.g. the line ranges actually consumed from a loaded file)."""
        self._log(relpath, kind, note)


def ranges(nums):
    """[3,4,5,9] -> '3-5,9'"""
    nums = sorted(set(nums))
    out, start, prev = [], None, None
    for n in nums:
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            out.append("%d" % start if start == prev else "%d-%d" % (start, prev))
            start = prev = n
    if start is not None:
        out.append("%d" % start if start == prev else "%d-%d" % (start, prev))
    return ",".join(out)


# --------------------------------------------------------------------------------------------------------------------
# E7 filter and held-out filter
# --------------------------------------------------------------------------------------------------------------------

E7_RULES = [
    ("intervention-id", re.compile(r"\bI[0-9]+\b")),                 # I1, I2, I2-r1, ...
    ("intervention-word", re.compile(r"interven", re.I)),
    ("V4", re.compile(r"\bV4\b")),
    ("diff", re.compile(r"\bdiff\b|\.diff\b|\bdiffs\b", re.I)),
    ("fix", re.compile(r"\bfix", re.I)),                              # fix, fixes, fixed, fixing, fix-...
    ("patch", re.compile(r"\bpatch", re.I)),                          # patch, patches, patched, .patch
    # Extension beyond E7's letter (B2 spirit): a case line that points at the amendments file or its entries.
    ("amendment", re.compile(r"amendment", re.I)),
]


def e7_reason(text):
    for name, rx in E7_RULES:
        if rx.search(text):
            return name
    return None


# Held-out side arms (section 3.1 step 2): H-C1 RM2G-* (case C1 L326), HB-B3 M-* (case B3 L644, Summary L33).
HELD_OUT = {
    ("hadoop", "C1"): {"lines": {326},
                       "res": [re.compile(r"RM2G"), re.compile(r"ResourceManager"), re.compile(r"\bRM\b")]},
    ("hbase", "B3"): {"lines": {33, 644},
                      "res": [re.compile(r"\bM-[0-9A-Za-z]"), re.compile(r"HMaster"), re.compile(r"\bMaster\b")]},
}


def held_out_reason(sys_, case, lineno, text):
    rule = HELD_OUT.get((sys_, case))
    if not rule:
        return None
    if lineno in rule["lines"]:
        return "held-out line %d" % lineno
    for rx in rule["res"]:
        if rx.search(text):
            return "held-out pattern %s" % rx.pattern
    return None


# --------------------------------------------------------------------------------------------------------------------
# Case .md selection
# --------------------------------------------------------------------------------------------------------------------

# Sections never used, whatever they contain (fix discussion, controls, interventions, JIRA, upstream, history,
# instruments and planning).  Matched against every heading on the path to a line.
EXCLUDED_HEADING_RE = re.compile(
    r"interven|\bfix|patch|jira|upstream|suggest|amend|control|prior art|git history|history|"
    r"instrument|node time|workload|environment|stopping|schedule|owner call|deviation", re.I)

THROWER_KEY_RE = re.compile(r"OutOfMemoryError|thrower|throwing thread|first error|initiating failure|"
                            r"thread stack|OOM thread|stack of the", re.I)
DUMP_KEY_RE = re.compile(r"\bdump|hprof|histogram|histo\b|GC root|gc root|referrer|holder chain|holder|held by|"
                         r"retained by|retains|path to|fingerprint|top-?N|instances|census|retained heap|"
                         r"live heap|dominator", re.I)
FRAME_RE = re.compile(r"←|<-|\bat [\w$.]+\(|[A-Z][\w$]*\.(?:<init>|<clinit>|[a-z_]\w*)\b|\w+\.java:\d+")
# JVM flags that contain the key words but are not evidence (removed before the key-word tests only).
JVM_FLAG_RE = re.compile(r"-XX:[+-]?\w+(?:=\S*)?|\b(?:HeapDump|Exit|Crash)?On(?:OutOfMemoryError)\b|HeapDumpPath")
# A unit whose leading bold label or list label names a procedure / environment / harness section is not evidence.
EXCLUDED_LABEL_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])?\s*\*\*([^*]{1,80})\*\*")
EXCLUDED_LABEL_WORDS_RE = re.compile(EXCLUDED_HEADING_RE.pattern + r"|harness|left on|source/build|build\b|"
                                     r"time plan|budget\b|run-arm|setup|ring", re.I)
STACK_LINE_RE = re.compile(r"^\s*(?:at\s+)?[\w$.]+\.(?:<init>|<clinit>|[\w$]+)\([\w$.]*(?:\.java)?(?::\d+)?\)\s*$|"
                           r"^\s*at\s+[\w$.<>]+\(")
PROTMAP_RE = re.compile(r"protection map", re.I)
ROOT_CAUSE_RE = re.compile(r"^\s*[-*]\s+\*\*Root cause", re.I)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
BULLET_RE = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+")


def _units(lines):
    """Split markdown lines into units: (kind, [line indices]). kinds: heading, fence, table, bullet, para."""
    units, i, n = [], 0, len(lines)
    while i < n:
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        if HEADING_RE.match(ln):
            units.append(("heading", [i]))
            i += 1
            continue
        if ln.lstrip().startswith("```"):
            j = i + 1
            while j < n and not lines[j].lstrip().startswith("```"):
                j += 1
            units.append(("fence", list(range(i, min(j, n - 1) + 1))))
            i = j + 1
            continue
        if ln.lstrip().startswith("|"):
            j = i
            while j < n and lines[j].lstrip().startswith("|"):
                j += 1
            units.append(("table", list(range(i, j))))
            i = j
            continue
        m = BULLET_RE.match(ln)
        if m:
            ind = len(m.group(1))
            j = i + 1
            while j < n and lines[j].strip() and not HEADING_RE.match(lines[j]):
                mj = BULLET_RE.match(lines[j])
                if mj and len(mj.group(1)) <= ind:
                    break
                if lines[j].lstrip().startswith("|") or lines[j].lstrip().startswith("```"):
                    break
                j += 1
            units.append(("bullet", list(range(i, j))))
            i = j
            continue
        j = i + 1
        while j < n and lines[j].strip() and not HEADING_RE.match(lines[j]) and not BULLET_RE.match(lines[j]) \
                and not lines[j].lstrip().startswith(("|", "```")):
            j += 1
        units.append(("para", list(range(i, j))))
        i = j
    return units


def select_case_lines(lines, sys_, case):
    """Return (kept, dropped).

    kept:    list of (lineno, category, text), lineno 1-based, category in thrower/dump/protmap/rootcause.
    dropped: list of (lineno, reason, text) for lines that passed the category selection but were removed by E7 or the
             held-out filter.  (Lines never selected are not listed; their ranges are implied by the log.)
    """
    units = _units(lines)
    heads = []                 # stack of (level, title)
    in_summary = False
    protmap_pending = 0        # number of following units in which a table counts as the protection map
    selected = {}              # idx -> category (first category wins, ordered by priority below)

    for kind, idxs in units:
        if kind == "heading":
            m = HEADING_RE.match(lines[idxs[0]])
            level, title = len(m.group(1)), m.group(2)
            while heads and heads[-1][0] >= level:
                heads.pop()
            heads.append((level, title))
            in_summary = bool(re.match(r"summary\b", title.strip(), re.I))
            protmap_pending = 6 if PROTMAP_RE.search(title) else 0
            continue
        path_titles = " / ".join(t for _, t in heads)
        excluded = bool(EXCLUDED_HEADING_RE.search(path_titles))
        text = "\n".join(lines[i] for i in idxs)
        keytext = JVM_FLAG_RE.sub(" ", text)
        mlab = EXCLUDED_LABEL_RE.match(lines[idxs[0]])
        if mlab and EXCLUDED_LABEL_WORDS_RE.search(mlab.group(1)):
            excluded = True
        in_protmap_section = bool(PROTMAP_RE.search(path_titles))
        cat = None
        if kind == "table" and (protmap_pending > 0 or in_protmap_section) and not excluded:
            cat = "protmap"
            protmap_pending = 0
        elif in_summary and kind == "bullet" and ROOT_CAUSE_RE.match(lines[idxs[0]]):
            cat = "rootcause"
        elif excluded:
            cat = None
        elif kind == "fence" and any(STACK_LINE_RE.match(lines[i]) for i in idxs):
            cat = "thrower"
        elif THROWER_KEY_RE.search(keytext) and FRAME_RE.search(text) and kind != "table":
            cat = "thrower"
        elif DUMP_KEY_RE.search(keytext) and FRAME_RE.search(text) and kind != "table":
            cat = "dump"
        elif kind == "table" and DUMP_KEY_RE.search(JVM_FLAG_RE.sub(" ", lines[idxs[0]])):
            cat = "dump"           # a dump / histogram table: header names it
        elif kind == "table":
            # A table row is a unit of its own for thrower / dump evidence (e.g. a V5 row naming the first error).
            for i in idxs:
                row = JVM_FLAG_RE.sub(" ", lines[i])
                if THROWER_KEY_RE.search(row) and FRAME_RE.search(row):
                    selected.setdefault(i, "thrower")
                elif DUMP_KEY_RE.search(row) and FRAME_RE.search(row):
                    selected.setdefault(i, "dump")
        if cat:
            for i in idxs:
                selected.setdefault(i, cat)
        if protmap_pending > 0 and kind != "table":
            protmap_pending -= 1
        if kind != "heading" and PROTMAP_RE.search(text) and not excluded:
            protmap_pending = 6

    kept, dropped = [], []
    for i in sorted(selected):
        lineno = i + 1
        t = lines[i]
        r = held_out_reason(sys_, case, lineno, t)
        if r:
            dropped.append((lineno, r, t))
            continue
        r = e7_reason(t)
        if r:
            dropped.append((lineno, "E7:" + r, t))
            continue
        kept.append((lineno, selected[i], t))
    return kept, dropped


# --------------------------------------------------------------------------------------------------------------------
# Stage-5 clue rows
# --------------------------------------------------------------------------------------------------------------------

def _cells(row):
    row = row.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|"):
        row = row[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", row)]


def select_clue_rows(lines, sys_, case_ids):
    """Rows whose Status column names one of case_ids. Returns (kept, dropped).

    kept:    list of (lineno, row_id, clue_text_after_E7)
    dropped: list of (lineno, reason, sentence)
    Only the "Clue" column is returned; the other columns (file name, agent, patterns) are not used, the Status column
    is used only to link the row to the case.
    """
    header, clue_col, status_col = None, None, None
    kept, dropped = [], []
    pats = [re.compile(r"(?<![\w-])(?:%s:)?%s(?![\w])" % (re.escape(sys_), re.escape(c))) for c in case_ids]
    for i, ln in enumerate(lines):
        if not ln.lstrip().startswith("|"):
            continue
        cells = _cells(ln)
        if header is None or (cells and cells[0] == "ID"):
            if cells and cells[0] == "ID":
                header = cells
                clue_col = next((k for k, c in enumerate(cells) if c.lower().startswith("clue")), None)
                status_col = next((k for k, c in enumerate(cells) if c.lower().startswith("status")), None)
            continue
        if clue_col is None or status_col is None or len(cells) != len(header):
            continue
        status = cells[status_col]
        if not any(p.search(status) for p in pats):
            continue
        lineno = i + 1
        sentences = re.split(r"(?<=[.;])\s+(?=[A-Z`(\[])", cells[clue_col])
        keep = []
        for s in sentences:
            r = e7_reason(s)
            if r is None and len(case_ids) == 1:
                r2 = held_out_reason(sys_, case_ids[0], -1, s)
                if r2:
                    dropped.append((lineno, r2, s))
                    continue
            if r:
                dropped.append((lineno, "E7:" + r, s))
            else:
                keep.append(s)
        kept.append((lineno, cells[0], " ".join(keep)))
    return kept, dropped
