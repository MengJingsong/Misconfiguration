#!/usr/bin/env python3
"""Hand-checked pipeline match per reference item -> raw/pipeline-match.csv, and the recall table.

Stage columns (strict reading; lenient adds coverage through another case on the same constraint):
  s1   a stage-1 unit sits at the check (Narrowed/Enforcement row at the line, or a helper/verdict unit
       whose comparison is the line)                                  [raw/pipeline-match-auto.csv]
  s2   best band of those units; "reached" = band A-C (band D is the cut-off: not read so far)
  s3   the unit was read and the check is the target of a case file (strict), or the check is traced
       in a case file on the same constraint / was skipped as covered by one (lenient)
  s4   that case has a stage-4 outcome
  s5   stage 5 raised >= 1 OOM candidate (OC) from that case
  p2   phase 2: an OC from that case became a true positive (direct), or was closed as covered by a
       true positive (chain); citations of the line in a TP case file are listed separately
Run from the repo root.
"""
import csv, os
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
# ref: (s1, band, s3_strict_case, s3_lenient_case, s3_unit_status, s4_outcome, s5_ocs, p2_direct, p2_chain, p2_cited, miss_stage, miss_reason)
H = {
'R01': ('yes','B','largestRatio-flushLargestMemtable-largestRatio--autonomous','','case','weak false negative','OC-156, OC-167','','C6 (OC-156/167 closed as covered)','','',''),
'R02': ('no','','','DataDirectory_getAvailableSpace-getWriteDirectory-availableSpace--guided (the comparison, Directories.java:453-466)','none','(lenient) true positive','(lenient) none','','','','1','out of scope: only the call is in scope; the comparison is in Directories.java, which has its own stage-1 unit and case'),
'R03': ('no','','','','none','','','','','','1','query design: counted for-loops dropped (CapacityEnforcementCore.qll:134, 2026-11-11); only the presize new MemtableShard[splits] (:100) is a capacity-set unit, band D'),
'R04': ('no','','','','none','','','','','','1','query design: counted for-loops dropped (CapacityEnforcementCore.qll:134); nearby units :228 (capacity-set) and :230 (ternary) are band D'),
'R05': ('no','','','','none','','','','','','1','query design: counted for-loops dropped (CapacityEnforcementCore.qll:134); only the presize new MemtableShard[splits] (:136) is a capacity-set unit, band D'),
'R06': ('no','','','trie_2gb_hard_limit-allocateblock-leadbit--autonomous (traces TrieMemtable.java:200-205)','none','(lenient) true positive','(lenient) OC-382, OC-383, OC-384','','','','1','query gap: catch of a capacity exception covers a fixed list of JDK types (CapacityEnforcementCore.qll:276-288); InMemoryTrie.SpaceExhaustedException is not on it'),
'R07': ('yes','C','','partition-key-max-size-descend-data-length--autonomous (traces TrieMemtable.java:483 as its constraint (b))','queued-not-read','(lenient) true negative','(lenient) OC-47, OC-244, OC-250','','','','3','never read: extension band C, queue order 397 (stage 3 has read orders 1-239)'),
'R08': ('yes','B','excess_waste_bytes-updatewastedallocationtracker-wastedbytes-2--autonomous','','case','true negative','OC-46, OC-323','','R21 (OC-46/323 closed as covered)','','',''),
'R09': ('yes','C','excess_waste_offset-updatewastedallocationtracker-delta--autonomous','','case','true negative','OC-367, OC-373','','R21 (OC-367/373 closed as covered)','','',''),
'R10': ('yes','B','excess_waste_bytes-updatewastedallocationtracker-wastedbytes--autonomous (via helper unit updateWastedAllocationTracker(); traces :285-287)','','case','true negative','','','','','5','stage 5 read the case (both agents) and raised no candidate'),
'R11': ('yes','C','row_overhead_size-intrie_init-limitinmb--autonomous','','case','true positive','OC-438 (open), OC-447 (skipped)','','','','p2','OCs open or skipped (non-default property); no phase-2 run yet'),
'R12': ('yes','C','row_overhead_size-intrie_init-limitinmb--autonomous','','case','true positive','OC-438 (open), OC-447 (skipped)','','','','p2','OCs open or skipped (non-default property); no phase-2 run yet'),
'R13': ('yes','C','no_constraint-allocateblock-inchunkpointer--autonomous','','case','true negative','OC-436 (skipped), OC-448 (open)','','','','p2','OCs skipped (overshoot already capped) or open'),
'R14': ('yes','C','trie_2gb_hard_limit-allocateblock-leadbit--autonomous','','case','true positive','OC-382, OC-383, OC-384','U13 (OC-383)','U13; C8 (OC-382 closed as covered)','U13','',''),
'R15': ('no','','','','none','','','','','','1','query design: null checks excluded (IfCheckCore.qll:38-46); here array == null is where a new content chunk is allocated'),
'R16': ('yes','D','','','queued-not-read','','','','','','2','band-D cut-off: band-D set A, status open'),
'R17': ('yes','D','','','queued-not-read','','','','','','2','band-D cut-off: helper isExpandableChain() open in band-D set A; extension rows band D, never queued'),
'R18': ('yes','D','','','queued-not-read','','','','','','2','band-D cut-off: band-D set A, status open'),
'R19': ('yes','A','partition-key-max-size-descend-data-length--autonomous','','case','true negative','OC-47 (open), OC-244, OC-250 (skipped)','','','','p2','OCs open or skipped (non-default constraint)'),
'R20': ('yes','A','','row_overhead_size-intrie_init-limitinmb--autonomous (extension order 61 skipped as covered; case traces reachedAllocatedSizeThreshold)','read-not-case','(lenient) true positive','(lenient) OC-438, OC-447','','','','3','read and skipped as covered by an existing case on the same threshold (no own case file)'),
'R21': ('yes','C','','','queued-not-read','','','','','','3','never read: extension band C, queue order 403 (test-only helper)'),
'R22': ('yes','A','memtable_heap_space-needsCleaning-nextClean--autonomous','','case','true positive','OC-157, OC-166','','C6 (OC-157/166 closed as covered)','','',''),
'R23': ('yes','B','','memtable_heap_space-needsCleaning-nextClean--autonomous (traces updateNextClean :137-147)','read-not-case','(lenient) true positive','(lenient) OC-157, OC-166','','','','3','read and skipped as covered (extension order 198); the if-corpus row :144 was refused in band-D set B'),
'R24': ('yes','A','memtable_heap_space-tryAllocate-limit--guided, memtable_offheap_space-tryAllocate-limit--guided, memtable_heap_space-tryAllocate-limit--autonomous','','case','true positive','OC-41, OC-53, OC-66, OC-67, OC-69, OC-70, OC-71, OC-120, OC-121','','C6, R21 (OCs closed as covered)','C6','',''),
'R25': ('yes','A','memtable-offheap-space-allocate-size--autonomous','','case','true positive','OC-54, OC-55, OC-254, OC-255','R1-V (OC-54)','R1-V','','',''),
'R26': ('yes','B','max_region_size-tryswapregion-minsize--autonomous','','case','true negative','OC-330, OC-336','','C6 (OC-330 closed as covered)','','',''),
'R27': ('yes','C','','max_region_size-tryswapregion-minsize--autonomous (traces :167-169)','queued-not-read','(lenient) true negative','(lenient) OC-330, OC-336','','','','3','own unit never read (extension band C, order 493); the clamp is traced in the case of :166'),
'R28': ('no','','','','none','','','','','','1','query gap: Semaphore API matched only as java.util.concurrent.Semaphore (CapacityEnforcementCore.qll:269-270); this is org.apache.cassandra.utils.concurrent.Semaphore'),
'R29': ('yes','A','max-region-size-region-allocate-capacity--autonomous','','case','weak true negative','OC-243','','C6 (OC-243 closed as covered)','','',''),
'R30': ('yes','A','max-cloned-size-allocate-size--autonomous','','case','true negative','OC-30, OC-256, OC-257, OC-267','','C6, R21 (OCs closed as covered)','B28','',''),
'R31': ('yes','A','slab-region-size-region-allocate-capacity--autonomous','','case','true negative','OC-7, OC-265, OC-266, OC-268','C6 (OC-7)','C6; R21','','',''),
'R32': ('yes','C','','memtable_offheap_space-applySimpleConfig-memtable_offheap_space--autonomous (cites SlabPool.java:28)','queued-not-read','(lenient) true positive','(lenient) 3 OCs','','','B25','3','own unit never read (extension band C, order 494); the mode switch is cited in a config-validation case'),
}
ref = list(csv.DictReader(open(os.path.join(HERE, 'reference.csv'))))
assert set(H) == {r['ref_id'] for r in ref}, set(H) ^ {r['ref_id'] for r in ref}
cols = ['ref_id','file','line','certainty','kind','constraint','s1_unit','s2_band','s3_case','s3_lenient_case','s3_unit_status',
        's4_outcome','s5_ocs','p2_direct_tp','p2_chain_tp','p2_tp_citing_line','furthest_missed_stage','miss_reason']
rows = []
for r in ref:
    h = H[r['ref_id']]
    rows.append(dict(zip(cols, [r['ref_id'], r['file'], r['line'], r['certainty'], r['kind'], r['constraint']] + list(h))))
w = csv.DictWriter(open(os.path.join(HERE, 'raw', 'pipeline-match.csv'), 'w'), fieldnames=cols); w.writeheader(); w.writerows(rows)

def table(sel, name):
    n = len(sel)
    def c(f): return sum(1 for r in sel if f(r))
    s1 = c(lambda r: r['s1_unit'] == 'yes')
    s2 = c(lambda r: r['s2_band'] in 'ABC' and r['s2_band'])
    s3 = c(lambda r: r['s3_case'])
    s3r = c(lambda r: r['s3_case'] or r['s3_unit_status'] == 'read-not-case')
    s3l = c(lambda r: r['s3_case'] or r['s3_lenient_case'])
    s4 = c(lambda r: r['s3_case'] and r['s4_outcome'])
    s4l = c(lambda r: (r['s3_case'] and r['s4_outcome']) or r['s4_outcome'].startswith('(lenient)'))
    s5 = c(lambda r: r['s3_case'] and r['s5_ocs'])
    s5l = c(lambda r: r['s5_ocs'] and 'none' not in r['s5_ocs'])
    p2d = c(lambda r: r['p2_direct_tp'])
    p2c = c(lambda r: r['p2_chain_tp'])
    p2any = c(lambda r: r['p2_chain_tp'] or r['p2_tp_citing_line'])
    print('\n%s (n = %d)' % (name, n))
    for lab, k, extra in [('stage 1: a CodeQL unit at the check', s1, ''), ('stage 2: banded A-C', s2, ''),
                          ('stage 3: read (own case or skipped as covered)', s3r, ''), ('stage 3: own case file', s3, 'lenient %d' % s3l),
                          ('stage 4: case verified', s4, 'lenient %d' % s4l), ('stage 5: >= 1 OOM candidate', s5, 'lenient %d' % s5l),
                          ('phase 2: TP directly from its OC', p2d, ''), ('phase 2: TP via chain (OC promoted or closed as covered)', p2c, 'any incl. TP citing the line %d' % p2any)]:
        print('  %-58s %2d/%d = %5.1f%%  %s' % (lab, k, n, 100.0 * k / n, extra))
table(rows, 'all reference items')
table([r for r in rows if r['certainty'] == 'clear'], 'clear items only')
from collections import Counter
print('\nfurthest missed stage:', Counter(r['furthest_missed_stage'] or 'none' for r in rows))
