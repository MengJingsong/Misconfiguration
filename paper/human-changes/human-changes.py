#!/usr/bin/env python3
"""Human-intervention metric for the ATC '27 paper (owner decision 2026-12-10).

Usage: paper/human-changes/human-changes.py [--list]

Metric: the number of verdicts whose STRICT class (literal result of the frozen design / frozen analysis script)
differs from the LENIENT class (with the correction an owner call proposes, or the owner accepted), per phase and
system, plus the "design changed after readings" exceptions, listed apart.

Sources (all read from the repo; nothing is typed by hand except the PROSE table below):
  phase 1 filed classes   experiments/capacity-enforcement-exp/<sys>/stage3-ai-deep-read/[jingsong/]_INDEX.md §1
  HBase structured        "(lenient; strict: …[; design changed after readings])" index cells,
                          "## Strict / lenient" and "## Owner ruling" sections of the results files,
                          "true positive (attempt 2; attempt 1 …)" index cells (re-run after a human call)
  Hadoop / Cassandra      prose only: the PROSE table below, one entry per owner call, each with the file, line and a
                          snippet that this script checks is still on that line
  open retry rows         <sys>/stage4-runtime-verification/retry-list.md §1 (status "open")
  rule-wide changes       index cells "(… rule 2026-12-07; was …)" (rules applied to every case, not one call)
  phase 2                 experiments/OOM-exp/<sys>/cases/_INDEX.md (verdict column, as paper/results.py reads it)

Records that name an owner call but not both classes are printed as UNCLASSIFIED with file and line; the script
makes no reading of its own. --list also prints every entry behind each count.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CE = 'experiments/capacity-enforcement-exp'
SYSTEMS = ['cassandra', 'hadoop', 'hbase']
INDEX = {'cassandra': CE + '/cassandra/stage3-ai-deep-read/_INDEX.md',
         'hadoop': CE + '/hadoop/stage3-ai-deep-read/_INDEX.md',
         'hbase': CE + '/hbase/stage3-ai-deep-read/jingsong/_INDEX.md'}
RESULTS = {'cassandra': CE + '/cassandra/stage4-runtime-verification/results',
           'hadoop': CE + '/hadoop/stage4-runtime-verification/results',
           'hbase': CE + '/hbase/stage4-runtime-verification/jingsong/results'}
RETRY = {s: CE + '/%s/stage4-runtime-verification/retry-list.md' % s for s in SYSTEMS}
HB_PROGRESS = CE + '/hbase/stage4-runtime-verification/jingsong/progress-2026-12-08.md'
FL = 'experiments/FLOWCHART.md'
HR, HC = RETRY['hadoop'], CE + '/hadoop/stage4-runtime-verification/case-notes.md'
CR, CRS = RETRY['cassandra'], RESULTS['cassandra']
OOM = 'experiments/OOM-exp/%s/cases/_INDEX.md'

TP, WTP, TN, WTN, FN, WFN, FP, UND = ('true positive', 'weak true positive', 'true negative', 'weak true negative',
                                      'false negative', 'weak false negative', 'false positive', 'undetermined')

# ---------------------------------------------------------------------------------------------------------------
# PROSE table (Hadoop and Cassandra phase 1, plus phase-2 sub-results). One entry per owner call / ruling:
# (system, label, case stem, strict, lenient, ruling, source file, line, snippet that must be on that line, note)
# strict/lenient None = the record does not name both classes -> unclassified.  ruling: 'accepted' (owner ruled),
# 'frozen' (not ruled; phase 1 frozen), 'rerun' (call answered by a new attempt).  Class words are copied from the
# cited text; "TP"/"TN"/"FN" are the record's own abbreviations.
# ---------------------------------------------------------------------------------------------------------------
PROSE = [
 # Hadoop (H n = queue order)
 ('hadoop', 'H 5', 'MAX_KEY_SIZE-write-limit--autonomous', UND, TN, 'frozen', HC, 20,
  'A strict reading of amendment A6 would make', 'open call for Jingsong (batch 1); not on the FLOWCHART owner list'),
 ('hadoop', 'H 4', 'fs.s3a.prefetch.max.blocks.count-addToLinkedListAndEvictIfRequired-maxBlocksCount--autonomous', TP, TP,
  'frozen', HC, 26, 'no conclusions row uses it', 'call does not touch the class'),
 ('hadoop', 'H 3', 'fs.s3a.prefetch.block.count-acquireHelper-size--autonomous', None, None, 'frozen', HC, 24,
  'Undetermined unless overruled', 'no lenient class named; retry row 1 says no owner call is framed'),
 ('hadoop', 'H 10', 'dfs.data.transfer.max.packet.size-initWritePacketSize-PacketReceiver.MAX_PACKET_SIZE--autonomous',
  None, None, 'frozen', HR, 41, 'or relabel it as a bypass (false negative)', 'call offers two readings; neither is marked strict'),
 ('hadoop', 'H 14', 'DUMP_WRITE_WATER_MARK-waitForDump-DUMP_WRITE_WATER_MARK--autonomous', WTP, TP, 'frozen', HC, 32,
  'Read strictly (no allowance) the cluster tier is Not', 'filed class = lenient'),
 ('hadoop', 'H 37', 'dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous', WTP, TP, 'frozen', HR, 23,
  'Then the cluster tier is Confirmed and the class true positive', ''),
 ('hadoop', 'H 40', 'dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit--autonomous', TP, TP, 'frozen',
  RESULTS['hadoop'] + '/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit--autonomous.md', 167,
  'the primary verdict and the class do not change either way', ''),
 ('hadoop', 'H 43', 'mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2--autonomous', WTP, TP, 'frozen', HR, 24,
  'Then the cluster tier is B3g row 1 and the class true positive', ''),
 ('hadoop', 'H 45', 'mapreduce.task.index.cache.limit.bytes-spillSingleRecord-indexCacheMemoryLimit--autonomous', None, None,
  'frozen', HR, 43, "keep A4's wording (true negative) or relabel it as a bypass (false negative)",
  'call offers two readings; neither is marked strict'),
 ('hadoop', 'H 47', 'mapreduce.job.local-fs.single-disk-limit.bytes-run-fsLimit--autonomous', None, None, 'frozen', HR, 15,
  'the result reads weak TP (cluster disagrees), or false positive if C4 alone decides', 'two possible lenient classes'),
 ('hadoop', 'H 48', 'mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes--autonomous', UND, TP,
  'frozen', FL, 391, 'read strictly attempt 1 fits no row → undetermined; filed true positive', 'filed class = lenient'),
 ('hadoop', 'H 50', 'mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous', WTN, TN, 'frozen', HR, 25,
  'Then the cluster tier is K5 and the class true negative', ''),
 ('hadoop', 'H 51', 'mapreduce.job.counters.groups.max-checkGroups-groupsMax--autonomous', UND, TP, 'frozen', HR, 26,
  'Then UV2 + K3 and true positive', ''),
 ('hadoop', 'H 52', 'mapreduce.aggregate.max.num.unique.values-addNextValue-maxNumItems--autonomous', UND, TP, 'frozen', HR, 27,
  'accept the inferred OOM. Then true positive', ''),
 ('hadoop', 'H 53', 'mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize--autonomous', WTP, TP, 'frozen', HR, 28,
  'Then K5 and true positive. If the literal K2 stands, the class is weak TP', ''),
 ('hadoop', 'H 54', 'mapreduce.reduce.shuffle.merge.percent-closeInMemoryFile-mergeThreshold--autonomous', WFN, FN, 'frozen', HR, 29,
  'the cluster tier is K2 and agrees with the unit tier → false negative', 'ruling (1) only; ruling (2) is the rule-wide undetermined-estimate rule'),
 ('hadoop', 'H 57', 'mapreduce.task.userlog.limit.kb-append-maxEvents--autonomous', None, None, 'frozen', FL, 391,
  'H 57: accept A6, made after attempt-2 readings',
  'strict class not named; A6 was made after readings, so it may be a "design changed after readings" case (not flagged in the records)'),
 ('hadoop', 'H 58', 'yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous', WTP, TP, 'frozen', FL, 391,
  'H 58: cluster heap-ratio band missed by a fourth copy → strictly weak TP', 'filed class = lenient'),
 ('hadoop', 'H 59', 'yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize--autonomous', UND, TP, 'frozen', HR, 30,
  'Then U5 and true positive', ''),
 ('hadoop', 'H 60', 'yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount--autonomous', UND, TP,
  'frozen', HR, 31, 'Then U4 and true positive', ''),
 ('hadoop', 'H 62', 'yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous', WTP, TP,
  'frozen', HR, 32, 'Then K4 and true positive', ''),
 ('hadoop', 'H 65', 'yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit--autonomous', WTP, TP,
  'frozen', HR, 33, 'Then C5 (bypass) and true positive', ''),
 # Cassandra (C n = order in writeup-set-ext.csv; retry-list §2/§3 rows and the 2026-12-03 rulings)
 ('cassandra', 'OTCP_LARGE_MESSAGE_THRESHOLD', 'OTCP_LARGE_MESSAGE_THRESHOLD-doRun-maxSendBytes--autonomous', UND, TN, 'frozen', CR, 47,
  'accept the unit band miss as frame-granularity noise → TN', ''),
 ('cassandra', 'max-region-size', 'max-region-size-region-allocate-capacity--autonomous', WTN, TN, 'frozen', CR, 48,
  'accept the charged-gauge reading → TN', ''),
 ('cassandra', 'group-per-partition-limit', 'group-per-partition-limit-isdoneforpartition-groupinCurrentPartition--autonomous',
  WTN, TN, 'frozen', CR, 49, '→ cluster Conf → TN', ''),
 ('cassandra', 'block_size · add', 'block_size-add-blockindex--autonomous', WTN, TN, 'frozen', CR, 50,
  'Effect `does not cap` → TN', ''),
 ('cassandra', 'block_size · writeposting', 'block_size-writeposting-blocksize--autonomous', WTN, TN, 'frozen', CR, 51,
  'accept the per-block-overhead excess → TN', ''),
 ('cassandra', 'table_name_length', 'table_name_length-validatetablename-name_length--autonomous', WTN, FN, 'frozen', CR, 52,
  'the cluster tier (real node) decides → FN', ''),
 ('cassandra', 'file_cache_size · allocateMoreChunks', 'file_cache_size-allocateMoreChunks-memoryUsageThreshold--autonomous',
  UND, TP, 'frozen', CR, 53, 'the unit Effect `caps` settles it → TP', ''),
 ('cassandra', 'index_summary_capacity', 'index_summary_capacity-applySimpleConfig-indexSummaryCapacityInMiB--autonomous',
  UND, TP, 'frozen', CR, 54, 'counts as `caps` → TP', ''),
 ('cassandra', 'commitlog_max_compression_buffers_in_pool · usedbuffers',
  'commitlog_max_compression_buffers_in_pool-simplecachedbufferpool-usedbuffers--autonomous', UND, TP, 'frozen', CR, 55,
  '→ TP. **Redesign if not:** B1/B3f count one compression buffer', ''),
 ('cassandra', 'C 57', 'max_log_size-DeletingArchiver-maxLogSize--autonomous', WTP, TP, 'frozen', CR, 56,
  'over-enforcement is still `caps` → cluster supports caps → TP', ''),
 ('cassandra', 'max_log_size · onreleased', 'max_log_size-onreleased-bytesinstorefiles--autonomous', None, None, 'frozen', CR, 57,
  '| As #36 |', 'the ruling cell only says "As #36"; no class named'),
 ('cassandra', 'C 115', 'default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous', WTP, TP, 'frozen', CR, 58,
  'treat as a fixed writer overhead → cluster Conf → TP', ''),
 ('cassandra', 'C 116', 'maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes--autonomous', UND, TP, 'frozen', CR, 59,
  '(2) also accept the cluster encoding excess → TP', 'lenient with both proposed corrections; with correction (1) alone: weak TP'),
 ('cassandra', 'C 133', 'native-write-buffer-water-mark-initializechannel-pendingoutboundbytes--autonomous', UND, TN, 'frozen', CR, 60,
  'accept the control misses as control-calibration error → TN', ''),
 ('cassandra', 'C 172', 'max_array_size-saturatedarraysizecast-size--autonomous', WTP, TP, 'frozen', CR, 61,
  '(else weak TP)', 'filed class = lenient'),
 ('cassandra', 'largestRatio', 'largestRatio-flushLargestMemtable-largestRatio--autonomous', WFN, TN, 'frozen', CR, 69,
  '→ tiers agree → TN', ''),
 ('cassandra', 'C 70', 'native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous', None, None, 'frozen', CR, 70,
  'keep FN (README rule, precedent `max-compaction-threshold`) or read the effect as `does not cap` → TN',
  'call offers two readings; neither is marked strict'),
 ('cassandra', 'C 145', 'newSize-copy-size--autonomous', TN, TN, 'frozen', CR, 71,
  'count `not-a-case` files in the TN tally or report them apart', 'tally question; class not in question'),
 ('cassandra', 'C 158', 'data_disk_usage_percentage_fail_threshold-compare-value--autonomous', None, None, 'frozen', CR, 72,
  'else unit NC → weak TP-like doubt', 'strict class not named'),
 ('cassandra', 'C 169', 'MAX_ARRAY_SIZE-append-scratch_buffer_capacity--autonomous', None, None, 'frozen', CR, 73,
  'accept a pre-reading, source-derived amendment', 'strict class not named'),
 ('cassandra', 'C 173', 'MAX_ARRAY_SIZE-checkedArraySizeCast-size--autonomous', None, None, 'frozen', CR, 74,
  "whether the TP is credited to this case's target line", 'credit question; other class not named'),
 ('cassandra', 'C 208', 'partition_size_fail_threshold-guardPartitionThreshold-size--autonomous', None, None, 'frozen', CR, 75,
  'count `partition_tombstones` (weak TN) in the per-constraint tally or not', 'tally question; class effect not named'),
 ('cassandra', 'C 202', 'cdc_total_space-visitFile-size--autonomous', None, None, 'frozen', FL, 391,
  'an override to Confirmed keeps the class TP',
  'FLOWCHART text predates the tier rule of 2026-12-07 (class now weak TP); retry row 25 open'),
 ('cassandra', 'C 219', 'vector_dimensions-VectorType-dimensions--autonomous', TN, FN, 'accepted',
  CRS + '/vector_dimensions-VectorType-dimensions--autonomous.md', 7, 'As filed 2026-12-02: true negative.',
  'owner ruling 2026-12-03; per-tier verdicts unchanged'),
 ('cassandra', 'C 212', 'trickle_fsync_interval-doFlush-bytesSinceTrickleFsync--autonomous', TN, FN, 'accepted',
  CRS + '/trickle_fsync_interval-doFlush-bytesSinceTrickleFsync--autonomous.md', 9, 'As filed 2026-12-02: true negative',
  'owner ruling 2026-12-03; per-tier verdicts unchanged'),
 ('cassandra', 'C 239', 'scaling_parameters-getBuckets-maxOverlap-2--autonomous', None, None, 'accepted',
  CRS + '/scaling_parameters-getBuckets-maxOverlap-2--autonomous.md', 9, 'As filed 2026-12-02: true negative',
  'ruling changed the per-tier verdict (TN as filed -> weak TN); records do not say which is the literal frozen result'),
 ('cassandra', 'C 207', 'sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value--autonomous',
  None, None, 'accepted', CRS + '/sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value--autonomous.md',
  9, 'one outcome per case', 'ruling merged per-place outcomes (P1 TP, P2 TN, P3 TP) into one TP; no single strict class'),
 ('cassandra', 'C 237', 'scaling_parameters-Level-threshold--autonomous', None, None, 'accepted',
  CRS + '/scaling_parameters-Level-threshold--autonomous.md', 9, 'accepted — the cluster control counted as moved',
  'accepted reading; class without it not named'),
 ('cassandra', 'C 238', 'scaling_parameters-Level-maxSize--autonomous', TN, TN, 'accepted',
  CRS + '/scaling_parameters-Level-maxSize--autonomous.md', 9, 'is recorded as a general UCS lesson', 'lesson only'),
 ('cassandra', 'C 235', 'NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter--autonomous', None, None, 'rerun',
  CRS + '/NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter--autonomous.md', 58,
  'amend the drain design and re-run the cluster tier from the start', 'cluster tier re-run as attempt 2 (owner ruling 2026-12-03)'),
]

# Phase-2 sub-results with a recorded strict and lenient count (the verdict itself is not changed).
PROSE_P2_SUB = [
 ('hadoop', 'B32', 'Kerberos arm K-SASL1 (stage 3-b)', 'not confirmed (MIXED 5/6)', 'confirmed (PASS 5/5 counted)', 'accepted',
  'experiments/OOM-exp/hadoop/kerberos/B32/RESULTS.md', 101, 'Owner ruling (2026-12-09): accepted.',
  'verdict true positive and 3-b level unchanged in both counts'),
]

# Owner decisions on "design changed after readings" exceptions: stem -> (file, line, snippet)
EXC_RULINGS = {
 'hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous':
  ('paper/TODO-ATC27-log.md', 31, 'owner 同意例外 58 的处理'),
}


def path(p):
    return os.path.join(ROOT, p)


def lines(p):
    return open(path(p), encoding='utf-8').read().split('\n')


PROBLEMS = []


def check_snippet(p, n, snip):
    L = lines(p)
    if n <= len(L) and snip in L[n - 1]:
        return n
    hits = [i + 1 for i, l in enumerate(L) if snip in l]
    PROBLEMS.append('snippet moved or missing: %s:%d %r -> now at %s' % (p, n, snip[:60], hits or 'nowhere'))
    return hits[0] if hits else n


def base_class(s):
    """Leading outcome class of a cell ('weak true positive (cluster disagrees) …' -> 'weak true positive')."""
    s = s.replace('*', '').strip()
    s = re.sub(r'^weak TP\b', WTP, s); s = re.sub(r'^weak TN\b', WTN, s); s = re.sub(r'^weak FN\b', WFN, s)
    m = re.match(r'(weak )?(true|false) (positive|negative)|undetermined', s)
    return m.group(0) if m else None


def index_rows(sysname):
    """Phase-1 index §1 rows: (line, stem, order or None, outcome cell)."""
    p = INDEX[sysname]; out = []; hdr = None
    for i, l in enumerate(lines(p), 1):
        if l.startswith('## ') and hdr:
            break
        if l.startswith('| Constraint'):
            hdr = [c.strip() for c in l.strip().strip('|').split(' | ')]; continue
        if hdr and l.startswith('| ['):
            cells = [c.strip() for c in l.strip()[1:-1].split(' | ')]
            m = re.search(r'\]\(cases/(.+?)\.md\)', l)
            d = dict(zip(hdr, cells))
            out.append((i, m.group(1) if m else None, d.get('Queue order'), d.get('Outcome class', '').strip()))
    return out


def phase1():
    R = {}
    for s in SYSTEMS:
        rows = index_rows(s)
        filed = {stem: (ln, order, cell) for ln, stem, order, cell in rows if cell and cell not in ('—', '-')}
        R[s] = dict(filed=filed, changed=[], same=[], exceptions=[], reruns=[], uncl=[], rulewide=[], openretry=[])
        for stem, (ln, order, cell) in filed.items():
            m = re.search(r'\((?:[^()]*;\s*)?was ([^)]*)\)', cell)
            if 'rule 2026-12-07' in cell and m:
                R[s]['rulewide'].append((stem, order, m.group(1).strip(), base_class(cell), INDEX[s], ln))
    # --- HBase structured records ---
    H = R['hbase']; filed = H['filed']; seen = set()
    for stem, (ln, order, cell) in filed.items():
        m = re.search(r'\(lenient; strict: ([^;)]+)(; design changed after readings)?\)', cell)
        if m:
            rec = dict(sys='hbase', label='HB %s' % order, stem=stem, strict=m.group(1).strip(), lenient=base_class(cell),
                       ruling='frozen', src=INDEX['hbase'], line=ln, note='index cell')
            (H['exceptions'] if m.group(2) else H['changed']).append(rec); seen.add(stem)
        m = re.search(r'\(attempt 2; attempt 1 ([^)]+)\)', cell)
        if m:
            H['reruns'].append(dict(sys='hbase', label='HB %s' % order, stem=stem, strict=m.group(1).strip(),
                                    lenient=base_class(cell), ruling='rerun', src=INDEX['hbase'], line=ln,
                                    note='class from attempt-2 readings (owner ruling 2026-12-08: correction not taken as deciding evidence)'))
            seen.add(stem)
    rdir = RESULTS['hbase']
    for fn in sorted(os.listdir(path(rdir))):
        if not fn.endswith('.md') or '--attempt-' in fn:
            continue
        stem = fn[:-3]; p = rdir + '/' + fn; L = lines(p); text = '\n'.join(L)
        order = filed.get(stem, (0, '?', ''))[1]
        # "## Strict / lenient" section (strict-lenient.py)
        for i, l in enumerate(L):
            if l.startswith('## Strict / lenient'):
                sec = '\n'.join(L[i:i + 8])
                st = re.search(r'\*\*Strict\*\*[^:]*:\s*(.+)', sec).group(1)
                le = re.search(r'\*\*Lenient\*\*[^:]*:\s*(.+)', sec).group(1)
                exc = re.search(r'\*\*Design changed after readings:\*\*\s*yes', sec) is not None
                rec = dict(sys='hbase', label='HB %s' % order, stem=stem, strict=base_class(st), lenient=base_class(le),
                           ruling='frozen', src=p, line=i + 1, note='Strict / lenient section')
                if stem in seen:   # cross-check against the index cell
                    prev = [r for r in H['changed'] + H['exceptions'] if r['stem'] == stem]
                    if not prev or prev[0]['strict'] != rec['strict'] or (prev[0] in H['exceptions']) != exc:
                        PROBLEMS.append('index cell and Strict / lenient section disagree: %s' % stem)
                else:
                    (H['exceptions'] if exc else H['changed'] if rec['strict'] != rec['lenient'] else H['same']).append(rec)
                    if rec['strict'] != rec['lenient'] and not exc:
                        PROBLEMS.append('Strict / lenient section differs but index cell has no (lenient; strict) note: %s' % stem)
                seen.add(stem)
            if l.startswith('## Owner ruling'):
                sec = ' '.join(L[i + 1:i + 6])
                le = re.search(r'[Cc]lass (?:stays )?((?:weak )?(?:true|false) (?:positive|negative)|undetermined)', sec)
                sm = re.search(r'Strict reading[^:]*:\s*(.*?)(?:Rule for the paper|$)', sec)
                st = None
                if sm:
                    if sm.group(1).strip().startswith('unchanged'):
                        st = le.group(1) if le else None
                    else:
                        cl = re.findall(r'(?:weak )?(?:true|false) (?:positive|negative)|undetermined', sm.group(1))
                        st = cl[-1] if cl else None
                rec = dict(sys='hbase', label='HB %s' % order, stem=stem, strict=st, lenient=le.group(1) if le else None,
                           ruling='accepted', src=p, line=i + 1, note=l.strip('# '))
                if st is None or rec['lenient'] is None:
                    H['uncl'].append(rec)
                else:
                    (H['changed'] if st != rec['lenient'] else H['same']).append(rec)
                seen.add(stem)
        if stem in seen:
            continue
        if re.search(r'strict = lenient|Strict / lenient class:\*\* (\S+ \S+) / \1|Strict class = lenient class', text):
            n = next(i for i, l in enumerate(L, 1) if re.search(r'strict = lenient|Strict / lenient class|Strict class = lenient', l))
            H['same'].append(dict(sys='hbase', label='HB %s' % order, stem=stem, strict=base_class(filed.get(stem, (0, 0, ''))[2]),
                                  lenient=base_class(filed.get(stem, (0, 0, ''))[2]), ruling='frozen', src=p, line=n,
                                  note='results file states strict = lenient'))
            seen.add(stem); continue
        # owner-call marker with no strict/lenient record -> unclassified
        for i, l in enumerate(L, 1):
            if re.match(r'\*\*(Stage-4 )?[Oo]wner calls?\b', l) and not re.search(r'\*\*\s*(none|None)', l):
                H['uncl'].append(dict(sys='hbase', label='HB %s' % order, stem=stem, strict=None, lenient=None,
                                      ruling='not ruled', src=p, line=i,
                                      note='owner call in results file; no strict/lenient record (filed: %s)'
                                           % base_class(filed.get(stem, (0, 0, ''))[2])))
                seen.add(stem); break
    # progress-table rows that name an owner call for a case not covered above
    for i, l in enumerate(lines(HB_PROGRESS), 1):
        m = re.match(r'\| (\d+) \| `([^`]+)`', l)
        if m and 'owner call' in l and '(attempt 2)' not in l:
            stem = m.group(2) if m.group(2).endswith('--autonomous') else m.group(2) + '--autonomous'
            if stem not in seen:
                H['uncl'].append(dict(sys='hbase', label='HB %s' % m.group(1), stem=stem, strict=None, lenient=None,
                                      ruling='not ruled', src=HB_PROGRESS, line=i,
                                      note='progress table names an owner call; no strict/lenient record (filed: %s)'
                                           % base_class(filed.get(stem, (0, 0, ''))[2])))
                seen.add(stem)
    # --- Hadoop / Cassandra prose table ---
    for (s, label, stem, st, le, ruling, src, n, snip, note) in PROSE:
        n = check_snippet(src, n, snip)
        f = R[s]['filed'].get(stem)
        if not f:
            PROBLEMS.append('%s %s: stem not filed in the index: %s' % (s, label, stem)); continue
        fc = base_class(f[2])
        rec = dict(sys=s, label=label, stem=stem, strict=st, lenient=le, ruling=ruling, src=src, line=n,
                   note=(note + '; ' if note else '') + 'filed: %s' % fc)
        if ruling == 'rerun':
            rec['lenient'] = fc; R[s]['reruns'].append(rec); continue
        if st is None or le is None:
            R[s]['uncl'].append(rec); continue
        if fc not in (st, le):
            PROBLEMS.append('%s %s: filed class %r is neither strict nor lenient' % (s, label, fc))
        (R[s]['changed'] if st != le else R[s]['same']).append(rec)
    # --- open retry rows (frozen; no lenient class) ---
    for s in SYSTEMS:
        sec = 0
        for i, l in enumerate(lines(RETRY[s]), 1):
            if l.startswith('## '):
                sec += 1
            m = re.match(r'\| \d+ \| \[`([^`]+)`\]', l)
            if sec == 1 and m and l.rstrip().endswith('| open |'):
                stem = m.group(1) + '--autonomous'
                R[s]['openretry'].append((stem, base_class(R[s]['filed'].get(stem, (0, 0, ''))[2]), RETRY[s], i))
    return R


def oom_rows(s):
    p = OOM % s; hdr = None; out = []
    for i, l in enumerate(lines(p), 1):
        if l.startswith('| Case'):
            hdr = [c.strip() for c in l.strip().strip('|').split('|')]
        elif hdr and l.startswith('|') and not l.startswith('|---'):
            cells = [c.strip() for c in l.strip()[1:-1].split('|')]
            if len(cells) == len(hdr):
                out.append((i, dict(zip(hdr, cells))))
        elif hdr and not l.startswith('|'):
            hdr = None
    return p, out


def case_id(case):
    def strip(s):
        prev = None
        while prev != s:
            prev, s = s, re.sub(r'\([^()]*\)', '', s)
        return s
    m = re.search(r'\(([A-Z]{1,2}\d+(?:-[A-Z]+)?)\b', case) or re.search(r'\b([BCURST]\d+(?:-[A-Z]+)?)\b', strip(case))
    return m.group(1) if m else '?'


def phase2():
    R = {}
    for s in SYSTEMS:
        p, rows = oom_rows(s)
        d = dict(filed=[], changed=[], uncl=[], sub=[], status=[])
        for i, r in rows:
            v = r['Verdict'].replace('*', '').strip()
            if re.match(r'(true|false) positive \(as ', v):
                continue                                            # history row of another case (as results.py)
            k = 'retry' if v.startswith('A retry') else next((x for x in (TP, FP, 'retry') if v.startswith(x)), None)
            if not k:
                continue
            cid = case_id(r['Case']); d['filed'].append((cid, k))
            if re.search(r'lenient', v + r['Status'], re.I):
                PROBLEMS.append('phase-2 strict/lenient wording in a verdict/status cell not handled: %s:%d' % (p, i))
            if 'owner' in v.lower():
                d['uncl'].append(dict(sys=s, label=cid, verdict=k, src=p, line=i,
                                      note='verdict cell cites an owner decision: ' + v[len(k):].strip(' ()')))
            if re.search(r'owner (ruling|to )', r['Status']):
                d['status'].append(dict(sys=s, label=cid, src=p, line=i,
                                        note=re.sub(r'\s+', ' ', r['Status'])[:160]))
        R[s] = d
    for (s, label, what, st, le, ruling, src, n, snip, note) in PROSE_P2_SUB:
        n = check_snippet(src, n, snip)
        R[s]['sub'].append(dict(sys=s, label=label, what=what, strict=st, lenient=le, src=src, line=n, note=note))
    # stage 3-a / 3-b owner rulings (labels and levels; informational)
    rul = []
    for s in SYSTEMS:
        for sub in ('stage3-jira-check', 'stage3b-client-trigger'):
            dp = 'experiments/OOM-exp/%s/%s' % (s, sub)
            if not os.path.isdir(path(dp)):
                continue
            for fn in sorted(os.listdir(path(dp))):
                if fn.endswith('.md'):
                    for i, l in enumerate(lines(dp + '/' + fn), 1):
                        if re.match(r'(> |\*\*)Owner ruling \(?20\d\d-\d\d-\d\d', l):
                            rul.append((s, sub, fn[:-3], dp + '/' + fn, i, l.strip('>* ')[:140]))
    return R, rul


def fmt(r):
    return '%-6s %-40s strict %-20s lenient %-20s %s  [%s:%d]%s' % (
        r['sys'][:6], r['label'][:40], r['strict'] or '—', r['lenient'] or '—', r.get('ruling', ''), r['src'], r['line'],
        ('  — ' + r['note']) if r.get('note') else '')


def main():
    full = '--list' in sys.argv
    P1 = phase1(); P2, rul = phase2()
    print('# Human changes to verdicts (strict ≠ lenient), computed %s\n' % 'from the repo')
    print('## Phase 1 — capacity-enforcement-exp stage 4\n')
    print('| System | Filed classes | strict ≠ lenient | of which owner-accepted | design changed after readings | re-run after a human call | strict = lenient (call recorded) | unclassified | open retry rows (no lenient class) | rule-wide reclassifications |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    tot = dict(f=0, c=0, e=0, r=0, u=0)
    for s in SYSTEMS:
        d = P1[s]; acc = sum(1 for r in d['changed'] if r['ruling'] == 'accepted')
        print('| %s | %d | %d | %d | %d | %d | %d | %d | %d | %d |' % (s, len(d['filed']), len(d['changed']), acc,
              len(d['exceptions']), len(d['reruns']), len(d['same']), len(d['uncl']), len(d['openretry']), len(d['rulewide'])))
        tot['f'] += len(d['filed']); tot['c'] += len(d['changed']); tot['e'] += len(d['exceptions'])
        tot['r'] += len(d['reruns']); tot['u'] += len(d['uncl'])
    print('\nTransitions (strict → lenient):')
    for s in SYSTEMS:
        tr = {}
        for r in P1[s]['changed']:
            tr[(r['strict'], r['lenient'])] = tr.get((r['strict'], r['lenient']), []) + [r['label']]
        for (a, b), ls in sorted(tr.items()):
            print('- %s: %s → %s: %d (%s)' % (s, a, b, len(ls), ', '.join(sorted(ls, key=lambda x: (len(x), x)))))
    print('\n## Phase 2 — OOM-exp\n')
    print('| System | Filed verdicts | strict ≠ lenient (verdict) | sub-results strict ≠ lenient (verdict unchanged) | unclassified (verdict cites an owner decision) |')
    print('|---|---|---|---|---|')
    t2 = dict(f=0, c=0, u=0)
    for s in SYSTEMS:
        d = P2[s]
        print('| %s | %d | %d | %d | %d |' % (s, len(d['filed']), len(d['changed']), len(d['sub']), len(d['uncl'])))
        t2['f'] += len(d['filed']); t2['c'] += len(d['changed']); t2['u'] += len(d['uncl'])
    print('\n## Headline\n')
    c1 = tot['c'] + tot['e']
    print('- Phase 1: %d / %d filed verdicts changed by a human decision (strict ≠ lenient: %d, plus %d "design changed after readings" exception(s)); '
          '%d re-run after a human call; %d unclassified.' % (c1, tot['f'], tot['c'], tot['e'], tot['r'], tot['u']))
    for s in SYSTEMS:
        d = P1[s]
        print('  - %s: %d / %d' % (s, len(d['changed']) + len(d['exceptions']), len(d['filed'])))
    print('- Phase 2: %d / %d filed verdicts changed (strict ≠ lenient recorded); %d unclassified.' % (t2['c'], t2['f'], t2['u']))
    print('- Overall: %d / %d (phase 1 + phase 2); unclassified %d.' % (c1 + t2['c'], tot['f'] + t2['f'], tot['u'] + t2['u']))
    print('\n## "Design changed after readings" exceptions (listed apart)\n')
    for s in SYSTEMS:
        for r in P1[s]['exceptions']:
            print('- ' + fmt(r))
            if r['stem'] in EXC_RULINGS:
                f, n, snip = EXC_RULINGS[r['stem']]
                print('  owner decision on this exception: [%s:%d]' % (f, check_snippet(f, n, snip)))
            else:
                print('  owner decision on this exception: none recorded')
    print('\n## Re-runs after a human call (class from new readings)\n')
    for s in SYSTEMS:
        for r in P1[s]['reruns']:
            print('- %s %s: attempt 1 %s → re-run class %s  [%s:%d] — %s' % (s, r['label'], r['strict'] or '(see record)',
                  r['lenient'], r['src'], r['line'], r['note']))
    print('\n## Unclassified (record names an owner call/decision but not both classes)\n')
    for s in SYSTEMS:
        for r in P1[s]['uncl']:
            print('- phase 1 ' + fmt(r))
    for s in SYSTEMS:
        for r in P2[s]['uncl']:
            print('- phase 2 %-9s %-6s verdict %-14s [%s:%d] — %s' % (s, r['label'], r['verdict'], r['src'], r['line'], r['note']))
    print('\n## Phase-2 sub-results with strict ≠ lenient (verdict unchanged)\n')
    for s in SYSTEMS:
        for r in P2[s]['sub']:
            print('- %s %s, %s: strict %s, lenient %s [%s:%d] — %s' % (s, r['label'], r['what'], r['strict'], r['lenient'],
                  r['src'], r['line'], r['note']))
    if full:
        print('\n## Detail\n')
        for s in SYSTEMS:
            print('### %s phase 1: strict ≠ lenient' % s)
            for r in P1[s]['changed']:
                print('- ' + fmt(r))
            print('### %s phase 1: call recorded, strict = lenient' % s)
            for r in P1[s]['same']:
                print('- ' + fmt(r))
            print('### %s phase 1: open retry rows (filed class is the strict one; no lenient class recorded)' % s)
            for stem, fc, p, n in P1[s]['openretry']:
                print('- %s (%s) [%s:%d]' % (stem, fc, p, n))
            print('### %s phase 1: rule-wide reclassifications (rules of 2026-12-07, not per-case calls; not counted)' % s)
            for stem, order, was, now, p, n in P1[s]['rulewide']:
                print('- %s: %s → %s [%s:%d]' % (stem, was, now, p, n))
        print('### phase 2: owner rulings in Status cells (deployment/diagnostic status; not verdicts)')
        for s in SYSTEMS:
            for r in P2[s]['status']:
                print('- %s %s [%s:%d] — %s' % (s, r['label'], r['src'], r['line'], r['note']))
        print('### phase 2: owner rulings on stage 3-a labels / 3-b levels (not verdicts; informational)')
        for s, sub, cid, p, n, t in rul:
            print('- %s %s %s [%s:%d] — %s' % (s, sub, cid, p, n, t))
    if PROBLEMS:
        print('\n## Problems (records changed since the PROSE table was written; fix the table)\n')
        for x in PROBLEMS:
            print('- ' + x)
        sys.exit(1)


if __name__ == '__main__':
    main()
