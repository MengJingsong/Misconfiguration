# Notes for enumeration.csv (enumerator A)

Scope: the 29 listed files plus ColumnFamilyStore.java lines 996-1444. All files were read top to bottom, then swept with grep for comparison operators, min/max, assert, check*, tryAcquire, offer, CAS, shifts, numberOfLeadingZeros, ==/!= against constants, and size/capacity/limit/threshold words. 31 rows: 21 clear, 10 borderline.

## (i) Comparisons looked at and excluded

### utils/memory
- MemtablePool.java:57 `checkArgument(cleaner != null)`: null check.
- MemtablePool.java:144 `current == next || compareAndSet`: CAS retry on the cached threshold. The size comparison that follows is A002.
- MemtablePool.java:179, :194 `assert size >= 0`: sign checks, no bound.
- MemtablePool.java:180, :201, :208 `size == 0` early return: skips zero-size updates, no limit.
- MemtablePool.java:228-239, MemtableAllocator.java:292-295 ratio computations and `Float.isNaN`: no comparison against a limit (NaN when limit is 0).
- MemtableAllocator.java:162 `size <= 0` in adjust(): sign dispatch between release and allocate, no bound. It does decide whether the limited path (A003) is used.
- MemtableAllocator.java:171 `assert size >= 0`: sign check.
- MemtableAllocator.java:180 `opGroup.isBlocking()`: state check, no size operand. When true the allocation is recorded without the limit check, so the pool can overshoot `memtable_*_space` while a flush barrier waits (ColumnFamilyStore.java:1238 `writeBarrier.markBlocking()` sets this).
- MemtableAllocator.java:46, :50, :209, :227, :246 LifeCycle state checks.
- MemtableCleanerThread.java:73, :76, :97: these call `pool.needsCleaning()`. They are listed as decision sites of A001, not as rows.
- NativeAllocator.java:55 `i <= MAX_REGION_SIZE` static loop: builds one stash per size class (8 KiB..1 MiB). This is a sized initialisation loop, not a check.
- NativeAllocator.java:140, SlabAllocator.java:85 `assert size >= 0`: sign checks.
- NativeAllocator.java:151 `(peer = region.allocate(size)) > 0` and :194 `== -1`: tests of the A009 verdict, listed as decision sites.
- NativeAllocator.java:164, :175 null checks (first region / empty stash).
- NativeAllocator.java:284, SlabAllocator.java:212 `Math.max(0, capacity - offset)`: only used in toString.
- SlabAllocator.java:86, ByteBufferCloner.java:75 `size == 0` returns EMPTY_BYTE_BUFFER: zero-size special case, no limit.
- SlabAllocator.java:108 `cloned != null`, :132, :138 null checks: verdict tests of A011 and region acquisition.
- HeapPool, NativePool, MemtableBufferAllocator, MemtableCleaner, Cloner, HeapCloner, EnsureOnHeap: no comparisons involving sizes.

### db/memtable
- AbstractAllocatorMemtable.java:81-82 `getMemtable*SpaceInMiB() << 20`: unit conversion with no overflow check. Not a comparison.
- AbstractAllocatorMemtable.java:207, :229 `period > 0` and `nanoTime() - creationNano >= period`: time-based flush (`memtable_flush_period_in_ms`).
- AbstractAllocatorMemtable.java:260, :270, :287 instanceof and null checks.
- AbstractMemtable.java:86, :100, :112: timestamp and min-tracker comparisons.
- AbstractMemtableWithCommitlog.java:103, :104, :125: commit-log position ordering, used to route writes. No size involved.
- ShardBoundaries.java:68-73, :82, :103-110: token routing and iteration.
- AbstractShardedMemtable.java:61, :70-78: shard count chosen from the option, system property `cassandra.memtable.shard.count`, or the CPU count. There is no bound or positivity check on the value set through JMX (`setDefaultShardCount`). Not a comparison.
- ShardedSkipListMemtable.java:101, TrieMemtable.java:137 `i < splits`: create one shard per configured shard. Sized initialisation, no check.
- ShardedSkipListMemtable.java:171, :180, :172; TrieMemtable.java:251, :252, :260, :489, :490: timestamp min.
- ShardedSkipListMemtable.java:153, TrieMemtable.java:233 `int total += shard.size()`, and :266/:354 `int keyCount`: the partition count is accumulated in an int with no overflow check. No comparison.
- ShardedSkipListMemtable.java:222-234: shard index range iteration.
- SkipListMemtable.java:124, ShardedSkipListMemtable.java:366 `(int)(token heap size + ROW_OVERHEAD_HEAP_SIZE)`: narrowing cast with no guard. No comparison.
- SkipListMemtable.java:227 `i < count`: the overhead-estimation loop allocates `cassandra.memtable_row_overhead_computation_step` (default 100000) test keys once at class init. Sized loop, not a check.
- SkipListMemtable.java:230: rounding test. SkipListMemtable.java:265: `heavilyContendedRowCount > 0`, logging only.
- Memtable.java:336 `FlushablePartitionSet.isEmpty()` returns `partitionCount() > 0`. This is an emptiness test, not a capacity check. The logic looks inverted: it returns true when there are partitions.
- Flushing.java:62 checkState null; :70 null; :80 iteration; :164, :167 partition liveness and emptiness.
- TrieMemtable.java:192 `reachedAllocatedSizeThreshold()`: decision site of A027. TrieMemtable.java:461 `tryLock` is lock contention, not a capacity check.

### db/tries/InMemoryTrie.java
- :170 `assert ofs == 0`: consistency assert on the chunk layout, no size bound.
- :188, :971, :979, :1013 bufferType tests (on-heap vs off-heap accounting).
- :228, :286, :291, :395, :406, :425: transition-byte and node-type comparisons.
- :281, :300, :346 loops over the fixed 6 sparse children and the order word. These walk existing data. The capacity decision is A023.
- :360, :369, :378, :424, :481, :508, :509, :561, :706, :713, :762, :779, :825, :829, :839, :846: structural asserts.
- :527 `getUnsignedByte(flags) < BLOCK_SIZE` (isEmbeddedPrefixNode): node-encoding discriminator. Its callers at :512 and :756 decide between in-place update and a new prefix node, but the test itself is about node type, not room.
- :549, :552, :556, :659, :664, :676, :681, :700, :702, :727, :743, :746, :754-:760, :777, :780, :788, :834, :898, :905, :911, :915, :924, :927, :934: pointer, identity, depth and content-index tests used for traversal.
- :992 `idx < contentCount`: iterator bound over existing data.
- :1017, :1018, :1025: computation of unusedReservedMemory (metrics/test), no decision.

### db/partitions
- AtomicBTreePartition.java:233, :241, :249, :260, :278, :300: lock-state and reserved-value tests with no size operand. :168 is a decision site of A029/A031.
- BTreePartitionUpdater.java:61 null; :98, :100, :108, :111, :114 emptiness and liveness; :146 identity; :150 timestamp-delta min; :152, :161 cloner null.

### db/ColumnFamilyStore.java 996-1444 (no rows)
- :1003, :1096 `shouldSwitch(reason)`: dispatch on flush reason.
- :1018 identity of the current memtable; :1071, :1281 `isClean()` emptiness; :1149, :1157 null and error checks.
- :1089 `mayContainDataBefore(position)`: commit-log position ordering. This flush is driven by commit-log dirtiness, but the size check against the commit-log space limit lives in the caller (CommitLog), outside the scope.
- :1304 `i < flushRunnables.size()`: iteration. Note that `executors[i]` is indexed without checking that there are at least as many executors as runnables.
- :1332 `writer.getBytesWritten() > 0`: drops empty sstables. Emptiness test, no limit.
- :1373, :1374 Math.max/min: statistics for a log line.
- :1429 commit-log position compare in a CAS loop.

## (ii) Judgement calls
- Call sites of a helper whose comparison is in scope are listed in `decision_sites`, not as separate rows. This follows the granularity rule. Examples: MemtableAllocator.java:175/:187 for A003, TrieMemtable.java:192 for A027, NativeAllocator.java:151/:194 for A009, SlabAllocator.java:107-112 for A011.
- TrieMemtable.java:200 (catch SpaceExhaustedException) is its own row (A016, form `exception`) as well as the throw site A021. The task lists "catching an overflow/space exception" as a form, and the catch has its own effect: rethrow as IllegalStateException.
- InMemoryTrie.java:64 is split into two rows because it compares against two limits. `< 1` is config range validation (borderline). `> 2047` keeps `1024*1024*limitInMB` within int range and below the 2 GB trie limit (clear, type-width).
- InMemoryTrie reads its trie size limit from `CassandraRelevantProperties.MEMTABLE_OVERHEAD_SIZE` (`cassandra.memtable.row_overhead_size`). SkipListMemtable reads the same property as its row-overhead override. A separate `MEMTABLE_TRIE_SIZE_LIMIT` (`cassandra.trie_size_limit_mb`) exists but is not referenced in scope. As a result, setting the row-overhead property also changes the trie flush threshold and the class-init validation. A018, A019 and A027 record this.
- InMemoryTrie.java:416 (A024) and :485 (A025) are rated clear, kind region-capacity. Each tests whether the existing 32-byte block has room, which decides whether a new block is allocated. Only the room operand got a row; the CHAIN_MAX_OFFSET and SPLIT_OFFSET operands are node-type tests.
- InMemoryTrie.java:168 `array == null` (A022) is borderline. Syntactically it is a null check, but it is where a new content chunk gets allocated once the count crosses a chunk boundary.
- AbstractAllocatorMemtable.java:273/:274 (A012/A013) are borderline. They choose which memtable to flush by comparing usage with usage, not with a limit.
- AtomicBTreePartition (A029-A031) bounds *wasted* allocation from optimistic CAS retries: a 10 MiB budget refilled over time. kind is `other` for the budget rows. A030, the window clamp, is borderline because it mixes in time.
- SlabPool.java:28 (A004) and SkipListMemtable.java:76 (A014) compare config values with 0 and have no usage operand. Both are kept as borderline because they change the allocation strategy or the bytes accounted.
- Flushing.java:110 (A015) is borderline. The disk-space comparison is inside out-of-scope `Directories.getWriteableLocation` (`candidate.availableSpace < writeSize`, which throws FSDiskFullWriteError); only the call is in scope.
- TrieMemtable.java:483 (A017) is borderline. It bounds recursion (stack depth), not heap or off-heap bytes.
- InMemoryTrie.java:963 (A028) is borderline because it is test-only (@VisibleForTesting).
- Unguarded arithmetic noted but not listed (no comparison): `cur + size` in MemtablePool.java:156/:158; `contentCount++` with no limit on the 25 content chunks (InMemoryTrie.java:164); `currentDepth * 5 * 2` (:671); `Integer.highestOneBit(minSize) << 3` (NativeAllocator.java:167, bounded by A005/A007 in practice).
- SlabAllocator's global `RACE_ALLOCATED` queue (SlabAllocator.java:55, :151) has no bound, unlike NativeAllocator's 8-permit stash (A008).
