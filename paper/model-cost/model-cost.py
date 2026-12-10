#!/usr/bin/env python3
"""Model usage of the pipeline, in US dollars at the public Anthropic API list price, per case.

Reads Claude Code session transcripts (JSONL, read-only, streamed line by line) and the case
indexes of the repository, attributes every sub-agent transcript to (phase, system, stage, case)
by the rule in README.md, and prints the tables described there. Standard library only.

Usage:
  model-cost.py [--projects-dir DIR] [--repo DIR] [--until TIME] [--json FILE]
                [--cases-csv FILE] [--transcripts-csv FILE]

  --projects-dir  Claude Code project transcript folder (default:
                  ~/.claude/projects/-proj-misconfiguration-PG0-git-repos-Misconfiguration)
  --repo          repository root, for the case indexes (default: two levels above this script)
  --json          also write every number as JSON
  --cases-csv     also write one row per (phase, system, stage, case)
  --transcripts-csv  also write one row per transcript with its attribution and cost
"""
import argparse, collections, csv, glob, json, os, re, statistics, subprocess, sys

# ---------------------------------------------------------------------------------------------
# Price table. USD per million tokens, Claude API (first party), standard tier, global routing.
# Source: https://platform.claude.com/docs/en/about-claude/pricing ("Model pricing" table,
# "Fast mode pricing", "Long context pricing", "Data residency pricing", web search price),
# fetched 2026-12-10 (via the claude-api skill's live-sources Pricing row).
# Columns: base input, 5-minute cache write, 1-hour cache write, cache hit/refresh, output.
# ---------------------------------------------------------------------------------------------
PRICE_SOURCE = ("https://platform.claude.com/docs/en/about-claude/pricing "
                "(Model pricing table; fetched 2026-12-10)")
PRICES = {
    #                    input   cw_5m   cw_1h   c_read  output
    "claude-opus-5-5":  (4.00,   5.00,   8.00,   0.20,  20.00),
    "claude-opus-4-8":  (5.00,   6.25,  10.00,   0.50,  25.00),
    "claude-fable-5-2": (8.00,  10.00,  16.00,   0.20,  40.00),
    # Haiku 5.5 is priced by prompt length: prompt = input + cache reads + cache writes of the
    # request; up to 100,000 tokens the first row, over it the second (each request on its own).
    "claude-haiku-5-5": (0.10,   0.125,  0.20,   0.01,   0.50),
}
LONG_PROMPT_PRICES = {
    "claude-haiku-5-5": (100_000, (0.50, 0.625, 1.00, 0.05, 2.50)),
}
# Fast mode (usage.speed == "fast"): input/output at these rates; cache writes 1.25x / 2x and
# cache reads at the model's read multiplier, all on the fast input price.
FAST_PRICES = {
    "claude-opus-5-5":  (8.00, 40.00, 0.05),
    "claude-fable-5-2": (16.00, 80.00, 0.025),
}
US_GEO_MULTIPLIER = 1.1          # usage.inference_geo == "us" (Claude 4.6 and later)
WEB_SEARCH_USD = 10.0 / 1000     # per web search request; web fetch has no extra charge
NO_COST_MODELS = {"<synthetic>"}  # client-side placeholder messages, no API call

TOKEN_TYPES = ("input", "cache_write_5m", "cache_write_1h", "cache_read", "output")


def price_usage(model, u):
    """Return (usd or None, token dict). usd is None when the model has no listed price."""
    cc = u.get("cache_creation") or {}
    cw = u.get("cache_creation_input_tokens") or 0
    if cc:
        w5 = cc.get("ephemeral_5m_input_tokens") or 0
        w1 = cc.get("ephemeral_1h_input_tokens") or 0
        # if the breakdown does not add up, put the remainder at the 5-minute rate
        w5 += max(0, cw - w5 - w1)
    else:
        w5, w1 = cw, 0
    t = {"input": u.get("input_tokens") or 0, "cache_write_5m": w5, "cache_write_1h": w1,
         "cache_read": u.get("cache_read_input_tokens") or 0, "output": u.get("output_tokens") or 0}
    if model in NO_COST_MODELS:
        return 0.0, t
    if model not in PRICES:
        return None, t
    p_in, p_w5, p_w1, p_r, p_out = PRICES[model]
    if model in LONG_PROMPT_PRICES:
        thr, row = LONG_PROMPT_PRICES[model]
        if t["input"] + t["cache_read"] + w5 + w1 > thr:
            p_in, p_w5, p_w1, p_r, p_out = row
    if u.get("speed") == "fast":
        if model not in FAST_PRICES:
            return None, t
        f_in, f_out, rmul = FAST_PRICES[model]
        p_in, p_w5, p_w1, p_r, p_out = f_in, 1.25 * f_in, 2 * f_in, rmul * f_in, f_out
    usd = (t["input"] * p_in + w5 * p_w5 + w1 * p_w1 + t["cache_read"] * p_r
           + t["output"] * p_out) / 1e6
    if u.get("inference_geo") == "us":
        usd *= US_GEO_MULTIPLIER
    stu = u.get("server_tool_use") or {}
    usd += (stu.get("web_search_requests") or 0) * WEB_SEARCH_USD
    return usd, t


# ---------------------------------------------------------------------------------------------
# Transcript reading (streaming). One API response is written as several JSONL records (one per
# content block) that repeat the same usage; count each (message.id, requestId) once.
# ---------------------------------------------------------------------------------------------
class Acc:
    def __init__(self):
        self.usd = 0.0
        self.tok = collections.Counter()
        self.calls = 0
        self.unpriced = collections.Counter()   # model -> calls without a price
        self.cost_state = None   # last Claude Code "cost-state" totalCostUSD in the file

    def add(self, other):
        self.usd += other.usd
        self.tok.update(other.tok)
        self.calls += other.calls
        self.unpriced.update(other.unpriced)


def read_transcript(path, want_prompt, until=None):
    """Stream one JSONL file. Returns (Acc, by-model Acc dict, first user prompt text, first/last ts,
    title)."""
    acc = Acc()
    by_model = collections.defaultdict(Acc)
    seen = set()
    prompt = None
    first_ts = last_ts = None
    title = None
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            # cheap pre-filter: only parse lines we need
            is_asst = '"type":"assistant"' in line
            need_prompt = want_prompt and prompt is None and '"type":"user"' in line
            need_title = title is None and '"custom-title"' in line
            need_ts = '"timestamp"' in line and (first_ts is None)
            is_cost = '"type":"cost-state"' in line
            if not (is_asst or need_prompt or need_title or need_ts or is_cost):
                continue
            try:
                e = json.loads(line)
            except ValueError:
                continue
            ts = e.get("timestamp")
            if ts:
                if first_ts is None or ts < first_ts:
                    first_ts = ts
                if last_ts is None or ts > last_ts:
                    last_ts = ts
            typ = e.get("type")
            if typ == "cost-state":
                acc.cost_state = e.get("totalCostUSD")
            if typ == "custom-title" and title is None:
                title = e.get("customTitle") or e.get("title")
            if typ == "user" and want_prompt and prompt is None:
                m = e.get("message") or {}
                c = m.get("content")
                if isinstance(c, list):
                    c = "\n".join(b.get("text", "") for b in c
                                  if isinstance(b, dict) and b.get("type") == "text")
                if isinstance(c, str) and c.strip():
                    prompt = c
            if typ != "assistant":
                continue
            if until and ts and ts[:len(until)] > until:
                continue
            m = e.get("message")
            if not isinstance(m, dict):
                continue
            u = m.get("usage")
            if not u:
                continue
            key = (m.get("id") or e.get("uuid"), e.get("requestId"))
            if key in seen:
                continue
            seen.add(key)
            model = m.get("model") or "?"
            usd, tok = price_usage(model, u)
            for a in (acc, by_model[model]):
                a.calls += 1
                a.tok.update(tok)
                if usd is None:
                    a.unpriced[model] += 1
                else:
                    a.usd += usd
    return acc, by_model, prompt, first_ts, last_ts, title


# ---------------------------------------------------------------------------------------------
# Case universe from the repository indexes.
# ---------------------------------------------------------------------------------------------
SYSTEMS = ("cassandra", "hadoop", "hbase")


def md_rows(path):
    """Yield dicts for every row of every pipe table in a markdown file, keyed by header."""
    hdr = None
    for line in open(path, encoding="utf-8"):
        if not line.startswith("|"):
            hdr = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if hdr is None:
            hdr = cells
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        yield dict(zip(hdr, cells))


def load_cases(repo):
    """Return phase-2 and phase-1 lookups.
    p2[sys] = {"ids": {ID: case}, "oc": {OC number: {cases}}, "folders": {folder name: case}}
    p1[sys] = {"stems": {case-file stem: case}, "orders": {order string: case}}"""
    p2, p1 = {}, {}
    for s in SYSTEMS:
        idx = os.path.join(repo, "experiments", "OOM-exp", s, "cases", "_INDEX.md")
        d = {"ids": {}, "oc": {}, "folders": {}}
        if os.path.exists(idx):
            for r in md_rows(idx):
                if "Case" not in r or "Link" not in r:
                    continue
                links = re.findall(r"\]\((.+?\.md)(?:#[^)]*)?\)", r["Link"])
                if not links:
                    continue
                link = links[0].split("#")[0]
                parts = link.split("/")
                folder = parts[-2] if len(parts) >= 2 else os.path.splitext(parts[-1])[0]
                if folder in ("negatives", "candidates", "bypass", "convergence"):
                    folder = os.path.splitext(parts[-1])[0]
                grp = re.findall(r"\(([^()]*)\)\s*$", r["Case"])
                g = grp[0] if grp else ""
                m = re.search(r"\b([A-Z]\d+(?:-V)?)\b", g)
                cid = m.group(1) if m else folder
                d["ids"].setdefault(cid, cid)
                for alias in re.findall(r"renamed from ([A-Z]\d+)", g):
                    d["ids"].setdefault(alias, cid)
                # the OC candidate the case was made from: "from `sys:OC-N`" (Hadoop, HBase) or
                # "ID, OC-N" (Cassandra); an OC claimed by two cases is not used as evidence
                mo = (re.search(r"\bfrom\s*`?\w+:OC-(\d+)", g)
                      or re.match(r"\s*[A-Z]\d+(?:-V)?,\s*OC-(\d+)", g))
                if mo:
                    d["oc"].setdefault(mo.group(1), set()).add(cid)
                d["folders"].setdefault(folder, cid)
        # case folders on disk that the index does not list yet: identity "folder:<name>"
        cdir = os.path.join(repo, "experiments", "OOM-exp", s, "cases")
        for md in glob.glob(os.path.join(cdir, "*", "*.md")) + glob.glob(os.path.join(cdir, "*", "*", "*.md")):
            folder = os.path.basename(os.path.dirname(md))
            if os.path.splitext(os.path.basename(md))[0] == folder:
                d["folders"].setdefault(folder, "folder:" + folder)
        p2[s] = d
        e = {"stems": {}, "orders": {}}
        base = os.path.join(repo, "experiments", "capacity-enforcement-exp", s, "stage3-ai-deep-read")
        # the index sits in the stage folder or one per-person folder below it; per-person names
        # may be symlinks back to the folder itself, so no recursive glob, and dedupe by realpath
        seen_idx = set()
        for idx in sorted(glob.glob(os.path.join(base, "_INDEX.md"))
                          + glob.glob(os.path.join(base, "*", "_INDEX.md"))):
            if os.path.realpath(idx) in seen_idx:
                continue
            seen_idx.add(os.path.realpath(idx))
            for r in md_rows(idx):
                key = next((k for k in r if k.startswith("Constraint")), None)
                if key is None:
                    continue
                links = re.findall(r"\]\((cases/.+?\.md)\)", r[key])
                if not links:
                    continue
                stem = os.path.splitext(os.path.basename(links[0]))[0]
                e["stems"].setdefault(stem, stem)
                q = (r.get("Queue order") or "").strip()
                if q and q not in ("—", "-"):
                    e["orders"].setdefault(re.sub(r"\s+", " ", q), stem)
        # case files on disk that the index does not list yet
        for md in glob.glob(os.path.join(base, "cases", "*.md")):
            stem = os.path.splitext(os.path.basename(md))[0]
            e["stems"].setdefault(stem, stem)
        p1[s] = e
    return p2, p1


# ---------------------------------------------------------------------------------------------
# Attribution rule (see README.md, "Attribution rule").
# ---------------------------------------------------------------------------------------------
STAGE_RULES = [  # (regex on the Agent-tool description, phase, stage), first match wins
    (r"^s5\b|triage|clue", "P1", "5 OOM clue find"),
    (r"\b3-b\b|stage 3b|client[- ](check|trigger)", "P2", "3-b client trigger"),
    (r"\b3-a\b|stage 3a|jira check", "P2", "3-a JIRA check"),
    (r"banding|anchor", "P1", "2 AI preprocessing"),
    (r"stage[- ]?1\b|design", "P2", "1 design"),
    (r"stage[- ]?2\b|verify|stage-2 run", "P2", "2 verification"),
    (r"stage[- ]?3\b|deep read", "P1", "3 deep read"),
    (r"stage[- ]?4\b|order \d+ attempt", "P1", "4 runtime verification"),
]
EXCLUDE_PROMPT = re.compile(r"ablation-codeql")   # CodeQL ablation runs are not pipeline units
COORDINATOR = re.compile(r"^\s*You coordinate\b")  # a sub-agent that runs other sub-agents
STAGE_ORDER = {"P1": ["2 AI preprocessing", "3 deep read", "4 runtime verification",
                      "5 OOM clue find", "other (case-specific)"],
               "P2": ["1 design", "2 verification", "3-a JIRA check", "3-b client trigger",
                      "other (case-specific)"]}
PIPELINE_STAGES = {"P1": {"3 deep read", "4 runtime verification"},
                   "P2": {"1 design", "2 verification", "3-a JIRA check", "3-b client trigger"}}


def classify_stage(desc, prompt):
    if EXCLUDE_PROMPT.search(prompt or ""):
        return None, None
    d = (desc or "").lower()
    for rx, ph, st in STAGE_RULES:
        if re.search(rx, d):
            return ph, st
    return None, None


JAVA_PKG = re.compile(r"org[./]apache[./]hadoop", re.I)   # HBase source paths contain this


def first_system(text):
    """The system (cassandra / hadoop / hbase) whose name appears first in `text`, ignoring the
    Java package prefix org.apache.hadoop; None if none appears."""
    t = JAVA_PKG.sub(" ", text or "").lower()
    best = None
    for s in SYSTEMS:
        m = re.search(r"\b" + s + r"\b", t)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), s)
    return best[1] if best else None


def match_cases(text, phase, system, p2, p1):
    """Distinct cases of `phase` (None = either) and `system` named in `text`: a case folder /
    case-file name, an ID (or a former ID it was renamed from), the OC number the case was made
    from (`OC-N` or `system:OC-N`), or a phase-1 queue order (`order N`, or a `/oN/` work path).
    Returns (strong, weak): strong = named by case folder / case-file name, weak = the rest."""
    found, strong = set(), set()
    for s in ((system,) if system else SYSTEMS):
        if phase in (None, "P2"):
            d = p2[s]
            for folder, cid in d["folders"].items():
                if folder in text:
                    strong.add(("P2", s, cid))
            for m in re.finditer(r"\b" + s + r":([A-Z]\d+(?:-V)?)\b", text, re.I):
                if m.group(1) in d["ids"]:
                    found.add(("P2", s, d["ids"][m.group(1)]))
            for m in re.finditer(r"(?<![\w:-])OC-(\d+)\b|\b" + s + r":OC-(\d+)\b", text, re.I):
                oc = m.group(1) or m.group(2)
                if len(d["oc"].get(oc, ())) == 1:
                    found.add(("P2", s, next(iter(d["oc"][oc]))))
            for m in re.finditer(r"(?<![\w:./-])([A-Z]\d+(?:-V)?)(?![\w-])", text):
                if m.group(1) in d["ids"]:
                    found.add(("P2", s, d["ids"][m.group(1)]))
        if phase in (None, "P1"):
            e = p1[s]
            for stem in e["stems"]:
                if stem in text:
                    strong.add(("P1", s, stem))
            for m in re.finditer(r"\border\s+(D\s?)?(\d+)\b", text, re.I):
                q = ("D " if m.group(1) else "") + m.group(2)
                if q in e["orders"]:
                    found.add(("P1", s, e["orders"][q]))
            for m in re.finditer(r"/o(\d+)(?:a\d+)?/", text):
                if m.group(1) in e["orders"]:
                    found.add(("P1", s, e["orders"][m.group(1)]))
    return strong, found | strong


def attribute(desc, prompt, p2, p1):
    """Return (phase, system, stage, case, reason)."""
    phase, stage = classify_stage(desc, prompt)
    if EXCLUDE_PROMPT.search(prompt or ""):
        return None, None, None, None, "excluded (ablation)"
    system = first_system(desc) or first_system(prompt)
    # a transcript with no pipeline stage, or a coordinator sub-agent, counts for a case only if
    # its description names it
    if stage and not COORDINATOR.search(prompt or ""):
        texts = (desc or "", prompt or "")
    else:
        texts = (desc or "",)
    for text in texts:
        strong, weak = match_cases(text, phase, system, p2, p1)
        found = strong or weak
        if len(found) == 1:
            ph, s, cid = next(iter(found))
            return ph, s, stage or "other (case-specific)", cid, "case"
        if len(found) > 1:
            return phase, system, stage, None, "several cases"
    return phase, system, stage, None, "no case"


# ---------------------------------------------------------------------------------------------
def pct(values, q):
    """Linear-interpolation percentile (same as numpy's default)."""
    v = sorted(values)
    if not v:
        return 0.0
    k = (len(v) - 1) * q
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def fmt_tok(n):
    return f"{n / 1e6:.2f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--projects-dir", default=os.path.expanduser(
        "~/.claude/projects/-proj-misconfiguration-PG0-git-repos-Misconfiguration"))
    ap.add_argument("--repo", default=os.path.abspath(os.path.join(os.path.dirname(
        os.path.abspath(__file__)), "..", "..")))
    ap.add_argument("--json")
    ap.add_argument("--cases-csv")
    ap.add_argument("--transcripts-csv")
    ap.add_argument("--until", help="ignore API calls recorded after this UTC time "
                    "(ISO 8601, e.g. 2026-12-10T07:28:00Z); transcripts that start later are skipped")
    a = ap.parse_args()
    until = a.until.rstrip("Z") if a.until else None   # compared as a prefix of the timestamps

    p2, p1 = load_cases(a.repo)
    pd = a.projects_dir
    mains = sorted(glob.glob(os.path.join(pd, "*.jsonl")))
    subs = sorted(glob.glob(os.path.join(pd, "*", "subagents", "**", "*.jsonl"), recursive=True))

    rows = []           # one per transcript
    by_model = collections.defaultdict(Acc)
    earliest = latest = None
    for path in mains + subs:
        is_sub = "/subagents/" in path
        acc, bm, prompt, t0, t1, title = read_transcript(path, want_prompt=is_sub,
                                                         until=until)
        if until and t0 and t0[:len(until)] > until:
            continue
        for k, v in bm.items():
            by_model[k].add(v)
        if t0 and (earliest is None or t0 < earliest):
            earliest = t0
        if t1 and (latest is None or t1 > latest):
            latest = t1
        session = os.path.relpath(path, pd).split(os.sep)[0].replace(".jsonl", "")
        desc = ""
        if is_sub:
            meta = path[:-len(".jsonl")] + ".meta.json"
            if os.path.exists(meta):
                try:
                    desc = json.load(open(meta)).get("description", "") or ""
                except ValueError:
                    pass
            ph, s, st, cid, why = attribute(desc, prompt, p2, p1)
            kind = "attributed" if cid else "unattributed"
        else:
            ph = s = st = cid = None
            why = "main session"
            kind = "orchestration"
        rows.append({"session": session, "file": os.path.relpath(path, pd), "kind": kind,
                     "phase": ph, "system": s, "stage": st, "case": cid, "reason": why,
                     "description": desc if is_sub else (title or ""), "acc": acc,
                     "first_ts": t0, "last_ts": t1})

    total = Acc()
    for r in rows:
        total.add(r["acc"])
    out = {"price_source": PRICE_SOURCE, "projects_dir": pd, "transcripts": len(rows),
           "main_sessions": len(mains), "subagent_transcripts": len(subs),
           "earliest": earliest, "latest": latest}

    P = print
    P(f"# Model cost at API list price — {len(mains)} main sessions, {len(subs)} sub-agent transcripts")
    try:
        head = subprocess.run(["git", "-C", a.repo, "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
    except OSError:
        head = "?"
    out["repo_head"] = head
    out["until"] = a.until
    P(f"Transcripts: {pd}" + (f" (API calls up to {a.until})" if a.until else ""))
    P(f"Case indexes: {a.repo} at commit {head} (plus its working tree)")
    P(f"Time span of records: {earliest} .. {latest}")
    P(f"Prices: {PRICE_SOURCE}")
    P("")
    P("## By model")
    P("| Model | API calls | Input (M) | Cache write 5m (M) | Cache write 1h (M) | Cache read (M) | Output (M) | USD |")
    P("|---|---:|---:|---:|---:|---:|---:|---:|")
    unpriced = collections.Counter()
    out["by_model"] = {}
    for mdl, acc in sorted(by_model.items(), key=lambda kv: -kv[1].usd):
        unpriced.update(acc.unpriced)
        usd = "unpriced" if acc.unpriced else f"{acc.usd:,.2f}"
        P(f"| {mdl} | {acc.calls:,} | " + " | ".join(fmt_tok(acc.tok[k]) for k in TOKEN_TYPES)
          + f" | {usd} |")
        out["by_model"][mdl] = {"calls": acc.calls, "usd": acc.usd, **dict(acc.tok),
                                "unpriced_calls": sum(acc.unpriced.values())}
    P(f"| **all** | {total.calls:,} | " + " | ".join(fmt_tok(total.tok[k]) for k in TOKEN_TYPES)
      + f" | **{total.usd:,.2f}** |")
    P("")
    P("Unpriced models (no list price; their calls are left out of every USD figure): "
      + (", ".join(f"{m} ({n} calls)" for m, n in unpriced.items()) or "none"))
    out["unpriced"] = dict(unpriced)

    # headline split
    split = collections.OrderedDict((k, Acc()) for k in
                                    ("attributed", "unattributed", "orchestration"))
    for r in rows:
        split[r["kind"]].add(r["acc"])
    P("")
    P("## Headline split")
    P("| Bucket | Transcripts | USD | Share of all USD |")
    P("|---|---:|---:|---:|")
    out["split"] = {}
    for k, acc in split.items():
        n = sum(1 for r in rows if r["kind"] == k)
        sh = acc.usd / total.usd if total.usd else 0
        P(f"| {k} | {n} | {acc.usd:,.2f} | {sh:.1%} |")
        out["split"][k] = {"transcripts": n, "usd": acc.usd, "share": sh, **dict(acc.tok)}
    P(f"| total | {len(rows)} | {total.usd:,.2f} | 100.0% |")

    # per phase x system x stage
    groups = collections.defaultdict(lambda: {"acc": Acc(), "n": 0, "cases": collections.defaultdict(float)})
    for r in rows:
        if r["kind"] != "attributed":
            continue
        g = groups[(r["phase"], r["system"], r["stage"])]
        g["acc"].add(r["acc"])
        g["n"] += 1
        g["cases"][r["case"]] += r["acc"].usd
    P("")
    P("## Attributed: per phase × system × stage (USD per case = sum of that case's transcripts in the stage)")
    P("| Phase | System | Stage | Transcripts | Cases | USD | Median USD/case | p90 USD/case | "
      "Input (M) | Cache write 5m (M) | Cache write 1h (M) | Cache read (M) | Output (M) |")
    P("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    out["stages"] = []
    for (ph, s, st) in sorted(groups, key=lambda k: (k[0], k[1], STAGE_ORDER[k[0]].index(k[2]))):
        g = groups[(ph, s, st)]
        vals = list(g["cases"].values())
        P(f"| {ph} | {s} | {st} | {g['n']} | {len(vals)} | {g['acc'].usd:,.2f} | "
          f"{statistics.median(vals):,.2f} | {pct(vals, 0.9):,.2f} | "
          + " | ".join(fmt_tok(g["acc"].tok[k]) for k in TOKEN_TYPES) + " |")
        out["stages"].append({"phase": ph, "system": s, "stage": st, "transcripts": g["n"],
                              "cases": len(vals), "usd": g["acc"].usd,
                              "median_usd_per_case": statistics.median(vals),
                              "p90_usd_per_case": pct(vals, 0.9), **dict(g["acc"].tok)})

    # pipeline cost per case (pipeline stages only), per phase x system
    percase = collections.defaultdict(lambda: collections.defaultdict(float))
    stages_seen = collections.defaultdict(lambda: collections.defaultdict(set))
    for r in rows:
        if r["kind"] == "attributed" and r["stage"] in PIPELINE_STAGES[r["phase"]]:
            percase[(r["phase"], r["system"])][r["case"]] += r["acc"].usd
            stages_seen[(r["phase"], r["system"])][r["case"]].add(r["stage"])
    P("")
    P("## Pipeline stages summed per case (P1: stages 3+4; P2: stages 1, 2, 3-a, 3-b), over the cases seen in any of them")
    P("| Phase | System | Cases | Cases with all stages in transcripts | USD | Median USD/case | p90 USD/case | Median USD/case (all-stage cases) |")
    P("|---|---|---:|---:|---:|---:|---:|---:|")
    out["per_case_pipeline"] = []
    for key in sorted(percase):
        vals = list(percase[key].values())
        full = [percase[key][c] for c, sts in stages_seen[key].items()
                if sts >= PIPELINE_STAGES[key[0]]]
        medfull = f"{statistics.median(full):,.2f}" if full else "—"
        P(f"| {key[0]} | {key[1]} | {len(vals)} | {len(full)} | {sum(vals):,.2f} | "
          f"{statistics.median(vals):,.2f} | {pct(vals, 0.9):,.2f} | {medfull} |")
        out["per_case_pipeline"].append({"phase": key[0], "system": key[1], "cases": len(vals),
                                         "cases_all_stages": len(full), "usd": sum(vals),
                                         "median": statistics.median(vals),
                                         "p90": pct(vals, 0.9),
                                         "median_all_stages": statistics.median(full) if full else None})

    # unattributed breakdown
    ub = collections.defaultdict(lambda: [0, Acc()])
    for r in rows:
        if r["kind"] == "unattributed":
            k = (r["reason"], f"{r['phase']} / {r['stage']}" if r["stage"] else "no pipeline stage")
            ub[k][0] += 1
            ub[k][1].add(r["acc"])
    P("")
    P("## Unattributed sub-agent transcripts (shared / unattributed), by reason")
    P("| Reason | Stage label | Transcripts | USD |")
    P("|---|---|---:|---:|")
    out["unattributed"] = []
    for k in sorted(ub, key=lambda k: -ub[k][1].usd):
        P(f"| {k[0]} | {k[1]} | {ub[k][0]} | {ub[k][1].usd:,.2f} |")
        out["unattributed"].append({"reason": k[0], "stage": k[1], "transcripts": ub[k][0],
                                    "usd": ub[k][1].usd})

    # per session
    ps = collections.defaultdict(lambda: {"title": "", "orch": Acc(), "att": Acc(), "un": Acc(),
                                          "n_att": 0, "n_un": 0, "t0": None})
    for r in rows:
        x = ps[r["session"]]
        if r["kind"] == "orchestration":
            x["orch"].add(r["acc"]); x["title"] = r["description"]; x["t0"] = r["first_ts"]
        elif r["kind"] == "attributed":
            x["att"].add(r["acc"]); x["n_att"] += 1
        else:
            x["un"].add(r["acc"]); x["n_un"] += 1
    P("")
    P("## Per session (orchestration = the main session's own calls)")
    P("| Session | Title | Start | Orchestration USD | Attributed sub-agents (n / USD) | Shared / unattributed sub-agents (n / USD) |")
    P("|---|---|---|---:|---:|---:|")
    out["sessions"] = []
    for sid in sorted(ps, key=lambda s: ps[s]["t0"] or ""):
        x = ps[sid]
        P(f"| {sid[:8]} | {(x['title'] or '')[:50]} | {(x['t0'] or '')[:16]} | {x['orch'].usd:,.2f} | "
          f"{x['n_att']} / {x['att'].usd:,.2f} | {x['n_un']} / {x['un'].usd:,.2f} |")
        out["sessions"].append({"session": sid, "title": x["title"], "start": x["t0"],
                                "orchestration_usd": x["orch"].usd,
                                "attributed_n": x["n_att"], "attributed_usd": x["att"].usd,
                                "unattributed_n": x["n_un"], "unattributed_usd": x["un"].usd})

    # cross-check: Claude Code's own in-process cost counter, where a main session recorded one
    cs_their = cs_ours = 0.0
    cs_n = 0
    sess_usd = collections.defaultdict(float)
    for r in rows:
        sess_usd[r["session"]] += r["acc"].usd
    for r in rows:
        if r["kind"] == "orchestration" and r["acc"].cost_state:
            cs_n += 1
            cs_their += r["acc"].cost_state
            cs_ours += sess_usd[r["session"]]
    P("")
    P("## Cross-check against Claude Code's own cost counter")
    P(f"{cs_n} main sessions carry a `cost-state` record (Claude Code's running cost of the session "
      f"process, sub-agents included). Their last values sum to USD {cs_their:,.2f}; this script's "
      f"total for the same sessions (main + sub-agents) is USD {cs_ours:,.2f} "
      f"({(cs_ours / cs_their - 1) if cs_their else 0:+.1%}).")
    out["cost_state_check"] = {"sessions": cs_n, "claude_code_usd": cs_their, "this_script_usd": cs_ours}

    if a.json:
        with open(a.json, "w") as fh:
            json.dump(out, fh, indent=1)
    if a.cases_csv:
        cc = collections.defaultdict(lambda: [0, Acc()])
        for r in rows:
            if r["kind"] == "attributed":
                k = (r["phase"], r["system"], r["stage"], r["case"])
                cc[k][0] += 1
                cc[k][1].add(r["acc"])
        with open(a.cases_csv, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["phase", "system", "stage", "case", "transcripts", "usd"] + list(TOKEN_TYPES))
            for k in sorted(cc):
                w.writerow(list(k) + [cc[k][0], f"{cc[k][1].usd:.4f}"]
                           + [cc[k][1].tok[t] for t in TOKEN_TYPES])
    if a.transcripts_csv:
        with open(a.transcripts_csv, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["file", "kind", "phase", "system", "stage", "case", "reason", "description",
                        "calls", "usd"] + list(TOKEN_TYPES))
            for r in rows:
                w.writerow([r["file"], r["kind"], r["phase"], r["system"], r["stage"], r["case"],
                            r["reason"], r["description"], r["acc"].calls, f"{r['acc'].usd:.4f}"]
                           + [r["acc"].tok[t] for t in TOKEN_TYPES])


if __name__ == "__main__":
    main()
