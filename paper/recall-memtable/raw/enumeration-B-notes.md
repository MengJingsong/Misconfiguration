# Notes for enumB (Cassandra 5.0.9 memtable capacity checks)

Reading: every in-scope file read top to bottom (ColumnFamilyStore.java only lines 996-1444), then a grep sweep for comparison operators, min/max, assert, check*, tryAcquire, CAS, catch, limit/capacity/threshold/SIZE/MAX_/MIN_. Line numbers checked against the copy.

## (i) Comparisons looked at and excluded

- MemtablePool.java:179, 194; MemtableAllocator.java:171; NativeAllocator.java:140; SlabAllocator.java:85: `assert size >= 0`. Sign check, no limit.
- MemtablePool.java:180, 201, 208: `size == 0` early return. Zero check, no limit.
- MemtablePool.java:229, 237; MemtableAllocator.java:293: NaN guards on usage/limit ratios (metrics only).
- MemtableAllocator.java:162: `size <= 0` in adjust(). Sign test that sends the call to release or allocate; the capacity check is tryAllocate (B003).
- MemtableAllocator.java:180: `opGroup.isBlocking()`. Flag, no size. It lets a write go past the pool limit when it blocks a flush barrier (set at ColumnFamilyStore.java:1238 markBlocking). Listed as a decision site of B003.
- MemtableAllocator.java:46, 50: lifecycle asserts.
- SlabAllocator.java:86; ByteBufferCloner.java:75: `size == 0` returns the empty buffer. Zero check.
- SlabAllocator.java:70, 89, 95, 139, 142: `allocateOnHeapOnly` flag tests. They follow from SlabPool.java:28 (B004).
- SlabAllocator.java:212; NativeAllocator.java:284: `Math.max(0, capacity - offset)` inside toString(). Display only.
- NativeAllocator.java:55: static loop `i <= MAX_REGION_SIZE` that creates one stash per region size class. Bound is a set of constants and does not track usage.
- NativeAllocator.java:151 (`> 0`), 194 (`== -1`): sentinel tests on the result of Region.allocate. Recorded as decision sites of B009.
- NativeAllocator.java:180; SlabAllocator.java:112, 140: CAS on the current region pointer (race handling, not a size).
- MemtableCleanerThread.java:73, 76, 97: calls to pool.needsCleaning(). Decision sites of B001/B002.
- AbstractAllocatorMemtable.java:207, 229: `period > 0` and the flush-period expiry. Time-based.
- AbstractAllocatorMemtable.java:273: `Math.max` of on-heap and off-heap ratios. Feeds B012, no limit.
- AbstractAllocatorMemtable.java:81-82: `<< 20` MiB-to-bytes conversion. No comparison and no overflow check.
- AbstractMemtable.java:100, 112; ShardedSkipListMemtable.java:171, 180; TrieMemtable.java:251, 260, 489, 490; BTreePartitionUpdater.java:150: timestamp / deletion-time / time-delta minimums.
- AbstractMemtable.java:86; ShardedSkipListMemtable.java:172; TrieMemtable.java:252: NO_STATS sentinel tests.
- AbstractMemtableWithCommitlog.java:85, 103, 104, 106, 125; ColumnFamilyStore.java:1429-1430; Memtable.java:391: commit-log position ordering.
- AbstractMemtableWithCommitlog.java:59, 66, 118, 119: state asserts.
- ShardBoundaries.java:70, 82, 103, 108: token ordering and empty-boundary tests.
- Flushing.java:62: checkState on the flush transaction (identity/null).
- Flushing.java:80; ColumnFamilyStore.java:1304: iteration over existing boundaries/runnables. Note: at CFS:1304 `executors[i]` is indexed by the runnable count, and the two lengths are not checked against each other.
- Flushing.java:110: `getWriteableLocationAsFile(estimatedSize)`. A disk-space check hides behind this call, but its comparison is in Directories.java (out of scope), which throws FSWriteError when no data directory has enough space. Not listed.
- Memtable.java:336: `FlushablePartitionSet.isEmpty()` returns `partitionCount() > 0`. This is an emptiness test, and it looks inverted (true when not empty). No limit.
- SkipListMemtable.java:76: `userDefinedOverhead > 0`. "Is the property set" sentinel that picks the per-partition overhead accounting constant. No usage operand.
- SkipListMemtable.java:124; ShardedSkipListMemtable.java:366: `(int)` cast of the overhead with no guard (no comparison).
- SkipListMemtable.java:230: rounding of the average size. SkipListMemtable.java:234: instanceof. SkipListMemtable.java:265: trace-logging count.
- ShardedSkipListMemtable.java:153; TrieMemtable.java:233: partition counts summed into an `int` (possible overflow, no check). ShardedSkipListMemtable.java:266; TrieMemtable.java:354: `int keyCount`, same.
- ShardedSkipListMemtable.java:222-232: shard-index range for iteration.
- TrieMemtable.java:192: `reachedAllocatedSizeThreshold()` call site. Decision site of B022, together with the `switchRequested` flag.
- TrieMemtable.java:461: tryLock (contention, not size).
- InMemoryTrie.java:170: `assert ofs == 0`. Consistency assert that goes with B017.
- InMemoryTrie.java:281, 300: loops bounded by SPARSE_CHILD_COUNT that walk existing children. The capacity decision is B018.
- InMemoryTrie.java:291, 425: transition-byte ordering.
- InMemoryTrie.java:406, 527 (isEmbeddedPrefixNode `< BLOCK_SIZE`), 681, 754-760: node-type and encoding tests. 527 picks between in-place update and a new prefix node, but it decodes a flag byte (flags < 32 means embedded) and does not measure room.
- InMemoryTrie.java:659, 777, 834: depth sentinels and walk control. Asserts at 215, 220, 360, 369, 378, 424, 481, 508, 509, 561, 706, 713, 762, 779, 825, 829, 839, 846 are structural.
- InMemoryTrie.java:971, 979, 1013: bufferType tests (on-heap vs off-heap accounting). InMemoryTrie.java:992: iterator bound. InMemoryTrie.java:1018, 1025: unusedReservedMemory arithmetic (metric, no comparison except a null test).
- InMemoryTrie.java:67: `1024 * 1024 * limitInMB` int multiply. Safe because of B013.
- AtomicBTreePartition.java:260, 278, 300: tests on the reserved TRACKER_* sentinel values.
- ColumnFamilyStore.java:1332: `writer.getBytesWritten() > 0`. An empty flush writer is aborted instead of committed. Emptiness test, no limit.
- ColumnFamilyStore.java:1281: `isClean() || truncate`. ColumnFamilyStore.java:1373-1374: max/min sstable size, used only in the log message.

## (ii) Judgement calls

- Helper comparisons (MemtablePool.tryAllocate, needsCleaning/updateNextClean, Region.allocate, reachedAllocatedSizeThreshold) get one row each at the comparison line. Their in-scope call sites are listed in `decision_sites` and do not get rows of their own.
- MemtablePool.java:128 and 145 get separate rows. They are two comparison sites against the same derived threshold (cached vs recomputed).
- InMemoryTrie.java:64 gets two rows (lower bound 1 and upper bound 2047), as the granularity rule requires. The lower bound is marked borderline.
- InMemoryTrie.java:64 and 953 read `CassandraRelevantProperties.MEMTABLE_OVERHEAD_SIZE` (`cassandra.memtable.row_overhead_size`, default "-1"; getInt(1861) returns 1861 when the property is unset). SkipListMemtable.java:75 uses the same property for the row heap overhead. `MEMTABLE_TRIE_SIZE_LIMIT` (`cassandra.trie_size_limit_mb`) exists but is not used in the scope. If the overhead property is set (for example 200 bytes for SkipList), the trie threshold becomes 200 MiB, and values above 2047 make TrieMemtable class init fail. Recorded as found. Not tested.
- TrieMemtable.java:200 (catch SpaceExhaustedException) has its own row, form `exception`, because the task lists catching a space exception as a form. Its comparison is InMemoryTrie.java:148 (B016).
- Marked borderline: SlabPool.java:28 (the limit compared to 0, with no usage operand); AbstractAllocatorMemtable.java:274 (memtable usages compared to each other to pick the flush victim); InMemoryTrie.java:168 (a null check that acts as a "chunk full" test, with the real arithmetic in InMemoryReadTrie.getChunkIdx, out of scope); InMemoryTrie.java:963 (test-only); TrieMemtable.java:483 (bounds stack use, not heap); the three config-bounded allocation loops at TrieMemtable.java:137, ShardedSkipListMemtable.java:101 and SkipListMemtable.java:227.
- AtomicBTreePartition waste tracking (B029-B031) is included. It is a byte budget, and running out of it changes the update strategy (pessimistic locking) to limit wasted allocation.
- The pool limit is a soft cap. Row overhead is allocated after the partition is inserted (SkipListMemtable.java:122-125), and blocking ops go past it (MemtableAllocator.java:180). Both are noted on B003.
- InMemoryTrie.addContent has no exhaustion check for the content arrays (25 chunk slots). Noted on B017, no extra row.
