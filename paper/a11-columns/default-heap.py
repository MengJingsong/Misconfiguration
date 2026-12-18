#!/usr/bin/env python3
"""A11 / reviewer weakness W1 — FIRST DRAFT of the "OOM at the shipped default heap?" column.

Reads (never hand-typed results):
  - experiments/OOM-exp/<system>/cases/_INDEX.md through paper/results.py (the same true-positive set as
    paper/upstream-report/candidates.py: Cassandra 55, Hadoop 19, HBase 10);
  - for each row, its case file (the Link cell; only the Summary and the stage-2 sections "## 3." onward, so the
    stage-1 predictions are not read as results) and, if present, its stage-3-b file
    (experiments/OOM-exp/<system>/stage3b-client-trigger/<case>.md);
  - the shipped default heaps from experiments/measure-lib/systems.json.

Writes paper/a11-columns/default-heap-draft.md.

Method: in each source, find every clause that names the shipped default heap (per-system patterns below; Cassandra
mentions of 15,872 that are the direct-memory limit are skipped), classify the clause by keyword, and take the first
source that names the default at all (index row, then case file, then stage-3-b file). A row is marked "check"
whenever the extraction is not unambiguous: clauses disagree, the category came from the case file or the stage-3-b
file rather than the index, the default is only implied, a later source disagrees with the earlier one, the endpoint
is direct memory, or (Cassandra) only 15,872 MiB was run (see CASSANDRA_NOTE).

VM-limit rows (owner ruling 2026-12-10: `Requested array size exceeds VM limit` is not a heap OOM) are classified from
paper/a11-columns/vm-limit-cases.md through the VM_LIMIT table, not by the keyword rules, and are marked "check".

Usage: python3 paper/a11-columns/default-heap.py   (prints the summary; writes the draft)

paper/draft/gen-numbers.py imports this file and calls collect() (it writes nothing) for the Def* macros; a row is
matched to its index row by the case-file path (`path`), not by case id.
"""
import importlib.util, json, os, re, collections, datetime, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location('results', os.path.join(ROOT_DIR, 'paper', 'results.py'))
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
OOM = os.path.join(ROOT_DIR, 'experiments', 'OOM-exp')
OUT = os.path.join(HERE, 'default-heap-draft.md')
SYSTEMS = ('cassandra', 'hadoop', 'hbase')

# The two VM-limit categories (owner ruling 2026-12-10, `OutOfMemoryError: Requested array size exceeds VM limit` is not
# a heap OOM) are set only through VM_LIMIT below, never by the keyword rules.
YES_MULTI = 'yes – heap OOM at default only in an exploratory multi-frame run (1/1); single frame: VM limit'
LOST_VM = 'no – process lost at default, not a heap OOM (VM limit)'
OWN_BOUND = 'no – by own bound (not run)'
CATS = ['yes', YES_MULTI, 'no – service loss only', LOST_VM, 'no – survives', OWN_BOUND, 'boundary below default',
        'mixed / conditional', 'not run at default']

# Cassandra: systems.json says 15,872 MiB, but conf/cassandra-env.sh:51-56 (cassandra-5.0.9) sets the heap cap to
# 15,872 MiB only under CMS and 31,744 MiB otherwise; conf/jvm11-server.options:63 ships -XX:+UseG1GC (CMS commented
# out at :41), so on a 125 GiB node the shipped heap is 31,744 MiB and 15,872 MiB is the auto direct limit
# (heap_limit / 2, cassandra-env.sh:60). Several case files call 31,744 MiB "the shipped heap" (U18, B30, B26, B16,
# C10 stage-3-b files) while R22/B23 call 15,872 MiB "cassandra-env's heap". Both are accepted as "at the default"
# here; a row whose only default run is 15,872 MiB is marked "check".
# 2026-12-09 (TODO A17, owner): systems.json corrected to 31,744 MiB; a row whose only default-heap run is 15,872 MiB
# is labelled "below the shipped default" in the "Default run at" column (A17 step 2), and keeps its category.
BELOW = '15,872 MiB only: below the shipped default'
CASSANDRA_NOTE = ('the shipped heap is 31,744 MiB on 125 GiB nodes: cassandra-env.sh:51-56 + jvm11-server.options:63 '
                  '(G1); systems.json said 15,872 MiB until 2026-12-09 (TODO A17), the CMS cap and the auto direct '
                  'limit there; on nodes '
                  'with ≈ 31 GiB RAM half of RAM is ≈ 15,872 MiB (e.g. B20 case file:440, ms0640), so which value is '
                  '"the default" depends on the node each case ran on')

DEF_RE = {
    'cassandra': re.compile(r"15,?872 ?MiB|15,?872M\b|31,?744 ?MiB|\b31 GiB\b|cassandra-env(?:\.sh)?(?:'s)? (?:own |default )?heap"
                            r"|cassandra-env default|cassandra-env(?:\.sh)? pairings?|shipped (?:31,744 MiB )?heap(?! dump)|auto heap \(?31(?:,744 MiB| GiB)?", re.I),
    'hadoop': re.compile(r"JVM[- ]default|shipped (?:JVM-)?default|default heap|30\.0\]? GiB|shipped 30 GiB|\bdefault (?=\d+/\d)", re.I),
    'hbase': re.compile(r"JVM[- ]default|shipped (?:JVM-)?default|default heap|30\.0\]? GiB|shipped 30 GiB|\bdefault (?=\d+/\d)", re.I),
}
DIRECT_BEFORE = re.compile(r'direct(?: limit of| auto| memory| \(?auto\)?)?\s*$|direct\s+$|/\s*$', re.I)

# Category keywords, tested on the clause window around the default-heap mention (most specific first).
NOT_RUN = re.compile(r'not run|not reached|not tested|was not run|untested|would resolve', re.I)
# negated outcome phrases are removed before the YES test ("no OOM" must not count as an OOM)
NEGATED = re.compile(r'no (?:\w+ )?OOM\w*|without (?:an? )?OOM|did not (?:fail|OOM|reach OOM)\w*|not fail\w*|'
                     r'\b0/\d+\b(?: OOM)?|no exit|no OOM line|verified-OOM|verified-gap|\S*OnOutOfMemoryError\S*|OOM dumps?', re.I)
SERVICE = re.compile(r'service[- ]loss|serves? ≈ 0|lost without OOM|without OOM|GC (?:service loss|thrash)(?! .*OOM)|'
                     r'replica drops|timeouts? \(no OOM|ZooKeeper-expiry abort', re.I)
SURVIVE = re.compile(r'surviv|\b0/\d+\b|no (?:\w+ )?OOM|none at|alive|allocated harmlessly|not entered|count cap holds|'
                     r'NM up|did not OOM', re.I)
YES = re.compile(r'\bOOMs?\b|OutOfMemoryError|kill(?:s|ed)?\b|kill -9|halt|exit(?:s|ed)?\b|\bfails?\b|'
                 r'Java heap space|GC overhead|\b[1-9]\d*/\d+\b|\b[1-9]\d*/\d+ starts', re.I)
BOUNDARY = re.compile(r'(?:heap |NM-exit )?boundary\s*(?:is\s*)?(?:above\s*)?(?:between\s*)?'
                      r'(?:\(\s*[\d.]+\s*,\s*[\d.]+\s*\]\s*GiB|[\d.,]+(?:\s*(?:[–-]|and)\s*[\d.,]+)?\s*(?:GiB|MiB))', re.I)
DIRECT_ENDPOINT = re.compile(r'direct(?:-buffer)? OOM|Direct buffer memory|OutOfDirectMemory|Netty direct', re.I)

# Hand-maintained overrides: ONLY rows whose text cannot be parsed by the rules above. Each cites file:line.
# (system, case) -> (category, evidence, source)
# Rows the owner has checked (2026-12-17, paper/a11-columns/check-proposals.md D1 and D2; evidence in step0/). A row
# here is no longer marked "check". Value None: confirm the category the rules above produce (the A17 frozen category);
# otherwise (category, evidence, source). OWN_BOUND: a bound that does not grow with the heap keeps the held memory
# below the shipped budget, from the paper check, not a run (handoff step 1).
P0 = 'paper/a11-columns/step0/'
P2 = 'paper/a11-columns/step0/round2/'
P3 = 'paper/a11-columns/step0/batchB/'
OWNER_RAN = {('cassandra', 'U2'): '31,744 MiB', ('cassandra', 'C10'): '31,744 MiB',
             ('cassandra', 'B9'): '15,872 MiB direct only (heap 4 GiB)', ('cassandra', 'U10'): '31,744 MiB',
             ('cassandra', 'B16'): '31,744 MiB', ('cassandra', 'B21'): BELOW, ('cassandra', 'R21'): BELOW,
             ('cassandra', 'B29'): BELOW, ('cassandra', 'U13'): BELOW, ('cassandra', 'U3'): BELOW,
             ('cassandra', 'B17'): '31,744 MiB'}
OWNER = {
    ('cassandra', 'B13'): None, ('cassandra', 'B19'): None, ('cassandra', 'U18'): None, ('cassandra', 'B30'): None,
    # A11 batch A1 re-runs, owner confirmed 2026-12-17
    ('cassandra', 'C2'): None, ('cassandra', 'C9'): None,
    # Round 2, owner 2026-12-17 (paper/a11-columns/check-proposals-2.md E1-E5; evidence in step0/round2/)
    ('cassandra', 'R20'): None, ('cassandra', 'B23'): None, ('cassandra', 'U17'): None,
    ('cassandra', 'R22'): None, ('cassandra', 'U15'): None, ('cassandra', 'B25'): None, ('cassandra', 'B26'): None,
    ('hadoop', 'U3'): None, ('hadoop', 'U34'): None, ('hadoop', 'B13'): None,
    ('cassandra', 'U3'): ('not run at default', 'the only 31,744 MiB attempt was invalid (JVM killed at start, no client); '
                          '15,872 MiB heap (hand-set) 0/3 OOM, GC service loss, load grew with the heap, 180 s window',
                          P2 + 'cassandra-U3.md'),
    ('cassandra', 'R7'): (OWN_BOUND, '32 writers x 2 copies of a 16 MiB mutation + pools ~1,210 MiB (<= 1,722 MiB), ~11 % of '
                          '15,872 MiB direct, nothing grows with the heap; 60 s at the shipped direct limit alive',
                          P2 + 'cassandra-R7.md'),
    ('cassandra', 'U10'): ('boundary below default', 'no OOM up to 48 concurrent queries at 31,744 MiB (0/1, STW <= 6 %); '
                           'largest failing heap 16 GiB 3/3; 5 s read timeout; one run', P2 + 'cassandra-U10.md'),
    ('cassandra', 'B16'): ('yes', 'heap OOM 3/3 at 31,744 MiB with 6 concurrent reads (ms0611, aarch64, its own auto heap '
                           '31,744 MiB)', P2 + 'cassandra-B16.md'),
    ('cassandra', 'U12'): (OWN_BOUND, 'per-thread scratch buffer <= ~3,688 MiB (Java array cap) x 2 compaction threads '
                           '(one data directory) <= 7.4 GiB, ~47 % of 15,872 MiB direct; flush, streaming and index-build '
                           'sites not run', P2 + 'cassandra-U12.md'),
    ('cassandra', 'B29'): ('not run at default', '15,872 MiB heap only (below the shipped default), one run; load grows '
                           'with the heap (Q 8 to 64), a fixed 96 queries, 5 s read deadline', P2 + 'cassandra-B29.md'),
    ('cassandra', 'B21'): ('boundary below default', 'OOM at 2 and 4 GiB, none at 8 GiB or 15,872 MiB heap; 32 ReadStage '
                           'threads x 10 s timeout cap ~11 GiB; larger rows not run at >= 8 GiB', P2 + 'cassandra-B21.md'),
    ('cassandra', 'B20'): ('not run at default', 'largest heap run 5 GiB; the 15,872 MiB is a "would resolve" sentence; '
                           'held page grows with the partition', P2 + 'cassandra-B20.md'),
    ('cassandra', 'U13'): (OWN_BOUND, '2 GiB per-trie limit x 2 flush writers ~4 GiB at any heap (~26 % of 15,872 MiB '
                           'direct); 15,872 / 7,936 MiB survived; one data directory, default flush writers',
                           P2 + 'cassandra-U13.md'),
    ('cassandra', 'R21'): ('not run at default', "OOM 3/3 only at 15,872 MiB heap (R16's reading; the shipped heap of a node "
                           'with <= 31 GiB RAM); 31,744 MiB not run', '…/cassandra/cases/memtable_heap_space--stale-btree-'
                           'updater-pins-discarded-memtables/memtable_heap_space--stale-btree-updater-pins-discarded-'
                           'memtables.md:547'),
    ('hadoop', 'U6'): ('yes', 'NameNode OutOfMemoryError: GC overhead limit exceeded at the 30.0 GiB default heap, 2/2 '
                       '(third run not made, amendment A4)', P2 + 'hadoop-U6.md'),
    ('hadoop', 'B33'): ('mixed / conditional', '30.0 GiB, same load (137 apps): OOM and exit 2/3, GC service loss to the '
                        '45 min cap 1/3', P2 + 'hadoop-B33.md'),
    ('hbase', 'B4'): ('mixed / conditional', 'RegionServer 0/6 OOM (GC service loss, ZooKeeper-expiry abort); HMaster Java '
                      'heap space 1/3, ~228 s after its own abort', P2 + 'hbase-B4.md'),
    ('hbase', 'B9'): ('no – service loss only', '30.0 GiB: no OOM 3/3 in 1,200 s, >= 96.9 % in GC, ZooKeeper-expiry abort; '
                      'heap boundary 4 GiB', P2 + 'hbase-B9.md'),
    ('cassandra', 'R1-V'): (OWN_BOUND, 'memtable_offheap_space heap/4 (hard) + file_cache_size min(512, heap/4): <= ~52 % '
                            'of a 125 GiB host; endpoint was a container memcg kill (both pools ship switched off)',
                            P2 + 'paper-check/R1-V.md'),
    ('cassandra', 'S2'): ('not run at default', 'not measured: the 8 GiB survival was one fixed 90 s burst; the MutationStage '
                          'backlog has no bound that does not grow with the heap', P2 + 'paper-check/S2.md'),
    ('cassandra', 'U2'): ('yes', 'direct OOM then forced heap OOM and kill -9 at 31,744 MiB heap / 15,872 MiB direct, '
                          '3/3 (AT1-3), also AU1 1/1 and 3-b T-A-1 1/1', P0 + 'check/cassandra-U2.md'),
    ('cassandra', 'B9'): ('mixed / conditional', 'at the shipped 15,872 MiB direct limit (heap 4 GiB): the unscaled '
                          '128-connection burst survives 1/1; the half-sent ~1,000-connection variant (3-b HS-auto) '
                          'reaches a direct OOM 1/1', P0 + 'check/cassandra-B9.md'),
    ('cassandra', 'C10'): ('boundary below default', 'no OOM up to 120 readers at 31,744 MiB (0/1, GC <= 20 %); largest '
                           'failing heap 8 GiB; one run, stand-in topology', P0 + 'check/cassandra-C10.md'),
    ('cassandra', 'C1'): (OWN_BOUND, 'receive-queue capacity 4 MiB, endpoint 128 MiB and global 512 MiB reserves are fixed; '
                          '8 peers hold <= ~757 MiB; 15,872 MiB direct needs ~3,790 loaded peers', P0 + 'paper-check/C1.md'),
    ('cassandra', 'S1'): (OWN_BOUND, 'every holder has a fixed cap: <= ~2.1-2.6 GiB, 13-17 % of 15,872 MiB direct; '
                          '32 MutationStage permits and 16 MiB max_mutation_size stop the load from scaling',
                          P0 + 'paper-check/S1.md'),
    ('cassandra', 'C8'): (OWN_BOUND, 'global SAI segment limiter ~1 GiB (yaml, shared by all builders); all terms ~29 % '
                          'of 31,744 MiB; holds only at heaps <= ~1.5 GiB', P0 + 'paper-check/C8.md'),
    ('cassandra', 'R18'): (OWN_BOUND, 'holder is JNA native memory (not heap or direct); endpoint was a 2,560 MiB '
                           'container memcg kill; a host-level kill needs ~95 GiB native, >= 3.2 TiB Index.db',
                           P0 + 'paper-check/R18.md'),
    ('cassandra', 'C5'): ('not run at default', 'not measured: at the case topology (64 down nodes) ~7 % of 15,872 MiB '
                          'direct; an OOM needs ~1,045 destinations down at once', P0 + 'paper-check/C5.md'),
    ('cassandra', 'B31'): ('not run at default', 'not measured: handshake rate falls as 1/N; ~65 h to fill 31,744 MiB, '
                           'a 4 h cap reaches ~25 % of the heap', P0 + 'paper-check/B31.md'),
    # Batch B, owner 2026-12-18 (paper/a11-columns/check-proposals-3.md F1-F5; paper checks in step0/batchB/). R13 and
    # U7 lost their round-2 "not run" rows: they were run at the shipped budget (A17 README rows, owner to confirm).
    ('cassandra', 'B27'): None, ('cassandra', 'B10'): None,
    ('cassandra', 'B17'): ('boundary below default', 'CAL-31G at 31,744 / 15,872 MiB: c = 12 to 96 at k = 6, no OOM (0/1), '
                           'old-gen after GC <= 85 %, STW <= 16 %, most reads cancelled by the 5 s timeout; largest failing '
                           'budget 8 GiB heap 3/3; one sweep',
                           '…/cassandra/cases/cql-row-limit--in-order-by-limit-after-materialization/'
                           'cql-row-limit--in-order-by-limit-after-materialization.md:468'),
    ('cassandra', 'U4'): ('not run at default', "not measured: at every budget >= 4 GiB the same load fails first in Netty "
                          "direct memory in Message.encode (C2's holder), which the case's frozen rules do not count",
                          P3 + 'U4.md'),
    ('cassandra', 'C4'): (OWN_BOUND, 'holder is JNA native memory (index summaries), outside the heap and direct limits; '
                          'endpoints were 2-3 GiB container kills; a host kernel kill is not counted (owner, as R18)',
                          P3 + 'C4.md'),
    ('hadoop', 'C5'): ('yes', 'xceiver "Java heap space" OOM at the 30.0 GiB default heap 3/3 (k = 1,277 / 1,297 / 1,278); '
                       'the "service loss" wording is the full-GC thrash after the OOM', P0 + 'check/hadoop-C5.md'),
    ('hbase', 'B11'): ('yes', 'RegionServer OOM and exit at the 30.0 GiB default heap 3/3 once memstore and block cache are '
                       'filled to their shipped capacities (condition); without the fill 0/1', P0 + 'check/hbase-B11.md'),
}

OVERRIDE = {
    ('cassandra', 'R21'): ('yes', "largest failing budget is R16's 15,872 MiB result (U-T OOM 3/3 ...), reused; only the "
                           "patched P16-T-1 survived at 15,872 MiB",
                           '…/cassandra/cases/memtable_heap_space--stale-btree-updater-pins-discarded-memtables/'
                           'memtable_heap_space--stale-btree-updater-pins-discarded-memtables.md:547'),
    ('cassandra', 'B26'): ('mixed / conditional', "All-tables 60 s session OOMs at 15,872 MiB and at 31,744 MiB; "
                           "single-table 10 s session survives at 4 GiB and 8 GiB (default not run)",
                           '…/cassandra/cases/_INDEX.md:168'),
    ('hadoop', 'B13'): ('not run at default', 'Tail dropped for the 8 h cap: T7S-def (17:53), X245 (19:50) and I3 '
                        'at T7S load (the Summary line 43 default-heap "→ OOM" is the stage-1 prediction)',
                        '…/hadoop/cases/yarn.nodemanager.container-diagnostics-maximum-size--stderr-glob-names-joined-'
                        'capacity-kept/yarn.nodemanager.container-diagnostics-maximum-size--stderr-glob-names-joined-'
                        'capacity-kept.md:587'),
}

# VM-limit cases (owner ruling 2026-12-10): rows whose default-heap reading ends in `OutOfMemoryError: Requested array
# size exceeds VM limit`, which is no longer counted as a heap OOM. The index text of these rows says "kill -9 ... 3/3
# at the shipped 31,744 MiB" / "status 255 / exit 1 ... at the JVM-default 30.0 GiB", which the keyword rules above read
# as "yes"; the classification here is the one of paper/a11-columns/vm-limit-cases.md (section 4 "Class" and section 5
# "Annotation" of each case). Keyed by (system, case): Hadoop also has a B30 and Cassandra a U3, which are not affected.
# (system, case) -> (category, evidence, source, "Default run at")
VM_LIMIT = {
    # U18 §2-§5: one frame at 31,744 MiB = VM limit -> kill -9 3/3; real heap OOM at 31,744 MiB only with 17 concurrent
    # 1.90 GiB frames (OMULTI_r1, 1/1, exploratory); one 1.90 GiB frame survives at 31,744 MiB (THEAPDEF_r1, 1/1).
    ('cassandra', 'U18'): (YES_MULTI, 'single frame: VM limit → shipped kill -9 3/3 at 31,744 MiB (not a heap OOM); '
                           '17 concurrent 1.90 GiB frames → Java heap space + kill 1/1 (exploratory); one 1.90 GiB '
                           'frame alive 1/1', 'paper/a11-columns/vm-limit-cases.md (U18 §2–§5)', '31,744 MiB'),
    # B30 §2-§5: n = 2^31-1 at 31,744 MiB = VM limit -> kill -9 3/3; one n = 2,147,483,645 frame survives (THEAPDEF_r1);
    # two such frames -> Java heap space + kill (OMULTI_r1, 1/1, exploratory).
    ('cassandra', 'B30'): (YES_MULTI, 'single frame n = 2³¹ − 1: VM limit → shipped kill -9 3/3 at 31,744 MiB (not a '
                           'heap OOM); one n = 2,147,483,645 frame survives 1/1; two such frames → Java heap space + '
                           'kill 1/1 (exploratory)', 'paper/a11-columns/vm-limit-cases.md (B30 §2–§5)', '31,744 MiB'),
    # U3 §2-§5: VM limit -> YarnUncaughtExceptionHandler halt, RM exit 255 3/3 at the JVM-default 30.0 GiB; real heap OOM
    # (2 GiB claim) only at <= 3 GiB; concurrent launches by code only, not run.
    ('hadoop', 'U3'): (LOST_VM, 'VM limit → RM halts (YarnUncaughtExceptionHandler), exit 255, 3/3 at the JVM-default '
                       '30.0 GiB; real heap OOM (2 GiB claim) only at ≤ 3 GiB (run); concurrent launches not run',
                       'paper/a11-columns/vm-limit-cases.md (U3 §2–§5)', ''),
    # U34 §2-§5: VM limit -> NameNode.main terminate(1), 9/9 starts at the JVM-default 30.0 GiB; the outage does not need
    # the OOM (I1: still 9/9 failed starts); real heap OOM only with 2^30-1 keys at 2 GiB (3/3), none at 8 GiB.
    ('hadoop', 'U34'): (LOST_VM, 'VM limit → NameNode exits 1 at every start, 9/9 at the JVM-default 30.0 GiB (outage '
                        'does not need the OOM); real heap OOM only with 2³⁰ − 1 keys at 2 GiB (3/3), none at 8 GiB',
                        'paper/a11-columns/vm-limit-cases.md (U34 §2–§5)', ''),
}


# A17 shipped-heap re-runs (owner 2026-12-09/10): key Cassandra cases re-run at the shipped 31,744 MiB with a frozen
# design and a matched control, 3 counted runs each. Their category (column "A11 category at 31,744 MiB" of
# experiments/OOM-exp/cassandra/default-heap/README.md, frozen category before any owner call) replaces every other
# source for that case, including VM_LIMIT (U18 and B30 reached a real heap OOM 3/3 there). Parsed, not copied.
# A phase-2 owner ruling written in that cell (bold category, e.g. U17 2026-12-10) is used; the frozen output stays there.
A17_README = os.path.join(OOM, 'cassandra', 'default-heap', 'README.md')


def a17_results():
    out = {}
    if not os.path.isfile(A17_README):
        return out
    lines = open(A17_README).read().split('\n')
    try:
        start = next(i for i, l in enumerate(lines) if l.startswith('| Case | D-T'))
    except StopIteration:
        return out
    for n, l in enumerate(lines[start + 2:], start + 3):
        if not l.startswith('| '):
            break
        c = [x.strip() for x in l.strip().strip('|').split(' | ')]
        cid, dt, dc, cat = c[0], c[1], c[2], c[3]
        ruled = 'owner ruling' in cat
        cat = re.split(r'\s*[(;]', cat)[0].strip().strip('*').strip()
        assert cat in CATS, (cid, cat)
        out[cid] = (cat, words('re-run at 31,744 MiB (A17/A11): D-T ' + dt + ' · control ' + dc),
                    '%s:%d' % (os.path.relpath(A17_README, ROOT_DIR), n), '31,744 MiB')
    return out



def git_head():
    return subprocess.run(['git', '-C', ROOT_DIR, 'rev-parse', '--short', 'HEAD'],
                          capture_output=True, text=True).stdout.strip() or '?'


def split_clauses(text):
    """Split on ';' and '. ' at parenthesis depth 0; return (start, end) spans."""
    out, depth, start, i = [], 0, 0, 0
    while i < len(text):
        c = text[i]
        if c in '([':
            depth += 1
        elif c in ')]':
            depth = max(0, depth - 1)
        elif depth == 0 and (c == ';' or (c == '.' and i + 1 < len(text) and text[i + 1] == ' '
                                            and not re.search(r'(?:\d|\b[a-z]|e\.g|i\.e|vs)$', text[max(0, i - 4):i]))):
            out.append((start, i)); start = i + 1
        i += 1
    out.append((start, len(text)))
    return out


def words(s, n=25):
    w = s.split()
    return ' '.join(w[:n]) + (' …' if len(w) > n else '')


def evidence_around(text, a, b, n=25):
    """About n words around text[a:b]."""
    pre = text[:a].split()
    post = text[b:].split()
    k = min(len(pre), 9)
    mid = text[a:b].split()
    rest = max(0, n - k - len(mid))
    s = ' '.join(pre[len(pre) - k:] + mid + post[:rest])
    return ('… ' if k < len(pre) else '') + s + (' …' if rest < len(post) else '')


def classify_window(win):
    """Return (category, unambiguous?) for one clause window."""
    hits = {k: bool(rx.search(win)) for k, rx in
            (('not run', NOT_RUN), ('service', SERVICE), ('survive', SURVIVE))}
    hits['yes'] = bool(YES.search(NEGATED.sub(' ', win)))
    hits['survive'] = hits['survive'] or bool(re.search(r'did not fail|not fail', win, re.I))
    if hits['not run']:
        return 'not run at default', not (hits['yes'] and not hits['survive'])
    if hits['service']:
        # service loss words plus a counted OOM (e.g. "2/3 OOM ... 1/3 service loss") -> mixed
        if re.search(r'\b[1-9]\d*/\d+\b[^,;]{0,30}\bOOM|OOM[^,;]{0,15}\b[1-9]\d*/\d+\b', win):
            return 'mixed / conditional', False
        return 'no – service loss only', True
    if hits['survive'] and hits['yes']:
        # survive words win if they sit right after the mention ("15,872 MiB survives"), else ambiguous
        return None, False
    if hits['survive']:
        return 'no – survives', True
    if hits['yes']:
        return 'yes', True
    return None, False


def default_mentions(system, text):
    """Yield (clause_start, clause_end, match_start, match_end) for each default-heap mention in text."""
    spans = split_clauses(text)
    for m in DEF_RE[system].finditer(text):
        if system == 'cassandra':
            before = text[max(0, m.start() - 100):m.start()]
            if re.search(r'16,642,998,272\D{0,12}$', before):
                continue  # MaxDirectMemorySize in bytes
            d = max(before.lower().rfind('direct'), -1)
            if d >= 0 and 'heap' not in before[d:].lower():
                continue  # the direct-memory limit (MaxDirectMemorySize = 15,872 MiB auto), not a heap
            if re.match(r'15,?872M\b', m.group(0)):
                continue
        a, b = next((s, e) for s, e in spans if s <= m.start() < e + 1)
        yield a, b, m.start(), m.end()


SEP = re.compile(r',\s|;|:\s|→|\(|\)|\||·| — ')


def analyse(system, text):
    """Classify one source text. Returns a list of findings (empty when the default is not named)."""
    found = []
    for a, b, ms, me in default_mentions(system, text):
        lo, hi = max(a, ms - 160), min(b, me + 160)
        win = text[lo:hi]
        # narrow: the sub-clause between the nearest separators around the mention (thousands commas ignored),
        # widened to the next separator on the right when it holds no outcome word
        lefts = [m.end() for m in SEP.finditer(text, lo, ms)]
        near_lo = lefts[-1] if lefts else lo
        rights = [m.start() for m in SEP.finditer(text, me, hi) if not text[m.start()] == '(' or m.start() > me + 1]
        cat, clear, strong = None, False, False
        for k in range(min(3, len(rights)) + 1):
            near_hi = rights[k] if k < len(rights) else hi
            cat, clear = classify_window(text[near_lo:near_hi])
            if cat:
                strong = True
                break
        if cat is None and ms < 80:
            # the heap is named in the row's set-up preamble ("pc72, defaults, 15,872 MiB (...): ... → heap OOM 3/3"):
            # the main result is the result at that heap
            cat, clear = classify_window(text[:400])
            strong = cat is not None
        if cat is None:
            cat, clear = classify_window(win)
        # split outcomes over the runs at the default ("2/3 OOM ... 1/3 service loss") -> mixed
        clause = text[a:b]
        if cat == 'yes' and re.search(r'\b[1-9]\d*/\d+ (?:\w+ )?(?:service[- ]loss|surviv|no OOM|alive)', clause) \
                and re.search(r'\b[1-9]\d*/\d+ (?:\w+ )?OOM', clause):
            cat, clear = 'mixed / conditional', False
        found.append(dict(cat=cat, clear=clear, strong=strong, ev=evidence_around(text, ms, me), pos=ms,
                          tok=text[ms:me], win=win))
    return found


def line_of(path, needle):
    if not needle:
        return None
    for i, line in enumerate(open(path, encoding='utf-8'), 1):
        if needle in line:
            return i
    return None


def paragraphs(numbered):
    """Join wrapped lines into paragraphs: (first line number, text). A table row, heading or list item starts a new one."""
    out, cur, start = [], [], None
    for ln, line in numbered:
        st = line.strip()
        new = not st or st.startswith(('|', '#', '- ', '* ')) or re.match(r'\d+\. ', st)
        if new and cur:
            out.append((start, ' '.join(cur))); cur = []
        if not st:
            continue
        if st.startswith(('|', '#')):
            out.append((ln, st)); continue
        if not cur:
            start = ln
        cur.append(st)
    if cur:
        out.append((start, ' '.join(cur)))
    return out


def case_sections(path):
    """Summary section and stage-2 sections (## 3 onward) of a case file, as (line_no, paragraph) pairs."""
    out, keep = [], False
    for i, line in enumerate(open(path, encoding='utf-8'), 1):
        if line.startswith('## '):
            keep = bool(re.match(r'## (Summary|[3-9]\.|Verdict|Conclusion|Result)', line))
        if keep:
            out.append((i, line.rstrip('\n')))
    return paragraphs(out)


def analyse_lines(system, lines):
    res = []
    for ln, text in lines:
        for f in analyse(system, text) or []:
            f['line'] = ln
            res.append(f)
    return res


def decide(found):
    """Category for one source: strong (sub-clause) findings first; returns (cat, unambiguous?, set of cats)."""
    pool = [f for f in found if f['cat'] and f['strong']] or [f for f in found if f['cat']]
    cats = [f['cat'] for f in pool]
    allc = {f['cat'] for f in found if f['cat']}
    if not cats:
        return None, False, allc
    c = collections.Counter(cats)
    if len(c) == 1:
        return cats[0], all(f['clear'] and f['strong'] for f in pool), allc
    if set(c) == {'yes', 'no – service loss only'}:
        return 'yes', False, allc  # OOM at the default, with GC service loss before it
    return 'mixed / conditional', False, allc


def boundary_text(text):
    m = BOUNDARY.search(text)
    return m.group(0).strip() if m else ''


def collect():
    global A17
    A17 = a17_results()
    sysj = json.load(open(os.path.join(ROOT_DIR, 'experiments', 'measure-lib', 'systems.json')))
    rows_out = []
    for system in SYSTEMS:
        idx = os.path.join(OOM, system, 'cases', '_INDEX.md')
        idx_rel = os.path.relpath(idx, ROOT_DIR)
        dh = sysj[system]['default_heap']
        heap_cell = '31,744 MiB on the 125 GiB nodes (G1)' if system == 'cassandra' else re.sub(r'^JVM default: ', 'JVM default ', dh)
        heap_cell = re.sub(r'\s*\(HBASE_HEAPSIZE unset\)', '', heap_cell)
        heap_cell += ' (all daemons)' if system != 'cassandra' else ' †'
        for r in R.rows(idx):
            if '_bad' in r:
                continue
            try:
                if R.verdict(r) != 'true positive':
                    continue
            except Exception:
                continue
            m = re.search(r'\(([BCURS]\d+(?:-[A-Z]+)?)\b', r['Case'])
            cid = m.group(1) if m else R.case_id(r)
            reasons = []
            ran = ''
            idx_line = line_of(idx, '| ' + r['Case'] + ' |') or line_of(idx, r['Case'])
            res_text = r['Result (one line)'] + ' · ' + r['Status']
            lm = re.search(r'\]\(([^)]+\.md)', r['Link'])
            case_path = os.path.normpath(os.path.join(os.path.dirname(idx), lm.group(1))) if lm else None
            if case_path and not os.path.isfile(case_path):
                reasons.append('case file link not found'); case_path = None
            s3b = os.path.join(OOM, system, 'stage3b-client-trigger', cid + '.md')
            s3b = s3b if os.path.isfile(s3b) else None

            idx_found = analyse(system, res_text) or []
            case_found = analyse_lines(system, case_sections(case_path)) if case_path else []
            s3b_found = analyse_lines(system, case_sections_all(s3b)) if s3b else []

            cat_i, clear_i, set_i = decide(idx_found)
            cat_c, clear_c, set_c = decide(case_found)
            cat_s, clear_s, set_s = decide(s3b_found)
            disagree = ''
            used = []  # findings of the source the category came from
            if OWNER.get((system, cid)):
                cat, ev, src = OWNER[(system, cid)]
                clear = True
            elif system == 'cassandra' and cid in A17:
                cat, ev, src, ran = A17[cid]
                clear = True; reasons.append('shipped-heap re-run (A17/A11, frozen category): owner to confirm')
            elif (system, cid) in VM_LIMIT:
                cat, ev, src, ran = VM_LIMIT[(system, cid)]
                clear = False; reasons.append('VM-limit ruling 2026-12-10 (vm-limit-cases.md); keyword rules read "%s"'
                                              % (cat_i or cat_c or cat_s))
            elif (system, cid) in OVERRIDE:
                cat, ev, src = OVERRIDE[(system, cid)]
                clear = False; reasons.append('hand override')
            elif cat_i:
                cat, clear = cat_i, clear_i
                used = idx_found
                f = next(f for f in idx_found if f['cat'] == cat) if any(f['cat'] == cat for f in idx_found) else idx_found[0]
                ev, src = f['ev'], '%s:%s' % (idx_rel, idx_line)
                if not clear:
                    reasons.append('index clauses ambiguous or disagree (%s)' %
                                   ', '.join(sorted({str(x['cat']) for x in idx_found})))
                if set_c and cat not in set_c and not (cat == 'mixed / conditional' and len(set_c) > 1):
                    disagree = 'case file reads "%s"' % ', '.join(sorted(set_c))
                    reasons.append('index vs case file disagree')
            elif cat_c:
                cat, clear = cat_c, False
                used = case_found
                f = next(f for f in case_found if f['cat'] == cat) if any(f['cat'] == cat for f in case_found) else case_found[0]
                ev, src = f['ev'], '%s:%d' % (os.path.relpath(case_path, ROOT_DIR), f['line'])
                reasons.append('index row silent; from case file')
                if not clear_c:
                    reasons.append('case-file clauses ambiguous or disagree (%s)' %
                                   ', '.join(sorted({str(x['cat']) for x in case_found})))
            elif cat_s:
                cat, clear = cat_s, False
                used = s3b_found
                f = next(f for f in s3b_found if f['cat'] == cat) if any(f['cat'] == cat for f in s3b_found) else s3b_found[0]
                ev, src = f['ev'], '%s:%d' % (os.path.relpath(s3b, ROOT_DIR), f['line'])
                reasons.append('index and case file silent; from stage-3-b file')
            else:
                cat = 'not run at default'
                hb = re.search(r'largest (?:failing|tested)[^;,]{0,40}|fails? (?:3/3 )?up to [^;,]{0,20}|'
                               r'OOM up to [^;,]{0,20}|\b\d+ GiB (?:OOM|survives?)[^;,]{0,20}', res_text)
                ev = ('largest heap named: ' + hb.group(0).strip()) if hb else 'no default-heap run named in index, case file or stage-3-b file'
                ev = words(ev)
                src = '%s:%s' % (idx_rel, idx_line)
                clear = bool(case_path)  # absence checked in all three sources
                if (any(f['cat'] for f in case_found + s3b_found)):
                    clear = False
            # boundary refinement: no OOM at the default plus an explicit heap boundary in the row
            bt = boundary_text(r['Result (one line)'] + ' ' + r['Status'])
            if cat in ('no – survives',) and bt and not re.search(r'connections|Gets|tables|peers', bt):
                cat = 'boundary below default'
                ev = words(bt + ' · ' + ev)
            elif cat == 'no – service loss only' and bt and re.search(r'GiB|MiB', bt):
                reasons.append('also states a heap boundary (%s)' % bt)
            if system == 'cassandra' and (system, cid) not in VM_LIMIT and cid not in A17:
                toks = {f['tok'] for f in used if f['cat']}
                num = [t for t in toks if re.search(r'\d', t)]
                if num and all(re.match(r'15,?872', t) for t in num):
                    reasons.append('only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB)')
                    clear = False
                    if cat != 'not run at default':
                        ran = BELOW
                elif num and cat != 'not run at default':
                    ran = '31,744 MiB' if any(re.match(r'31', t) for t in num) else ''
            if DIRECT_ENDPOINT.search(r['Status'] + ' ' + r['Result (one line)'][:200]):
                reasons.append('direct-memory endpoint: the default direct limit (heap/2) matters too')
                clear = False
            if cat == 'boundary below default':
                clear = False if not bt else clear
            if disagree:
                clear = False
            if (system, cid) in OWNER:
                if OWNER[(system, cid)]:
                    cat = OWNER[(system, cid)][0]; ran = OWNER_RAN.get((system, cid), '')
                reasons, clear, disagree = [], True, ''
            src = src.replace('experiments/OOM-exp/', '…/')
            rows_out.append(dict(system=system, case=cid, path=os.path.relpath(case_path, ROOT_DIR) if case_path else '',
                                 heap=heap_cell, cat=cat, ran=ran, ev=ev.replace('|', '\\|'),
                                 src=src, check='✔' if clear and not reasons else 'check',
                                 reasons=reasons, disagree=disagree,
                                 others='; '.join('%s: %s' % (n, ', '.join(sorted(c))) for n, c in
                                                  (('case', set_c), ('3-b', set_s)) if c and c != {cat})))
    return rows_out


def case_sections_all(path):
    return paragraphs([(i, l.rstrip('\n')) for i, l in enumerate(open(path, encoding='utf-8'), 1)])


def main():
    rows = collect()
    by = collections.defaultdict(collections.Counter)
    chk = collections.Counter()
    for r in rows:
        by[r['system']][r['cat']] += 1
        if r['check'] != '✔':
            chk[r['system']] += 1
    L = []
    L.append('# A11 draft — OOM at the shipped default heap? (W1)\n')
    L.append('Generated %s by [`default-heap.py`](default-heap.py) from the `_INDEX.md` files at `%s`, the case files '
             'and `experiments/measure-lib/systems.json`. **First draft for the owner to check by hand; do not edit '
             'by hand — fix the source and rerun.** Categories are keyword-extracted from the clause that names the '
             'default heap; "check" marks every row where that extraction is not unambiguous (reasons in the last '
             'table).\n' % (datetime.date.today(), git_head()))
    L.append('VM-limit rows (owner ruling 2026-12-10: `OutOfMemoryError: Requested array size exceeds VM limit` is '
             'not counted as a heap OOM): Cassandra U18, B30 and Hadoop U3, U34 are classified from '
             '[`vm-limit-cases.md`](vm-limit-cases.md) (table `VM_LIMIT` in the script) as "%s" or "%s".\n'
             % (YES_MULTI, LOST_VM))
    L.append('† Cassandra: %s. The category reads a run at either value; the "Default run at" column marks a row '
             'whose only default run is 15,872 MiB as "%s" (TODO A17; re-runs at 31,744 MiB only for key cases). '
             'Such rows are also marked "check".\n' % (CASSANDRA_NOTE, BELOW))
    L.append('## Summary\n')
    L.append('| System | True positives | ' + ' | '.join(CATS) + ' | marked "check" | default run only at 15,872 MiB |')
    L.append('|---' * (len(CATS) + 4) + '|')
    tot = collections.Counter()
    for s in SYSTEMS:
        n = sum(by[s].values())
        nb = sum(1 for r in rows if r['system'] == s and r['ran'] == BELOW)
        L.append('| %s | %d | %s | %d | %d |' % (s, n, ' | '.join(str(by[s][c]) for c in CATS), chk[s], nb))
        tot.update(by[s]); tot['_n'] += n; tot['_below'] += nb
    L.append('| **all** | **%d** | %s | **%d** | **%d** |\n' % (tot['_n'], ' | '.join('**%d**' % tot[c] for c in CATS),
                                                       sum(chk.values()), tot['_below']))
    L.append('## Rows\n')
    L.append('| System | Case | Default heap | OOM at default heap? | Default run at | Evidence | Source | Check? |')
    L.append('|---|---|---|---|---|---|---|---|')
    for r in rows:
        L.append('| %s | %s | %s | %s | %s | %s | `%s` | %s |' % (r['system'], r['case'], r['heap'], r['cat'],
                                                                  r['ran'] or '–', r['ev'], r['src'], r['check']))
    L.append('\n## Why "check"\n')
    L.append('| System | Case | Reasons | Other sources read |')
    L.append('|---|---|---|---|')
    for r in rows:
        if r['check'] != '✔':
            L.append('| %s | %s | %s | %s |' % (r['system'], r['case'], '; '.join(r['reasons']) or
                                                 'keyword rule not unambiguous', r['others'] or '–'))
    L.append('\n`…/` = `experiments/OOM-exp/`.')
    open(OUT, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('\n'.join(L[:12]))
    print('wrote', os.path.relpath(OUT, ROOT_DIR))


if __name__ == '__main__':
    main()
