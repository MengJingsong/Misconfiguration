# Local recall check: Cassandra memtable (phase 1 entry, stages 1–5 and phase 2)

*Built 2026-12-07, approved by the owner the same day; PAPER-PLAN §4 item "A local recall / ground-truth check".*
Cassandra 5.0.9 (`systems/cassandra/source`, `build.xml` `base.version` 5.0.9).

**What this measures.** We take one subsystem and enumerate every capacity check in it by hand, independently of the
pipeline. We then ask how many of those checks each pipeline stage reached. The pipeline's precision and
reproducibility are measured elsewhere; this is the false-negative side, for one scope only.

## 1. Method

1. **Scope** (§2) was fixed before any enumeration. The CodeQL results and stage-2 bands were not consulted for it.
2. **Reference set**:
   - **Two independent enumerations.** Two fresh agents each read every in-scope line, top to bottom, then grepped
     again.
     - They worked on a copy of the in-scope files outside the repo.
     - They were forbidden to open `experiments/`, `codeql-queries/`, `paper/` or git history. Both report that they
       did not.
   - **The definition they used** follows
     [`capacity-enforcement-exp/README.md`](../../experiments/capacity-enforcement-exp/README.md) §3.1 and §3.7
     (Rule 1 level).
     - A check is a comparison, or a call that performs one, between a usage-side quantity (bytes or items held, or
       one item's size) and a limit-side quantity.
     - Its outcome must change whether, where or how much memory, how many items or how many bytes are allocated or
       held. Reclaim, block, reject, rollover, clamp and strategy switch all count.
     - All forms of §3.7.2 count.
     - Rules 2 and 3 (does the check really bound usage?) are **not** applied: they decide a case's estimate, not
       whether a check exists.
     - Excluded: null and flag checks, plain iteration bounds, ordering comparisons, and time-only limits.
   - **Adjudication.** A third fresh agent, equally blind to the pipeline, merged the two lists, re-read the source
     for every row, decided each disagreement, and swept once more for checks both had missed. It found none.
3. **Matching against the pipeline** (§4) was done afterwards, from the committed and regenerated pipeline data.
   - The mechanical part is `raw/match-pipeline.py`, which writes `raw/pipeline-match-auto.csv`.
   - The hand-checked result is `raw/recall-table.py`, which writes `raw/pipeline-match.csv` and prints the table.
     Rerun it from the repo root.
   - The stage-1 CSVs present on this machine match the FLOWCHART §5.1 row counts (4,489 / 1,099 / 5,552 / 2,492).

## 2. Scope

30 files under `src/java/org/apache/cassandra/`, listed in [`raw/scope-files.txt`](raw/scope-files.txt). About 7k lines
are in scope.

| Part | Files |
|---|---|
| `db/memtable` (all 12) | AbstractAllocatorMemtable, AbstractMemtable, AbstractMemtableWithCommitlog, AbstractShardedMemtable, Flushing, Memtable, ShardBoundaries, ShardedMemtableConfigMXBean, ShardedSkipListMemtable, SkipListMemtableFactory, SkipListMemtable, TrieMemtable |
| Allocators and cleaner, `utils/memory` (14) | MemtablePool, HeapPool, NativePool, SlabPool, MemtableAllocator, MemtableBufferAllocator, NativeAllocator, SlabAllocator, MemtableCleaner, MemtableCleanerThread, Cloner, ByteBufferCloner, HeapCloner, EnsureOnHeap |
| Memtable data structures the memtables call (3) | `db/tries/InMemoryTrie.java` (TrieMemtable's store), `db/partitions/AtomicBTreePartition.java` and `BTreePartitionUpdater.java` (SkipList memtables' partitions) |
| Flush triggering | `db/ColumnFamilyStore.java` **lines 996–1444 only**: `switchMemtableOrNotify`, `switchMemtableIfCurrent`, `switchMemtable`, `forceFlush`, `PostFlush`, `Flush`, `flushMemtable`, `signalFlushRequired` |

Out of scope by decision:
- `BufferPool` and `BufferPools`: chunk cache and networking, not the memtable.
- `MemoryUtil` and the endian utils: raw unsafe access.
- `InMemoryReadTrie`: the read side.
- `DatabaseDescriptor`: config validation.
- The commit log: `commitlog_total_space` triggers flushes from outside.
- `NativeCell` and `BTree.LeafBuilder`.

Several pipeline cases target these neighbours, e.g. `memtable_heap_space-LeafBuilder-allocated`,
`nativecell-int-max-size-NativeCell-size`, `commitlog_total_space-maybeFlushToReclaim-unused` and the
`applySimpleConfig` validations. They are not counted.

## 3. Reference set

**32 checks** ([`reference.csv`](reference.csv)): **21 clear, 11 borderline**.

| | Count |
|---|---|
| Enumeration A / B | 31 rows each (A: 21 clear + 10 borderline; B: 22 + 9) |
| Union | 34 sites |
| Listed by both | 28 sites: 23 identical, 4 differ in kind only, 1 differs in certainty |
| Only A / only B / added by the adjudicator | 3 / 3 / 0 |
| Included / excluded | 32 / 2 |

The 6 one-sided items and how they were decided ([`raw/adjudication.csv`](raw/adjudication.csv)):
- **A only, `AbstractAllocatorMemtable:273`** (`Math.max` of two usage ratios): excluded. There is no limit operand,
  and the choice is the row for line 274.
- **A only, `SkipListMemtable:76`** (`userDefinedOverhead > 0`): excluded. It is a "property set?" sentinel that
  picks an accounting constant.
- **A only, `Flushing:110`**: included, borderline. The disk-space comparison it performs is in `Directories.java`.
- **B only, `TrieMemtable:137`, `ShardedSkipListMemtable:101`, `SkipListMemtable:227`**: included, borderline. Each is
  a creation loop whose configured bound fixes how many objects are created.
- **Certainty**: `AtomicBTreePartition:283` was borderline for A and clear for B; it is now clear (a clamp of a byte
  budget).
- **Changed although both agreed**: the adjudicator moved `InMemoryTrie:64 > 2047` from clear to borderline. It
  compares a configured limit with a constant and has no usage side.

By kind:

| Kind | Items |
|---|---|
| region-capacity | 9 |
| cumulative-memory | 4 |
| item-count | 5 |
| reclaim-trigger | 4 |
| type-width | 3 |
| per-item-size | 4 |
| disk-space | 1 |
| other | 2 |

The kinds use the adjudicated values; see `reference.csv`.

## 4. Recall per stage

How each stage is counted:

| Stage | Reached when |
|---|---|
| S1 | A stage-1 unit sits at the check: a Narrowed or Enforcement row at the line (±1), or a helper/verdict unit whose comparison is that line. A capacity-set unit for the limit field alone does not count. |
| S2 | That unit is banded A–C. Band D is the cut-off: it is queued but not read so far. |
| S3 read | The unit was read: it became a case, or was skipped as covered by an existing case. |
| S3 case | The check is the target of a case file. Through a helper unit counts. |
| S4 | That case has a stage-4 outcome. |
| S5 | Stage 5 raised at least one OOM candidate (OC) from it. |
| Phase 2 | An OC from it became a true positive, or was closed as covered by one. |

**Lenient** counts S3–S5 for checks whose own unit was not a case but which a case on the same constraint traces
line by line, e.g. `MemtablePool:145` inside the `needsCleaning` case.

| Stage | All 32 | Clear 21 | Lenient (all / clear) |
|---|---|---|---|
| **S1** CodeQL unit at the check | **25 (78 %)** | **19 (90 %)** | |
| **S2** banded A–C | 22 (69 %) | 16 (76 %) | |
| **S3** read | 18 (56 %) | 15 (71 %) | |
| **S3** own case file | **16 (50 %)** | **13 (62 %)** | 23 (72 %) / 17 (81 %) |
| **S4** stage-4 verified | 16 (50 %) | 13 (62 %) | 23 / 17 |
| **S5** at least one OC | 15 (47 %) | 12 (57 %) | 21 / 16 |
| **Phase 2**, TP straight from its OC | 3 (9 %) | 3 (14 %) | |
| **Phase 2**, TP via chain (OC promoted or closed as covered) | 11 (34 %) | 10 (48 %) | 12 counting TP case files that cite the line |

Reading the table:
- **S4 loses nothing.** Every case in scope has a stage-4 result. The two in-scope cases without one target sentinel
  tests that the reference set excludes.
- **S5 loses one.** `AtomicBTreePartition:286`'s case was read by both stage-5 agents, which raised no clue.
- **Phase 2 is not a recall stage.** Most checks are not expected to yield an OOM. The row only shows how many of the
  subsystem's checks a true positive goes through.
  - The direct TPs: `InMemoryTrie:148` → U13, `NativeAllocator:144` → R1-V, `SlabAllocator:201` → C6.
  - The chain adds those whose OCs were closed as covered by C6, R21 or C8.
  - B25 cites `SlabPool:28` and B28 cites `SlabAllocator:92`.

## 5. Misses and their reasons

For each of the 21 checks with no own case file, the reasons fall into four groups.

**Query design or gap (stage 1): 7 (2 clear).**

| Ref | Check | Reason |
|---|---|---|
| R06 | `TrieMemtable:200` `catch (InMemoryTrie.SpaceExhaustedException)` (clear) | **Query gap.** `capacityExceptionCatch` (`CapacityEnforcementCore.qll:276-288`) lists only JDK exception types. Traced in the `trie_2gb_hard_limit` case anyway. |
| R28 | `NativeAllocator:215` `permits.tryAcquire(1)`, 8-region race stash (clear) | **Query gap.** The Semaphore API is matched only as `java.util.concurrent.Semaphore` (`:269-270`); Cassandra's own `utils.concurrent.Semaphore` is missed. No case traces it. |
| R03, R05, R04 | `ShardedSkipListMemtable:101`, `TrieMemtable:137`, `SkipListMemtable:227` creation loops (borderline) | **Query design.** Counted `for` loops were dropped on 2026-11-11 (`:134`). The presize arrays next to them are capacity-set units, band D. |
| R15 | `InMemoryTrie:168` `array == null` (borderline) | **Query design.** Null checks are excluded (`IfCheckCore.qll:38-46`). Here, though, the null test is the content-chunk rollover. |
| R02 | `Flushing:110` (borderline) | **Scope artefact.** The comparison sits in `Directories.java`, which has its own unit and case (`DataDirectory_getAvailableSpace`, a true positive). |

**Band-D cut-off (stage 2): 3 (all clear).** R16 `InMemoryTrie:296` (`SPARSE_CHILD_COUNT`), R17 `:416`
(`isExpandableChain`) and R18 `:485` (embedded-prefix room) are trie node-layout checks.
- They are band D and sit in band-D set A, status `open`.
- The extension rows of R17 are band D and never queued.
- All three are small fixed-size cell or slot limits. They are real capacity checks that no stage has read. Whether
  they have any OOM potential has not been judged.

**Queued but not read, or read and folded into another case (stage 3): 6 (3 clear).**
- **R20 `InMemoryTrie:953`** (the trie flush threshold, band A) and **R23 `MemtablePool:145`** (band B) were read.
  Each was skipped as covered by an existing case on the same constraint (`row_overhead_size-intrie_init`,
  `needsCleaning`). No case of their own.
- **R27 `NativeAllocator:168`** (the `MAX_REGION_SIZE` clamp), **R07 `TrieMemtable:483`**, **R21 `InMemoryTrie:963`**
  (test-only) and **R32 `SlabPool:28`** are extension band C at queue orders 397–494. Stage 3 has read orders 1–239.
  R27, R07 and R32 are traced in neighbouring cases anyway.

**Read, cased and verified, but no OC (stage 5): 1.** R10 `AtomicBTreePartition:286`.

**Main reasons, in order:**
1. **Stage 1 form gaps.** Two are real query gaps (custom exception type, custom Semaphore class). Five are design
   exclusions (counted loops, null checks) that the owner may want to revisit.
2. **The band-D cut-off.** Three clear checks.
3. **Folding into an existing case.** This hides no constraint but leaves the check without its own trace. The lenient
   column shows it costs about 7 points at stage 3.

Recall is high where it matters for the paper's claims. Every check on the memtable's own memory budget reached stage
4 and stage 5, counting the lenient case of the `MemtablePool:145` threshold: the pool limit
(`memtable_heap_space`/`memtable_offheap_space`), the cleaning thresholds, the region and slab sizes, `MAX_CLONED_SIZE`,
and the trie 2 GiB and size thresholds. The misses are in trie node layout, shard and loop counts, and two helper forms.

## 6. Precision side (for context, not recall)

Three in-scope pipeline cases target sites that the reference set does **not** count as capacity checks. All three
are sentinel or CAS tests:
- `excess_waste_bytes-uselock-wastetracker` (`AtomicBTreePartition:258/260`);
- `no_constraint-avoidreservedvalues-wastetracker` (`:300`);
- `none-allocateoversize-peer` (`NativeAllocator:194`).

Their stage-3 estimates are all `negative`, which agrees with the reference set.

## 7. Owner spot-check list

These are the borderline items. Each changes the denominator. Rule them in or out, and the "clear" column becomes all
items.

| Ref | Check | Question |
|---|---|---|
| R01 | `AbstractAllocatorMemtable:274` `ratio > largestRatio` | Does choosing the flush victim, by comparing memtables' usage ratios with each other (no limit operand), count? (A pipeline case exists; outcome weak false negative.) |
| R02 | `Flushing:110` `getWriteableLocationAsFile(estimatedSize)` | Does an in-scope call count when its disk-space comparison is in an out-of-scope helper? |
| R03, R04, R05 | shard-creation loops `i < splits` (Sharded/Trie), row-overhead estimate loop `i < count` | Does a creation loop bounded by a configured item count count? If yes, the counted-`for` exclusion (2026-11-11) is a recall gap. |
| R07 | `TrieMemtable:483` `getKeyLength() < MAX_RECURSIVE_KEY_LENGTH` | Does a threshold that bounds stack depth, not heap, count? |
| R11, R12 | `InMemoryTrie:64` `limitInMB < 1 \|\| > 2047` | Does validating a configured limit against constants, with no usage side, count? |
| R32 | `SlabPool:28` `maxOffHeapMemory == 0` | Same question as R11/R12: a config value tested against 0 to choose on-heap slabs. |
| R15 | `InMemoryTrie:168` `array == null` | Does a null test that fires exactly when a new content chunk is needed count as a chunk-capacity check? If yes, the null-check exclusion is a recall gap. |
| R21 | `InMemoryTrie:963` (`@VisibleForTesting`) | Does test-only code count? |

Also for the owner:
- **Clear but structural.** The adjudicator rated the trie node-layout checks R16–R18 clear, as cell or slot
  capacities. A quick yes/no on whether such fixed-size layout limits belong in the inventory would settle the
  band-D misses.
- **Possible upstream bug.** All three blind agents flagged it independently. `InMemoryTrie`'s size threshold (`:64`,
  `:953`) is read from `cassandra.memtable.row_overhead_size` (`MEMTABLE_OVERHEAD_SIZE`), the same property
  SkipListMemtable uses for row overhead. The dedicated `cassandra.trie_size_limit_mb` is unused in scope. The
  pipeline case `row_overhead_size-intrie_init-limitinmb` already names this property.
- **Incidental.** The enumerators also noted `Memtable.java:336` `FlushablePartitionSet.isEmpty()` returning
  `partitionCount() > 0`, which looks inverted. See `raw/enumeration-*-notes.md`. Not a capacity check; not checked
  further.

## 8. Files

| File | What |
|---|---|
| `reference.csv` | The 32 adjudicated checks (ref_id, file, line, method, snippet, operands, constraint, kind, form, effect, decision sites, certainty, owner question, source A/B) |
| `raw/enumeration-A.csv`, `raw/enumeration-B.csv` (+ `-notes.md`) | The two blind enumerations, unchanged, with each agent's exclusion notes |
| `raw/adjudication.csv` | The union, 34 items, with agreement, decision and reason |
| `raw/pipeline-match.csv` | Per check: stage-1 unit, band, case, stage-4 outcome, OCs, phase-2 TPs, missed stage and reason (hand-checked) |
| `raw/pipeline-match-auto.csv`, `raw/match-pipeline.py` | The mechanical stage 1–3 match the hand check started from |
| `raw/recall-table.py` | The hand-checked match and the recall table (§4) |
| `raw/pipeline-stage12-rows.csv`, `raw/stage12-map.py` | All 210 in-scope stage-1 rows → 181 units with bands |
| `raw/pipeline-stage3-cases-inscope.tsv`, `raw/pipeline-stage5-ocs.tsv`, `raw/pipeline-phase2-tp-citations.tsv` | In-scope cases, their OCs and statuses, and in-scope citations in phase-2 TP case files |
| `raw/scope-files.txt` | The scope |
| `progress.md` | Run log |
