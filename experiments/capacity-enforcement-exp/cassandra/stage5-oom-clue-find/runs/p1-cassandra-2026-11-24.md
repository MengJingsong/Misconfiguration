# Stage 5 phase 1 — Cassandra extension batch 1 (2026-11-24)

Full clue and `file:line` for each `OC-` row filed from the stage-5 runs of the extension set's batch 1 of 2026-11-24 (the two cases whose stage 4 finished: order 122 `rowsize-checkcanread-bytesread--autonomous`, true negative, and order 123 `profileload-capacity-beginsampling-capacity--autonomous`, true positive; one autonomous and one guided agent per case; guided agents used CP-1..CP-16). The candidate list row holds the agent's summary.

## OC-580

**Case file:** `rowsize-checkcanread-bytesread--autonomous` · **Agent:** autonomous · **Patterns:** —

**Summary:** A well-formed row is materialized whole on read and compaction, and is also serialized whole into a heap scratch buffer on write. rowSize is only the row's own length. All row/collection guardrails are off by default, so a non-frozen collection can grow through ~16 MiB appends to a multi-GiB row. At ~4-8 GiB it fills the default heap (min(RAM/2, 15.5 GiB)), e.g. 8 GiB on a 16 GiB host.

What holds the memory: the Row built by deserializeRowBody, i.e. every cell of the row as Cell<byte[]> objects in the Row.Builder BTree. A complex column's cell count is read from the data and looped with no bound: `int count = in.readUnsignedVInt32(); while (--count >= 0) { ... builder.addCell(cell) }`. The row is atomic: paging limits rows, not bytes inside one row, so a SELECT of that row (and every compaction or merge of it) holds the entire row in heap. On the write side (flush and compaction output), the whole row body is first serialized into the thread-local scratch DataOutputBuffer. That buffer grows by doubling (up to 64 MiB, then linear) and only then is copied to the file, so the row is held twice. Buffers larger than 1 MiB are dropped on close.

Why nothing stops it: the per-row limit (TrackedDataInputPlus.limit = rowSize) is not a cap. Its value is the row's own serialized size, read from the data. For well-formed data it always equals what is read, so it never binds. A row can grow without bound because each mutation is capped at max_mutation_size = commitlog_segment_size/2 = 16 MiB, but any number of mutations can append to the same row, e.g. UPDATE t SET m = m + {...}, or set/list appends to a non-frozen collection. Every guardrail that would cap this is disabled by default: partition_size_*, column_value_size_*, collection_size_* (null) and items_per_collection_* (-1).

Rough size at defaults: ~512 appends of 16 MiB give an 8 GiB collection in one row. With per-cell object overhead (Cell + CellPath + byte[] headers), deserializing a 2-4 GiB row already needs several GiB. The coordinator then builds the CQL collection value and the result message, another copy of similar size. A few concurrent reads of such a row (concurrent_reads = 32), or one compaction of it, exceed a default heap of min(RAM/2, 15.5 GiB), which is 8 GiB on a 16 GiB node.

**Where:** UnfilteredSerializer.java:585-587 (rowSize read from data and used as the limit), UnfilteredSerializer.java:614-626 (columns.apply over the whole row), UnfilteredSerializer.java:682-688 (unbounded complex-cell count loop into builder.addCell), UnfilteredSerializer.java:631 (builder.build()), UnfilteredSerializer.java:195-203 (whole row body serialized into DataOutputBuffer.scratchBuffer before writing), DataOutputBuffer.java:63-80 and CassandraRelevantProperties.java:203-204 (64 MiB doubling threshold, 1 MiB recycle cap), DatabaseDescriptor.java:898-899 (max_mutation_size = segment/2 = 16 MiB, per mutation only), Config.java:910-920 (partition/column-value/collection guardrails null or -1 by default), conf/cassandra.yaml:722 (concurrent_reads: 32), conf/cassandra-env.sh:51-66 (default heap min(RAM/2, 15872 MiB)).

## OC-581

**Case file:** `rowsize-checkcanread-bytesread--autonomous` · **Agent:** autonomous · **Patterns:** —

**Summary:** A corrupt cell length allocates new byte[l] (up to max_value_size, 256 MiB) before the rowSize limit can throw. Under the default disk_failure_policy=stop, a CorruptSSTableException does not stop transports, so reads keep hitting it. 32 concurrent reads × 256 MiB = 8 GiB transient humongous heap. Stage 4 measured 200 MiB per read at any L.

What holds the memory: ByteArrayAccessor.read does `byte[] b = new byte[length]; in.readFully(b);`. The array sized to the encoded length l is allocated first. Only then does readFully reach TrackedDataInputPlus.checkCanRead, which notices that l exceeds the row size and throws EOFException. The only bound on l is max_value_size, default 256 MiB, checked in AbstractType.read. Stage 4 confirmed the mechanism: one byte[] of V + 16 B per corrupt read (104,857,616 B and 209,715,216 B), identical whether L was 3 or 6 MiB. Three sequential 200 MiB reads pushed a 1 GiB heap to 773M and triggered G1 humongous-allocation pauses.

Why nothing stops repetition or concurrency: the default disk_failure_policy is `stop`. DefaultFSErrorHandler.handleCorruptSSTable stops transports only for `die` and `stop_paranoid`, so under `stop` the node keeps serving and every read of the corrupt row repeats the allocation. Up to concurrent_reads = 32 ReadStage threads can each hold one such array at the same time. Compaction threads and the (non-entire-sstable) stream receiver use the same deserializer and can add to it. The stream receiver gets a sender's corrupt sections through CassandraStreamReader.

Rough size at defaults: 32 × 256 MiB = 8 GiB of live humongous arrays. That equals the whole default heap on a 16 GiB host (min(RAM/2, 15.5 GiB)) and is half of the maximum default heap, before the normal working set is counted. Needs a corrupted length vint whose value is in (rowSize, 256 MiB], e.g. any 4-byte vint (lengths below 2^28). This is corrupt input; it is reachable through bit rot or a corrupt imported or streamed sstable.

**Where:** ByteArrayAccessor.java:100-104 (allocation before readFully), TrackedDataInputPlus.java:184-187 (the limit check, reached only inside readFully), AbstractType.java:582-600 (l bounded only by maxValueSize at :594), Cell.java:331-339 (value read with DatabaseDescriptor.getMaxValueSize()), UnfilteredSerializer.java:585-587 and :652/:685, Config.java:310 (max_value_size 256MiB), conf/cassandra.yaml:471 (disk_failure_policy: stop), DefaultFSErrorHandler.java:43-56 (CorruptSSTableException stops transports only for die/stop_paranoid), conf/cassandra.yaml:722 (concurrent_reads: 32).

## OC-582

**Case file:** `rowsize-checkcanread-bytesread--autonomous` · **Agent:** autonomous · **Patterns:** —

**Summary:** Well-formed cell values of up to max_value_size (256 MiB) are reachable through bulk-loaded sstables (CQLSSTableWriter / sstableloader / nodetool import), which bypass max_mutation_size (16 MiB). Every read allocates the whole value on the replica and copies it again into the response: ~0.5 GiB per read; 16-32 concurrent reads reach 8-16 GiB.

What holds the memory: for a well-formed value, Cell.serializer.deserialize → AbstractType.read → ByteArrayAccessor.read allocates byte[l], where l is the value's full length. The rowSize limit equals the row's size, so it never binds. The value is then serialized into the read response and, at the coordinator, into the CQL result message, giving at least one more full copy. The value is not skipped even when the query does not select it: stage 4 observed that `SELECT k` still allocated the whole value, because the CQL column filter treats the column as queried (DeserializationHelper.canSkipValue false).

Why nothing stops it: on the CQL write path a value is limited by max_mutation_size (commitlog_segment_size/2 = 16 MiB, Mutation.validateSize via CommitLog.java:304) and the 16 MiB native frame. Sstables built offline with CQLSSTableWriter / AbstractSSTableSimpleWriter never pass through the commit log or that check; the writer has no max_value_size or guardrail check. They are then loaded with sstableloader (entire-sstable streaming, no deserialization) or nodetool import. On read, the only bound is max_value_size = 256 MiB, and column_value_size guardrails are off by default.

Rough size at defaults: one read of a 256 MiB value costs ~256 MiB on the replica plus ~256 MiB or more for the response and result copies. 16-32 concurrent reads (concurrent_reads = 32) need 8-16 GiB, against a default heap of min(RAM/2, 15.5 GiB).

**Where:** ByteArrayAccessor.java:100-104, AbstractType.java:582-600 (only max_value_size, :594), Cell.java:331-339 (no skip unless canSkipValue), DeserializationHelper.java:109-112, Config.java:310 (max_value_size 256MiB), Config.java:915-916 (column_value_size_* null), DatabaseDescriptor.java:898-899 and CommitLog.java:304 (16 MiB cap only on the commit-log write path), AbstractSSTableSimpleWriter.java:112 (offline writer builds an sstable header with no size check), conf/cassandra.yaml:722 (concurrent_reads: 32).

## OC-583

**Case file:** `rowsize-checkcanread-bytesread--autonomous` · **Agent:** guided · **Patterns:** CP-13, CP-11, CP-7, CP-6

**Summary:** Corrupt sstable value length: each read allocates a byte[] of the encoded length (up to max_value_size, 256 MiB by default) before the per-row limit checks it. Default disk_failure_policy `stop` leaves the node serving, so every read of the bad partition does this again. With 32 concurrent reads that is 32 x 256 MiB = 8 GiB, which is the whole heap on a 16 GiB host. Stage 4 measured 200 MiB per read (G1 humongous pauses at 773M of 1G).

Holder: the cell value array built by `ByteArrayAccessor.read`. `byte[] b = new byte[length]` runs at ByteArrayAccessor.java:102, and only after that does `in.readFully(b)` (:103) reach `TrackedDataInputPlus.checkCanRead` (TrackedDataInputPlus.java:184-187), the per-row limit `limit = rowSize` set at UnfilteredSerializer.java:585-587. The only check that runs before the allocation is the per-value `l > maxValueSize` test (AbstractType.java:594). It is called from Cell.java:339 with `DatabaseDescriptor.getMaxValueSize()`, default 256 MiB (Config.java:310); max_value_size can be set up to 2047 MiB (DatabaseDescriptor.java:944-948).

Why nothing stops it: the row limit is the row's own serialized size. It can only throw EOFException after the array exists. Stage 4 measured exactly this: one byte[] of V + 16 B per corrupt read (104,857,616 B and 209,715,216 B), the same for L = 3 MiB and 6 MiB, with the EOF thrown one line below the allocation. With the default `disk_failure_policy: stop` (conf/cassandra.yaml:471), `DefaultFSErrorHandler.handleCorruptSSTable` stops transports only for `die` and `stop_paranoid` (DefaultFSErrorHandler.java:49-56). The node keeps serving, and each later read of the partition allocates again. No limit covers the readers taken together: each ReadStage thread (concurrent_reads = 32, Config.java:179; conf/cassandra.yaml:722) can hold one such array, and so can each compaction or validation reader of the sstable. Streamed rows also go through the sstable header and the same wrapper and allocation order (CassandraStreamReader.StreamDeserializer, CassandraStreamReader.java:204 onwards), so a peer streaming a corrupt section has the same effect on the receiver.

Size at defaults: 256 MiB per in-flight read of the corrupt value. 32 concurrent reads of a hot partition give about 8 GiB. That is the whole heap at the default sizing of min(1/2 RAM, 15.5 GiB) (conf/cassandra-env.sh:50-66) on a 16 GiB host, and twice the heap on 8 GiB. Stage 4 already showed humongous-allocation GC pauses with the heap at 769-773M of 1024M after three sequential 200 MiB reads. Requires corrupt on-disk or streamed input.

**Where:** ByteArrayAccessor.java:102; TrackedDataInputPlus.java:184; AbstractType.java:594; Cell.java:339; UnfilteredSerializer.java:587; Config.java:179, :310; DefaultFSErrorHandler.java:49-56; conf/cassandra.yaml:471.

## OC-584

**Case file:** `rowsize-checkcanread-bytesread--autonomous` · **Agent:** guided · **Patterns:** CP-12, CP-8, CP-7

**Summary:** One CQL row is built whole on the heap on every read and every compaction. Its limit (rowSize) is just the row's stored size, and nothing caps the total: collection guardrails are off and check only the elements a mutation adds. Appends of about 15 MiB each (under max_mutation_size, 16 MiB) build a row of about 1 GiB in 64 writes. 32 concurrent reads of that row would hold about 32 GiB.

Holder: the Row.Builder BTree of all cells of one row (BTreeRow.Builder, BTreeRow.java:743, :839), filled by `deserializeRowBody` (UnfilteredSerializer.java:564-640). `readComplexColumn` loops over every cell of a collection (`count = in.readUnsignedVInt32()`, :677-683). Each cell value is a separate byte[] of up to max_value_size (Cell.java:339).

Why nothing stops it: the case's limit, `limit = rowSize` (UnfilteredSerializer.java:585-587), is the row's own serialized size as written. It bounds only the bytes consumed from the input for that row, not how large the row may be. Stage 3 and stage 4 agree it caps nothing. A row grows across mutations: each mutation is at most max_mutation_size = commitlog_segment_size/2 = 16 MiB (DatabaseDescriptor.java:898-899; Config.java:397), but list, set and map appends and separate column updates merge into one row in the memtable and in compaction. The collection guardrails check only the elements the current mutation adds (Lists.java:527-540, Maps.java:476-488, with the comment "without considering already existent elements"). They are off by default: `collection_size_*_threshold = null` and `items_per_collection_*_threshold = -1` (Config.java:917-920). The sstable-write check returns at once when both are disabled (SortedTableWriter.java:395-396). `partition_size_*_threshold` is also null (Config.java:910-911). Paging splits a partition by rows or clusterings, never inside a row, so a single row comes back from the sstable whole. Stage 4 saw that even `SELECT k` deserialized the whole value of `v` (results section 4.2, item 6), so a narrow query does not avoid it either.

Size at defaults: 64 map or list appends of about 15 MiB give a row of about 1 GiB. Each read, and each compaction or validation of that partition, builds it whole: 1 GiB of heap per reader. 32 concurrent reads (concurrent_reads = 32, Config.java:179) of the hot row hold about 32 GiB, against a default heap of at most 15.5 GiB (conf/cassandra-env.sh:50-66). Even a few concurrent readers fill a typical 8 GiB heap.

**Where:** UnfilteredSerializer.java:585-587, :677-683; Cell.java:339; BTreeRow.java:839; Lists.java:527-540; Maps.java:476-488; Config.java:179, :397, :910-911, :917-920; DatabaseDescriptor.java:898-899; SortedTableWriter.java:395-396.

## OC-585

**Case file:** `profileload-capacity-beginsampling-capacity--autonomous` · **Agent:** autonomous · **Patterns:** —

**Summary:** Read-sampler entries (READ_ROW_COUNT, READ_TOMBSTONE_COUNT, READ_SSTABLE_COUNT queues and the READS StreamSummary) keep the partition-key ByteBuffer of reads served from the memtable. With the default heap_buffers this is a slice of a 1 MiB on-heap slab region, so each retained sample keeps its whole 1 MiB region alive after the memtable is flushed. Capacity counts entries, not bytes, and after profileload returns the leftover entries stay until the next beginSampling: up to ~1000 regions (~1 GiB) per table at -s 256, ~4 GiB at -s 1024. The ceiling is the distinct regions of flushed memtables (memtable_heap_space = 1/4 heap each). None of it is counted against memtable_heap_space.

What holds the memory: the samplers keep the partition key's ByteBuffer by reference.
- READ_ROW_COUNT and READ_TOMBSTONE_COUNT sample currentKey.getKey() (src/java/org/apache/cassandra/db/ReadCommand.java:545, 611-615).
- READ_SSTABLE_COUNT and the READS frequency sampler sample merged.partitionKey().getKey() or result.partitionKey().getKey() (src/java/org/apache/cassandra/db/SinglePartitionReadCommand.java:914-917, 1055-1056).
- MaxSampler stores the item as-is in new Sample(item, value, 0) (src/java/org/apache/cassandra/metrics/MaxSampler.java:69). FrequencySampler passes it to StreamSummary.offer (src/java/org/apache/cassandra/metrics/FrequencySampler.java:87).

Why that key is a slice of a 1 MiB slab region:
- The merged iterator takes its key from the first input iterator (src/java/org/apache/cassandra/db/rows/UnfilteredRowIterators.java:134, 411).
- Memtables are queried before sstables (SinglePartitionReadCommand.java:718-720).
- The memtable iterator's key is AbstractBTreePartition.this.partitionKey() (src/java/org/apache/cassandra/db/partitions/AbstractBTreePartition.java:198). That is allocator.ensureOnHeap().applyToPartitionKey(key) (src/java/org/apache/cassandra/db/partitions/AtomicBTreePartition.java:202-204).
- For heap_buffers, the shipped default (conf/cassandra.yaml:825; AbstractAllocatorMemtable.java:100-102), SlabPool gives allocateOnHeap = true (src/java/org/apache/cassandra/utils/memory/SlabPool.java:28, 33). That makes ensureOnHeap a NoOp that returns the same key (src/java/org/apache/cassandra/utils/memory/SlabAllocator.java:70; EnsureOnHeap.java:127-130).
- The memtable key itself is cloned into the slab on insert (src/java/org/apache/cassandra/db/memtable/SkipListMemtable.java:115-118). The clone is data.duplicate().position(..).limit(..) of a ByteBuffer.allocate(1 MiB) region (SlabAllocator.java:51, 139, 197-205; keys up to 128 KiB are slabbed, :52).
- So a retained Sample makes its whole 1 MiB region reachable.

Why nothing stops it:
- The capacity counts entries, not bytes (MaxSampler.java:45-47, 74).
- After the memtable flushes, the region drops out of memtable accounting while staying on heap. The next memtable then fills memtable_heap_space again.
- Retention is not bounded in time. finishSampling polls only count+2 entries and leaves the rest of the queue referenced (MaxSampler.java:52-63). FrequencySampler.finishSampling keeps its summary (FrequencySampler.java:67-78). Both last until the next beginSampling on that sampler (MaxSampler.java:45; FrequencySampler.java:60). After a one-off nodetool profileload, that can be indefinitely.
- Admission is easy. Below capacity every positive value is admitted (MaxSampler.java:74), and any read with live rows qualifies for READ_ROW_COUNT.
- profileload with no keyspace samples every table, system tables included, with all 8 samplers by default (tools/nodetool/ProfileLoad.java:59; StorageService.java:6533-6542; SamplingManager getTables via ColumnFamilyStore.all(), ColumnFamilyStore.java:2584-2592). That multiplies the pinned amount per table.

Rough size at defaults (-s 256):
- Per table, up to 3 MaxSampler queues x 256 + StreamSummary 256 = ~1024 retained keys, i.e. up to ~1024 distinct 1 MiB regions (~1 GiB). With -s 1024, up to ~4096.
- The ceiling is the number of regions in flushed memtables, about memtable_heap_space (1/4 heap) per flushed memtable. On an 8 GiB heap that is 2 GiB = 2048 regions. 1024 keys spread at random over 2048 regions touch ~800 regions, ~800 MiB.
- This is on top of the live memtables' own 1/4 heap.

Contrast: stage 4 measured 116 B per entry only because its writes and keys were not memtable-sourced (WRITE_SIZE uses the incoming update's own key, ColumnFamilyStore.java:1481-1482).

## OC-586

**Case file:** `profileload-capacity-beginsampling-capacity--autonomous` · **Agent:** autonomous · **Patterns:** —

**Summary:** The capacity has no server-side maximum on the blocking JMX paths (ColumnFamilyStoreMBean.beginLocalSampling, StorageServiceMBean.samplePartitions). A JMX caller can pass e.g. Integer.MAX_VALUE, and then every positive sample is kept for the whole duration (int ms, up to ~24.8 days). At ~116 B per entry (measured), 10k writes/s for 1 h keeps ~36M entries, ~4.2 GB for WRITE_SIZE alone on one table. The other samplers and tables add to that. The 1024 limit is enforced only in nodetool and in the scheduled path.

Where the limit is enforced:
- nodetool rejects -s > 1024 on the client side (src/java/org/apache/cassandra/tools/nodetool/ProfileLoad.java:79).
- Server side, only startSamplingPartitions checks 0 < capacity <= 1024 (src/java/org/apache/cassandra/service/StorageService.java:6577-6583).

The paths that accept any int:
- ColumnFamilyStore.beginLocalSampling passes the JMX argument straight through (src/java/org/apache/cassandra/db/ColumnFamilyStore.java:2056-2059).
- StorageService.samplePartitions does the same for every table (StorageService.java:6533-6542).
- MaxSampler.beginSampling then builds maximumSize(Math.max(1, capacity)) (src/java/org/apache/cassandra/metrics/MaxSampler.java:45-47), and permitsValue admits whenever queue.size() < capacity (MaxSampler.java:74). With a huge capacity, every sample with value > 0 is added (MaxSampler.java:66-70).
- WRITE_SIZE offers one sample per write with value update.dataSize() > 0 (ColumnFamilyStore.java:1481-1482).
- FrequencySampler builds new StreamSummary(capacity) with the same value (src/java/org/apache/cassandra/metrics/FrequencySampler.java:60). It keeps one counter per distinct key, without bound.
- The duration is an int in ms (ColumnFamilyStore.java:2056), so up to ~24.8 days.

Stage 4 evidence:
- JMX accepted capacity 2,000,000.
- One table's WRITE_SIZE kept all 1,000,000 samples = 116.5 MB of heap, i.e. 116 B per entry.

Rough size:
- 10k writes/s x 3600 s = 36M entries x 116 B = ~4.2 GB for one sampler on one table.
- READ_ROW_COUNT, READ_SSTABLE_COUNT, LOCAL_READ_TIME and the frequency samplers add their own entries.
- samplePartitions with keyspace null multiplies this across all tables (StorageService.java:6533-6542).
- Nothing evicts until finishSampling or the end of the window, and after finish the leftover queue stays referenced (MaxSampler.java:52-63).

## OC-587

**Case file:** `profileload-capacity-beginsampling-capacity--autonomous` · **Agent:** autonomous · **Patterns:** —

**Summary:** LOCAL_READ_TIME entries are full CQL strings from command.toCQLString(). They include the hex-rendered partition key (up to 64 KiB key, ~128 KiB of chars) and every clustering value of the filter (IN lists). The capacity limits only the number of strings, not their size, and the sampler keeps the slowest reads, which tend to be the largest queries. Example: a 500-value IN of 200-byte blob clusterings is ~200 KB per string, so ~50 MB per table at -s 256 and ~200 MB at -s 1024; profiling all tables multiplies that.

What holds the memory:
- When LOCAL_READ_TIME is enabled, every local read builds String cql = command.toCQLString() and samples it with its latency in microseconds (src/java/org/apache/cassandra/db/ReadExecutionController.java:134, 210-211, 236-242).
- The string contains the WHERE clause: the partition key rendered as CQL (src/java/org/apache/cassandra/db/SinglePartitionReadCommand.java:1228) plus clusteringIndexFilter().toCQLString(...) (SinglePartitionReadCommand.java:1230). For a names filter that lists every selected clustering value.
- The topLocalReadQueryTime MaxSampler<String> stores these strings (src/java/org/apache/cassandra/metrics/TableMetrics.java:447).

Why nothing stops it:
- The bound is maximumSize(max(1, capacity)) entries (src/java/org/apache/cassandra/metrics/MaxSampler.java:45-47), with no byte limit.
- The queue keeps the largest values, here the slowest reads (MaxSampler.java:37, 74). Slow reads correlate with long IN lists or large keys, so the retained set is biased toward the biggest strings.
- Retention continues after finishSampling: only count+2 entries are polled (MaxSampler.java:52-63).
- Up to 1000 pending insert tasks in samplerExecutor can each hold one such string, outside the cap (src/java/org/apache/cassandra/metrics/Sampler.java:100-113).

Rough size:
- A blob key renders as hex, 2 chars per byte. A partition key of up to 65535 bytes gives a string of ~128 KiB.
- A clustering IN of 500 blob values x 200 B gives ~200 KB per string. The whole list stays in the string because the single-partition names-filter command keeps all clusterings.
- At -s 256: 256 x 200 KB = ~50 MB per table. At -s 1024: ~200 MB per table.
- nodetool profileload with no table samples all tables with all samplers by default (tools/nodetool/ProfileLoad.java:59; StorageService.java:6533-6542), which multiplies this per table with such reads.

## OC-588

**Case file:** `profileload-capacity-beginsampling-capacity--autonomous` · **Agent:** guided · **Patterns:** CP-1, CP-3, CP-14, CP-7, CP-8

**Summary:** read-path samplers (READS, READ_ROW_COUNT, READ_TOMBSTONE_COUNT, READ_SSTABLE_COUNT) keep the memtable's partition-key ByteBuffer, which under the default memtable_allocation_type heap_buffers is a slice of a 1 MiB on-heap slab region; each counted sample (~116 B) can pin a whole 1 MiB region after the memtable is flushed and outside memtable_heap_space, and the samples stay after finishSampling; at the nodetool default -s 256, up to ~256 MiB per hot table (1 GiB at -s 1024), times the hot tables in an all-tables profileload

Holder: the Sample.value ByteBuffers kept in MaxSampler.queue (MinMaxPriorityQueue) and in FrequencySampler.summary (StreamSummary) of the read-side samplers, plus up to 1000 pending samplerExecutor tasks that reference the same buffers.

Why the limit does not bound it: the capacity counts samples. Stage 4 measured each sample at ~116 B, but on the write path only, where the key is an exact copy (CBUtil.readBoundValue / ByteBufferUtil.read copy the bytes). On the read path the sampled key comes from the memtable. SkipListMemtable clones a partition's key into the memtable allocator. With the default heap_buffers allocator that is a SlabAllocator region: Region.allocate returns data.duplicate().position(off).limit(off+size) of a 1 MiB heap ByteBuffer. AtomicBTreePartition.partitionKey() goes through allocator.ensureOnHeap(), which is EnsureOnHeap.NoOp for on-heap slabs, so the slice is returned as is. A read adds the memtable iterators first, and the merged iterator's partitionKey() is the first iterator's. So for every read that hits a partition still in a memtable, the key handed to addSample is the slab slice. The samplers store it unchanged (new Sample(item, ...), summary.offer(item, ...)), so each retained sample pins its region's whole 1 MiB byte[]. The code already knows keys can be slices: TopPartitionTracker calls key.retainable() (DecoratedKey.retainable copies when ByteBufferUtil.canMinimize) before keeping a key. The samplers do not.

When the memtable flushes, the allocator is discarded and its regions leave the memtable_heap_space accounting (1/4 of the heap by default). The pinned regions stay reachable, outside every budget, while the next memtable fills that budget again (CP-3, CP-8). After the session, MaxSampler.finishSampling only polls count+2 entries and never clears the queue; FrequencySampler.finishSampling keeps summary. The remaining entries (about 256 - 10 - 2 at the defaults, all 256 in the StreamSummary) and their regions stay referenced until the next beginSampling on that sampler and table, which may never come (CP-14).

Rough size at defaults: with -s 256 and -k 10, a hot table whose memtable spans hundreds of 1 MiB regions (a flush at about 1/3 of a 2 GiB memtable space on an 8 GiB heap is roughly 680 regions) can pin about 200-256 distinct regions, i.e. ~200-256 MiB per table. Up to 1 GiB per table at -s 1024 (bounded by the regions that table's memtables used during the window). `nodetool profileload` with no arguments samples every table with every sampler (SamplingManager.getTables(null, null) returns ColumnFamilyStore.all()), so this multiplies by the number of hot tables (CP-7). Counted ~116 B against held ~1 MiB per sample is up to ~9000x (CP-1). The 1000-task samplerExecutor queue (a count limit, not bytes) can transiently pin up to ~1000 more regions.

**Where:** conf/cassandra.yaml:825 (memtable_allocation_type: heap_buffers); db/memtable/AbstractAllocatorMemtable.java:100-102 (heap_buffers -> SlabPool on heap); utils/memory/SlabAllocator.java:51 (REGION_SIZE 1 MiB), :52 and :92 (only clones > 128 KiB skip the region; keys are <= 64 KiB), :70 (NoOp ensureOnHeap when on-heap only), :139 (ByteBuffer.allocate(REGION_SIZE)), :197-205 (Region.allocate returns a duplicate slice); db/memtable/SkipListMemtable.java:115-116 (cloneKey = cloner.clone(update.partitionKey())); utils/memory/ByteBufferCloner.java:44-47; db/partitions/AtomicBTreePartition.java:202-205; utils/memory/EnsureOnHeap.java:127-130 (NoOp returns the key); db/SinglePartitionReadCommand.java:718-731 (memtable iterators added first), :913-917 (merged.partitionKey() sampled into READS and READ_SSTABLE_COUNT), :959-970 and :1054-1056 (timestamp-order path, result built from the memtable iterator first); db/ReadCommand.java:545, :612, :615 (READ_ROW_COUNT and READ_TOMBSTONE_COUNT sample currentKey = iter.partitionKey()), :986-989; db/rows/UnfilteredRowIterators.java:411 (merged key = iterators.get(0).partitionKey()); metrics/MaxSampler.java:52-63 (queue not cleared), :69 (stores item as is); metrics/FrequencySampler.java:59-61, :81-87 (summary kept; item stored as is); metrics/Sampler.java:100-113 (1000-task executor queue); metrics/TopPartitionTracker.java:240 and db/DecoratedKey.java:202-207 (the retainable() copy the samplers skip); metrics/SamplingManager.java:80-84 (all tables).

## OC-589

**Case file:** `profileload-capacity-beginsampling-capacity--autonomous` · **Agent:** guided · **Patterns:** CP-16, CP-10, CP-6, CP-7

**Summary:** the JMX operations beginLocalSampling / samplePartitions accept any int capacity (the 1024 maximum is checked only in nodetool and startSamplingPartitions); MaxSampler adds one Sample per positive sampled operation with no per-key dedupe, so above the cap the only stop is the heap; stage 4 measured 116.5 MB for 1,000,000 writes with C = 2,000,000 accepted over JMX, about 4 GB per hour at 10k writes/s per sampler and table, for a duration of up to ~24.8 days

Holder: the MaxSampler queue (Sample, key HeapByteBuffer, key byte[], queue slot, about 116 B per entry as measured in stage 4) and, for the frequency samplers, StreamSummary(capacity) with one counter per distinct key.

Why nothing stops it: the capacity goes straight into MinMaxPriorityQueue.maximumSize(Math.max(1, capacity)) and into new StreamSummary<>(capacity). Only the scheduled path (StorageService.startSamplingPartitions: 0 < capacity <= 1024) and nodetool (ProfileLoad: capacity <= 1024) check an upper bound. ColumnFamilyStoreMBean.beginLocalSampling (ColumnFamilyStore.beginLocalSampling) and StorageService.samplePartitions pass any int through (CP-16, CP-10). The stage-4 cluster tier showed this: JMX accepted C = 2,000,000, and after 1,000,000 writes 1,000,000 live Sampler$Sample objects held 116.5 MB, released only when the queue was replaced.

The container does not dedupe by key, so its growth follows the sampled-operation count, not the key count. permitsValue admits every positive value while queue.size() < capacity, so with a huge capacity every write (WRITE_SIZE), every read with rows or tombstones, and every memtable or sstable read is kept. Nothing refuses short of the JVM's OutOfMemoryError (CP-6). The duration is an int in ms (up to ~24.8 days), and a session whose duration expires without finishSampling keeps its queue. samplePartitions with no keyspace starts this on every table for each named sampler (CP-7). The JMX defaults are LOCAL_JMX=yes with no auth on 127.0.0.1:7199, so a local tool or script can start it.

Rough size at defaults: about 116 B per write-path sample (measured), so 10k writes/s gives ~1.2 MB/s, about 4 GB/hour for one WRITE_SIZE sampler on one table. That is enough to fill an auto-sized heap (at most 8 GB) in about 2 hours, sooner with several tables or samplers. On read samplers each entry can also pin a 1 MiB slab region (the heap_buffers candidate above), so the bound is far lower.

**Where:** metrics/MaxSampler.java:40-49 (maximumSize(Math.max(1, capacity)), no upper bound), :66-75 (insert and permitsValue; one new Sample per admitted value); metrics/FrequencySampler.java:55-61 (new StreamSummary<>(capacity)); db/ColumnFamilyStore.java:2055-2059 (beginLocalSampling, no check); db/ColumnFamilyStoreMBean.java:302; service/StorageService.java:6533-6542 (samplePartitions, no check) vs :6577-6583 (the only server-side 1024 check, scheduled path); tools/nodetool/ProfileLoad.java:76-79 (client-side 1024 check); metrics/SamplingManager.java:80-84 (null keyspace = all tables); stage-4 results section 4.1 cluster table (C = 2,000,000: 1,000,000 samples, 116.5 MB).

## OC-590

**Case file:** `profileload-capacity-beginsampling-capacity--autonomous` · **Agent:** guided · **Patterns:** CP-2, CP-12, CP-14, CP-5

**Summary:** LOCAL_READ_TIME MaxSampler keeps the full CQL string of each of the slowest reads (capacity counts queries, not bytes) and the string is rendered on the request thread for every read while sampling is on; a read with a large clustering IN list (the IN guardrail ships off) renders to MBs, and slow reads tend to be the large ones; e.g. a 10,000-value IN list of 100-byte blobs is ~2 MB per string, ~512 MB per table at the default -s 256 (kept after finishSampling), with up to 1000 queued tasks holding more

Holder: the String values of the LOCAL_READ_TIME MaxSampler queue, and the strings captured by the pending samplerExecutor tasks.

Why the limit does not bound it: while topLocalReadQueryTime is enabled, ReadExecutionController records createdAtNanos for every local read and, on close, calls command.toCQLString() and addSample(cql, timeMicros). The string is the whole WHERE clause: the partition key rendered as a CQL literal (DecoratedKey.toCQLString, about 2 characters per byte for blobs) and every clustering of a names filter (ClusteringIndexNamesFilter.toCQLString appends each clustering of the IN list), plus the row filter. The sampler capacity counts queries (CP-2), and the sampler is ranked by elapsed time, so it keeps the slowest reads, which are typically those with the biggest IN lists. Nothing bounds the string size: in_select_cartesian_product_warn/fail_threshold ship as -1, so only the native frame (16 MiB) limits the request. Each string is built whole in memory, with StringBuilder growth copies (CP-12). The samplerExecutor queue limit is 1000 tasks, not bytes, and each task captures its string. As in the other candidates, MaxSampler.finishSampling leaves capacity - count - 2 strings in the queue until the next session on that table (CP-14). The same command also runs on every replica that serves the read.

Rough size at defaults: a single-partition read with IN (10,000 x 100-byte blob clusterings) is ~1 MB on the wire and renders to ~2 MB of characters. The 256 slowest such reads kept per table is ~512 MB (2 GB at -s 1024). The 1000-task queue could transiently hold up to ~2 GB more if the single sampler thread falls behind. An all-tables profileload repeats this per table.

**Where:** db/ReadExecutionController.java:134 (createdAtNanos only when topLocalReadQueryTime.isEnabled()), :210-211, :236-243 (toCQLString per read, addSample); db/SinglePartitionReadCommand.java:1226-1236 (appendCQLWhereClause: key and filter); db/DecoratedKey.java:169-188; db/filter/ClusteringIndexNamesFilter.java:166-198 (renders every clustering of the IN list); metrics/TableMetrics.java (topLocalReadQueryTime = new MaxSampler<String>, value kept as is); metrics/MaxSampler.java:52-63, :66-75; metrics/Sampler.java:100-113 (withQueueLimit(1000)); conf/cassandra.yaml:2104-2105 (IN guardrail -1), :1044 (16 MiB frame).

## Extension batch 1 of 2026-11-24: deferred stage 5, filed 2026-11-25

Stage 5 for the 13 case files of the extension set's batch 1 of 2026-11-24 whose stage 4 finished in the deferred run of 2026-11-24/25 (filed 2026-11-25): 72 `max_log_size-onreleased-bytesinstorefiles--autonomous`, 96 `codec_cache_maximum_weight-defaultCacheBuilder-cache_weight--autonomous`, 100 `commitlog_max_outstanding_replay_count-handlemutation-futures_size--autonomous`, 114 `maxSSTableSizeInMiB-withMaxSSTableSizeInMiB-size--autonomous`, 115 `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous`, 117 `maxSSTableSizeInMiB-SSTableSimpleWriter-maxSSTableSizeInBytes--autonomous`, 119 `dob_doubling_threshold_mb-calculatenewsize-capacity--autonomous`, 120 `max_buffer_size-roundbuffersize-size--autonomous`, 124 `frameencoder_payload_max_size-payload-max_size--autonomous`, 127 `parent_repair_status_cache_size-ActiveRepairService-repairStatusByCmd--autonomous`, 132 `max_framed_payload_size-flusher-normal_chunk_size--autonomous`, 133 `native-write-buffer-water-mark-initializechannel-pendingoutboundbytes--autonomous`, 134 `default_max_capacity-protocolversiontracker-capacity--autonomous`. One autonomous and one guided agent per case (guided agents used CP-1..CP-16; both read the amended case file and the stage-4 results outside the repo, now filed). 46 candidates, `OC-591`–`OC-636` (autonomous 23, guided 23), all open. Agents that found the same holder are filed as written; phase 2 may mark duplicates.

### Reads with no candidate (deferred batch)

**Case file:** `codec_cache_maximum_weight-defaultCacheBuilder-cache_weight--autonomous` (order 96) · **Agent:** autonomous · **Candidates:** 0

Case file: codec_cache_maximum_weight-defaultCacheBuilder-cache_weight--autonomous
Candidates: 0



 — none found. I read the amended case (~/writeup-ext/out/o96/case-amended.md, skipping nothing because it has no Recheck or §8a sections), the stage-4 results, and the cited code in ~/cassandra-5.0.9.

Why there is no candidate at the shipped defaults:

(1) The only server path into the cache is unreachable at defaults. Outside the client-side offline CQLSSTableWriter.java:150, the static JavaDriverUtils.codecRegistry (JavaDriverUtils.java:37,62) is filled only through UDFDataType's constructor (UDFDataType.java:72). That constructor runs from UDFunction and UDAggregate (UDAggregate.java:65-67). CREATE FUNCTION calls UDFunction.assertUdfsEnabled first (CreateFunctionStatement.java:~90; UDFunction.java:429-430). A UDA needs a UDF as its state function (CreateAggregateStatement.java:~123-130,187). The default is user_defined_functions_enabled: false (conf/cassandra.yaml:1760, Config.java:588). UDFContextImpl.java:90,114 only parses types and does no cache lookup.

(2) With UDFs turned on, the cache is still not the dominant holder. While a function exists, its UDFDataType.typeCodec keeps the codec reachable, together with the schema's AbstractType, the system_schema rows and the compiled class. So the live heap is set by the schema the user created, not by the cache. Stage 4 saw the same thing: the heap was identical within 0.06 MB at cap 100 and cap 1000.

(3) Only the remainder after DROP FUNCTION is the cache's own: at most about 1000 weighted entries plus 440 zero-weight entries (CodecRegistry.java:297-353,396-401). The bytes per entry are about 242 + 4·M, where M is the tuple width; the ImmutableList is built at TupleType.java:43. M is bounded by the size of the DDL statement, about 4 bytes of CQL per field. So the remainder is roughly 1000 × the size of the argument-type text. Stage 4 measured 0.24 MB for narrow types and about 8 MB at M=2000. Reaching about 1 GB would take about 1000 CREATE FUNCTION statements, each with an argument type of about 1 MB. That needs UDFs enabled, CREATE FUNCTION permission, and a schema at least that large to build first. It is not a reachable workload at defaults, and there is no unbounded growth: the count is capped at 1000 weighted entries, which another limit already bounds.

### Agent notes outside the candidate rows (checked, not candidates)

**Case file:** `max_log_size-onreleased-bytesinstorefiles--autonomous` (order 72) · **Agent:** autonomous

Case file: max_log_size-onreleased-bytesinstorefiles--autonomous (order 72; read from ~/writeup-ext/out/o72/case-amended.md plus results.md). Candidates: 2. The constraint itself is disk-only: DeletingArchiver holds only a ConcurrentLinkedQueue<File> of paths, and the stage-4 drift makes it over-delete, which loses log data but costs no memory. The ExternalArchiver retry DelayQueue holds one entry per rolled file, with at most 10 retries (ExternalArchiver.java:61,100-103), so it is negligible. Both clues are in the binlog's in-memory side, which sits on the same path (case A4).

**Case file:** `commitlog_max_outstanding_replay_count-handlemutation-futures_size--autonomous` (order 100) · **Agent:** guided

Checked and not candidates:
(a) The C+1 overshoot that stage 4 measured: one extra entry while the polled task waits; one item, capped.
(b) CommitLogReader's reused byte[] (CommitLogReader.java:365-366): grows to 1.2 x the largest entry, at most about 19 MiB, and is freed after replay.
(c) CP-3/CP-4: replay applies with isDroppable=false and isDeferrable=false (Keyspace.apply, Keyspace.java:505-510), so the MV-lock retry stays on the same thread and the future completes only after the apply. The charge is not released early.
(d) CP-10: recoverPath goes through the same handleMutation; entries before the replay position never reach the queue.
(e) CP-13: sizes come from the segment and are checksum-checked first; abusing them needs corrupt input.
(f) CP-16: the property is unchecked (getInt), but raising it is an explicit operator choice, and the 64 MiB bytes cap still applies.

Stage 4 confirmed the cap ('caps', about 1 KB per entry, about 1 MB at the default 1024), so the count cap itself is not an OOM clue at defaults.

Inputs read: ~/writeup-ext/out/o100/case-amended.md, ~/writeup-ext/out/o100/results.md, the source in ~/cassandra-5.0.9. Nothing was edited.

**Case file:** `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous` (order 115) · **Agent:** guided

Guided stage-5 read of order 115 (default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous). Inputs: ~/writeup-ext/out/o115/case-amended.md and results.md; source ~/cassandra-5.0.9. Nothing edited. Stage 4: unit tier Confirmed caps, cluster tier Not confirmed (no matching row), weak true positive. Stage 4 ran only 60,000-byte values (in-memory size about equal to serialized size), so heap was about 2xB + 6 MiB. W2, the small-cell workload, was optional and not run, so the counted-vs-held gap was never measured. 4 candidates:





Checked but not written as candidates: SAI building in the client JVM (buildIndexes). segment_write_buffer_size defaults to 1024 MiB in client mode (StorageAttachedIndexOptions.java:26, V1OnDiskFormat.java:126-128), which on its own equals the 1 GiB heap the javadoc recommends. But each segment ends with its SSTable, so it is bounded by one buffer's worth of indexed data, and I could not give a reliable size. Opened SSTableReaders handed to the listener when openSSTableOnProduced is set depend on the caller releasing them. An overshoot by one row, or a single row larger than the cap, is a single item and not a candidate.

**Case file:** `maxSSTableSizeInMiB-SSTableSimpleWriter-maxSSTableSizeInBytes--autonomous` (order 117) · **Agent:** guided

Case: maxSSTableSizeInMiB-SSTableSimpleWriter-maxSSTableSizeInBytes--autonomous (order 117). Inputs read: /users/jason92/writeup-ext/out/o117/case-amended.md, /users/jason92/writeup-ext/out/o117/results.md. Source checked in ~/cassandra-5.0.9. Nothing was edited. The constraint itself caps disk only: per-SSTable Data.db, confirmed on both tiers. It lives in the client-side offline writer, so any OOM it allows happens in the bulk-writer JVM (for example a Spark or bulk-load program), not on a node. Two candidates:





Checked and not candidates:
- SSTable readers opened on produce are handed to the listener, not kept by the writer (AbstractSSTableSimpleWriter.java:89-108).
- Bloom filter and index summary sized from keyCount 0 (AbstractSSTableSimpleWriter.java:117-125): this gives no clear memory growth.
- No node-side path reads this value.

**Case file:** `max_buffer_size-roundbuffersize-size--autonomous` (order 120) · **Agent:** autonomous

Case file: max_buffer_size-roundbuffersize-size--autonomous (order 120). Candidates: 2. Stage 4 confirmed that the constant caps the buffer of each reader at 64 KiB, but nothing caps how many readers are open at once. The pool also stops pooling at file_cache_size and then calls allocateDirect with no limit, so the only stop is the JVM's own "Direct buffer memory" error.

**Case file:** `max_buffer_size-roundbuffersize-size--autonomous` (order 120) · **Agent:** guided

Read the case file ~/writeup-ext/out/o120/case-amended.md (max_buffer_size-roundbuffersize-size--autonomous) and its results.md (stage 4: true positive, per-reader cap confirmed, total = K x cap). Checked all 16 patterns against ~/cassandra-5.0.9. Edited nothing. There are 2 candidates:

**Case file:** `frameencoder_payload_max_size-payload-max_size--autonomous` (order 124) · **Agent:** autonomous

Case file: frameencoder_payload_max_size-payload-max_size--autonomous (order 124; inputs ~/writeup-ext/out/o124/case-amended.md and results.md; code checked in ~/cassandra-5.0.9; nothing edited). Candidates: 2

**Case file:** `max_framed_payload_size-flusher-normal_chunk_size--autonomous` (order 132) · **Agent:** autonomous

Case file: max_framed_payload_size-flusher-normal_chunk_size--autonomous (order 132; read ~/writeup-ext/out/o132/case-amended.md + results.md; citations checked in ~/cassandra-5.0.9; nothing edited)
Candidates: 2

**Case file:** `default_max_capacity-protocolversiontracker-capacity--autonomous` (order 134) · **Agent:** autonomous

Case file: default_max_capacity-protocolversiontracker-capacity--autonomous (o134; I read case-amended.md and results.md and skipped nothing, since the case has no Recheck or §8a section). I checked the code in ~/cassandra-5.0.9 and edited nothing.

The tracker itself is not a candidate. ProtocolVersionTracker.java:36,51 caps each cache at 100 entries, so at most 400 can be reached, about 45 KB, and stage 4 confirmed the cap at both tiers. Before Caffeine catches up the cache can briefly hold about 16k entries, roughly 2.5 MB, and that window levels off. The getAll() copies at :61-79 are bounded by the same cap. Two candidates come from the handshake path the case cites (A3 step 1, InitialConnectionHandler).

Candidates: 2

## OC-591

**Case file:** `max_log_size-onreleased-bytesinstorefiles--autonomous` (order 72) · **Agent:** autonomous · **Patterns:** —

**Summary:** Full query log BinLog in-memory record queue (FullQueryLogger.Query/Batch records, each carrying a re-encoded copy of the QueryOptions with all bound values in a pooled DIRECT Netty buffer)

Each FQL record copies the whole QueryOptions, bound values included, into CBUtil.allocator, which is PooledByteBufAllocator(true), i.e. direct memory (FullQueryLogger.java:477-505; CBUtil.java:60). The queue is capped by max_queue_weight, a fixed 256 MiB default (BinLogOptions.java:49) that is not scaled to MaxDirectMemorySize. cassandra-env.sh sets that to 1/4 of RAM (heap is 1/2 of RAM). Three holders lie outside the cap. (1) WeightedQueue.take() and drainTo()->poll() release the weight as soon as a record leaves the queue (WeightedQueue.java take, poll, drainTo; BinLog.java:254-256). The binlog thread then holds up to 16 records while appender.writeDocument runs (BinLog.java:258,241), and the queue refills to another 256 MiB in that time. With records near the 16 MiB max message size (max_mutation_size = commitlog_segment_size/2, DatabaseDescriptor.java:899,3237-3244), that is about 16 x 16 MiB = 256 MiB extra. (2) With block=true (the default, BinLogOptions.java:43), every request thread builds its record, and so allocates the direct copy, before put() waits for permits (FullQueryLogger.java:318-319; BinLog.java:213-227,300-305). Up to native_transport_max_threads=128 blocked producers each hold a copy outside the weight, bounded only by the in-flight request limit (heap/10, DatabaseDescriptor.java:651). That is about 410 MiB on a 4 GiB heap, on top of the original request buffers. (3) WeightedQueue lets one record exceed the weight (Math.min(maxWeight, weight), WeightedQueue.java:288-289). Rough size at defaults: on an 8 GiB-RAM node (direct 2 GiB, heap 4 GiB), FQL can pin about 256 + 256 + about 400 MiB, i.e. about 0.9 GiB of direct memory. The same direct budget also holds file_cache_size (min(512 MiB, heap/4), DatabaseDescriptor.java:577), networking_cache_size (up to 128 MiB, :574) and the in-flight CQL frames themselves. Workload: enable FQL with its default options, then send a high rate of large-bound-value prepared writes or batches (up to about 16 MiB each) from many clients while the binlog writer is slowed by a slow disk or mmap faults on the pre-sized 80-144 MiB segments seen in stage 4. On nodes with 8 GiB of RAM or less this can exhaust direct memory.

## OC-592

**Case file:** `max_log_size-onreleased-bytesinstorefiles--autonomous` (order 72) · **Agent:** autonomous · **Patterns:** —

**Summary:** Audit log BinLog in-memory queue (BinAuditLogger.Message holding the full audit log String on heap)

When audit logging is enabled, each audited request builds a Message(auditLogEntry.getLogString()) on the request thread (BinAuditLogger.java:94). The message includes the full CQL text, so a non-prepared statement with large inline literals produces a string of up to the max message size, about 16 MiB. The heap queue is capped by the same fixed max_queue_weight of 256 MiB (AuditLogOptions inherits BinLogOptions.java:49; weight = EMPTY_SIZE + sizeOf(message), BinAuditLogger.java:136-139). The same bypasses apply as in the FQL candidate: weight is released on take/drainTo, so up to 16 records are held outside the cap during writeDocument (BinLog.java:254-258); with block=true, blocked producers hold their built strings before put() (BinLog.java:213-227,300-305); and one record may be overweight (WeightedQueue.java:288-289). Rough size at defaults: about 256 MiB queued, plus about 256 MiB drained, plus blocked-producer strings up to the in-flight limit (heap/10). That is about 0.6-0.9 GiB of heap on a 2-4 GiB default heap (half of a 4-8 GiB RAM node). If FQL is also enabled, it runs as a second independent BinLog with its own 256 MiB direct-memory queue (paths must differ, BinLog.java:434-438). Workload: audit logging enabled, many clients sending large unprepared statements while the binlog writer falls behind.

## OC-593

**Case file:** `max_log_size-onreleased-bytesinstorefiles--autonomous` (order 72) · **Agent:** guided · **Patterns:** CP-8, CP-3, CP-11

**Summary:** In-memory record queues of the binary logs (full query log and audit log): BinLog.sampleQueue, a WeightedQueue sized by max_queue_weight, plus the records held outside its count

The case's own constraint, max_log_size, caps disk only. The DeletingArchiver holds only a queue of file paths (DeletingArchiver.java:36), and stage 4 measured over-deletion, not growth. The memory clue is in the queue in front of the log, which A4 of the case names. (1) max_queue_weight is a fixed 256 MiB per BinLog (BinLogOptions.java:49; cassandra.yaml:1906 and :1921). It does not scale with heap or direct memory. The full query log and the audit log each have their own BinLog and queue (BinAuditLogger.java:45-48; FullQueryLogger.java:110-117), so with both on the total is 512 MiB. A full-query-log record charges EMPTY_SIZE + the query String + queryOptionsBuffer.capacity() (FullQueryLogger.java:366-369, :554-559). queryOptionsBuffer holds the re-encoded QueryOptions, including all bound values, and it comes from CBUtil.allocator = PooledByteBufAllocator(true), which is direct memory (FullQueryLogger.java:481-482; CBUtil.java:60). So most of the full-query-log queue's 256 MiB is direct memory. cassandra-env.sh sets MaxDirectMemorySize to RAM/4: 512 MiB on a 2 GiB host (the queue is 50% of it) and 1 GiB on a 4 GiB host (25%). The native transport pool and the chunk cache draw on the same direct budget. Audit records are heap Strings (BinAuditLogger.java:94, :136-138), up to 256 MiB more of heap. The queue fills whenever the single 'Binary Log thread' (BinLog.java:91, :246-271) writes more slowly than requests arrive: a slow or stalled disk, or Chronicle mmap page faults. The default is block=true, so producers then block. (2) Memory the weight never counts: the weight is released at take()/poll() (WeightedQueue.java:101-103, :160-163), but the writer drains up to 16 records (BinLog.java:254-256) and frees them only after writeDocument finishes (BinLog.java:241, :264-268). In blocking mode every producer builds its record first, allocating the direct options buffer, and only then loops in put() with 1-second offers until it succeeds (BinLog.java:213-227, :300-305). So each of up to native_transport_max_threads = 128 request threads (Config.java:283) holds one uncounted copy of its request's values, on top of the request itself. The global in-flight request limit (maxMemory/10, DatabaseDescriptor.java:651) caps those copies at about heap/10 more. In addition, WeightedQueue admits one item over the weight (WeightedQueue.java:288-289). Rough size at defaults with the full query log on, blocking, and a slow writer: about 256 MiB of direct memory in the queue, plus up to about heap/10 of uncounted copies, plus 16 records being written. With audit logging also on: about 256 MiB more of heap. All of this comes from fixed defaults, against a direct budget of RAM/4.

## OC-594

**Case file:** `codec_cache_maximum_weight-defaultCacheBuilder-cache_weight--autonomous` (order 96) · **Agent:** guided · **Patterns:** CP-2, CP-1, CP-14

**Summary:** Static driver codec cache JavaDriverUtils.codecRegistry (CodecRegistry.cache, Guava LoadingCache, maximumWeight(1000) at CodecRegistry.java:400; JavaDriverUtils.java:37). It holds driver TupleType/UserType codecs for UDF/UDA argument, return and state types (UDFDataType.java:72, via UDFunction.java:219-220 and UDAggregate.java:66-68).

The weigher (CodecRegistry.java:297-353) gives every flat tuple, UDT or vector of primitives weight 1, whatever its width. So the 1000-unit cap really counts entries, not bytes. Stage 4 measured 242 + 4.0*M bytes per entry in the unit tier: 0.24 / 4.24 / 40.24 MB at weight 1000 for M = 1 / 1000 / 10000, a 166.6x spread. On the node, exactly 1000 wide tuple codecs stayed after DROP FUNCTION, with +8.3 MiB of [Object; arrays at M=2000. The entries live in a JVM-lifetime static registry and outlive their use. CreateFunctionStatement.apply (CreateFunctionStatement.java:116-123) calls UDFunction.create, and so UDFDataType.wrap and codecFor, before the Java compile and before the 'already exists' check. A CREATE FUNCTION that fails to compile, or names a duplicate, still inserts a cache entry that nothing in the schema refers to. A client with CREATE FUNCTION permission can therefore fill all 1000 slots with wide types and leave no schema behind. Nothing bounds the width of one entry except the native message size (16 MiB frame default; 'int, ' is about 5 B per element, so about 3M elements and about 13 MB per driver TupleType). Rough size: M=100k gives about 0.4 GB; near the message limit, 1000 failed statements give about 13 GB of heap held until restart. UDT field names re-parsed by DataTypeClassNameParser give a similar result. The only stops are eviction past 1000 entries and the heap limit. Caveat: this needs user_defined_functions_enabled: true (cassandra.yaml:1760; the default is false), plus DDL permission (anyone, with the default AllowAllAuthenticator). Not a candidate: the 440 zero-weight shallow-collection entries (bounded, about 0.16 MB measured). Also not a candidate: the transient abstractType.toString() in JavaDriverUtils.driverType. It is about 8x the type text, roughly 130 MB at the message limit, but DefaultSchemaUpdateHandler.apply is synchronized (DefaultSchemaUpdateHandler.java:228), so only one exists at a time.

## OC-595

**Case file:** `commitlog_max_outstanding_replay_count-handlemutation-futures_size--autonomous` (order 100) · **Agent:** autonomous · **Patterns:** —

**Summary:** Startup commit-log replay queue (CommitLogReplayer.futures plus the MutationStage tasks that keep each deserialized Mutation reachable until it runs)

Two limits bound the replay backlog: the count cap (1024 entries, which this case is about) and the bytes cap, cassandra.commitlog_max_outstanding_replay_bytes (default 64 MiB, CassandraRelevantProperties.java:114-115). The bytes cap counts SERIALIZED bytes (pendingMutationBytes += size, CommitLogReplayer.java:517; while-check at :525-527). Heap use is set by the deserialized objects, and every cell value is copied into its own new byte[] wrapped in a HeapByteBuffer (Cell.java:339 -> ByteBufferAccessor.java:100-103 -> ByteBufferUtil.java:444-451). On top of that come a BufferCell object per cell, row and clustering objects, and BTree arrays. Each entry stays reachable until its task runs (anonymous WrappedRunnable in Stage.MUTATION, CommitLogReplayer.java:290-331). For mutations averaging 64 KiB or more (64 MiB / 1024), the bytes cap binds before the count. In-flight heap is then about 64 MiB x (heap/serialized ratio), and nothing bounds that ratio. Stage 4 measured about 9x (1037 B heap per ~112 B mutation with one 64-byte value), the shape that expands least. For mutations made of many tiny cells, rough estimates (my arithmetic, not measured): wide partitions of small rows, boolean/tinyint columns, or set/map elements with small keys serialize to about 2-7 B per cell but take about 110-130 B on the heap (cell, ByteBuffer, byte[], CellPath), so roughly 20-40x. That makes about 1.3-2.5 GiB of live replay backlog at the default caps. Such mutations are reachable: ordinary client writes such as single-partition batches or large collections, up to max_mutation_size = 16 MiB (commitlog_segment_size 32MiB / 2, DatabaseDescriptor.java:898-899). The backlog builds whenever the MutationStage (concurrent_writes 32) applies more slowly than the single reader thread reads. One natural cause: replayed writes fill the heap memtables (memtable_allocation_type: heap_buffers, memtable_heap_space defaulting to 1/4 heap), and writers then block until flush. The default heap is half of RAM (cassandra-env.sh:58-67), e.g. 4 GiB on an 8 GiB node. A ~2 GiB replay backlog plus about 1 GiB of memtables plus the reader buffer (up to 1.2 x 16 MiB, CommitLogReader.java:365-366) can then exhaust the heap during startup replay. Neither cap stops this, because neither counts heap bytes.

## OC-596

**Case file:** `commitlog_max_outstanding_replay_count-handlemutation-futures_size--autonomous` (order 100) · **Agent:** guided · **Patterns:** CP-1, CP-2, CP-8, CP-5

**Summary:** Startup commit-log replay queue: the deserialized Mutations pinned by CommitLogReplayer.futures (ArrayDeque, CommitLogReplayer.java:82,106) and their not-yet-run MutationInitiator$1 tasks in the Stage.MUTATION queue (CommitLogReplayer.java:290-331; the Mutation stays reachable until its task runs)

The two replay gates are in one loop at CommitLogReplayer.java:525-527: futures.size() > 1024 (cassandra.commitlog_max_outstanding_replay_count, CassandraRelevantProperties.java:115) OR pendingMutationBytes > 64 MiB (CommitLogReplayer.java:75). pendingMutationBytes counts serialized size (:517). The count cap binds only while the average serialized mutation is under 64 MiB / 1024 = 64 KiB. Above that, only the serialized-bytes cap applies, and one mutation can be up to max_mutation_size = commitlog_segment_size/2 = 16 MiB (DatabaseDescriptor.java:898-899). CommitLogReader.java:429-433 deserializes each entry into a fresh Mutation that copies the values out of the reused buffer. Stage 4 measured about 1037 B of live heap per in-flight entry for about 112 B serialized, roughly 9x. Workload: mutations of about 64 KiB serialized built from many tiny rows or cells (a multi-row single-partition batch, a large collection). At defaults the queue can then pin about 1024 x 64 KiB x 9-15 = 0.6-1 GB of heap. The 15x upper end comes from the pattern file's B8 example. The condition is a replay consumer slower than the reader, for example MutationStage threads blocked in memtable allocation while the flush goes to a slow disk; stage 4 showed the queue filling exactly to its cap under a slow stage. This heap is shared with memtable_heap_space (default 1/4 of heap) on the same heap: with a 4 GB heap, 1 GB of memtable plus 0.6-1 GB of queue is 40-50% of the heap before caches and other startup state. Nothing refuses work at either cap; the reader just blocks (back-pressure), so the heap held is bounded only by 64 MiB x the per-mutation inflation. Overlap: this is probably the same mechanism as the sibling bytes-cap case (commitlog_max_outstanding_replay_bytes; the pattern file's phase-2 B8, 'replay bound counts serialized bytes'). If that candidate exists, write it once naming both stems. This case adds that the count cap's protection ends at 64 KiB per mutation.

## OC-597

**Case file:** `maxSSTableSizeInMiB-withMaxSSTableSizeInMiB-size--autonomous` (order 114) · **Agent:** autonomous · **Patterns:** —

**Summary:** Unsorted CQLSSTableWriter row buffer (SSTableSimpleUnsortedWriter.Buffer, a TreeMap<DecoratedKey, PartitionUpdate.Builder>) at the default 128 MiB limit, with about two full buffers live at once

The flush check (SSTableSimpleUnsortedWriter.java:110) compares currentSize, which counts only serialized bytes: the empty-PU header per new key (:89) and the serialized row (:103). It does not count the in-heap footprint (DecoratedKey/Token/ByteBuffer, TreeMap entry, PartitionUpdate.Builder with its BTree.Builder and MutableDeletionInfo, BTreeRow, Clustering, BufferCell, LivenessInfo). Two full buffers stay live: the producer offers a full buffer into a zero-capacity SynchronousQueue (:68, :158, :163-178) while the DiskWriter is still writing the previous one, and the DiskWriter's local `b` (:216) can keep the last written buffer reachable while it blocks in take(). Stage 4 measured heap of about 2.8 x L for 1 KiB values (1.42 heap bytes per serialized byte, two buffers), so about 360 MiB at the 128 MiB default (CQLSSTableWriter.java:395, :677-680). From the same measurement, the fixed per-partition-plus-row heap overhead is about 470 B (1.42 x 1062 - 1040). For narrow rows (bigint key, small int/text value; about 40-60 serialized bytes counted), the heap-to-counted ratio is therefore about 8-12x. At the default 128 MiB, two buffers come to about 2-3 GiB of live heap, more than the 1 GiB heap the javadoc calls reasonable for the default (CQLSSTableWriter.java:549-558). The code comment at SSTableSimpleUnsortedWriter.java:98-102 admits the count is not what memory holds. This is the default (unsorted) mode, with no setting changed and an ordinary narrow-table bulk load.

## OC-598

**Case file:** `maxSSTableSizeInMiB-withMaxSSTableSizeInMiB-size--autonomous` (order 114) · **Agent:** autonomous · **Patterns:** —

**Summary:** Unsorted writer buffer under partition deletes and range tombstones (the delete-only bypass), unbounded

DeleteStatement.addUpdateForKey sends partition deletions (DeleteStatement.java:72) and range-of-rows / slice deletions (:84, :123) to PartitionUpdate.Builder.addPartitionDeletion (PartitionUpdate.java:936) and add(RangeTombstone) (:941). The writer overrides only add(Row) (SSTableSimpleUnsortedWriter.java:123-131), so these paths never call countRow or maybeSync. A new key adds only the empty-PU header (26 B measured) to currentSize (:89), and nothing ever triggers sync(). The whole delete stream stays in one in-heap buffer until close(). Stage 4 confirmed this: 262,144 partition deletes at L = 1 MiB gave an operand of 6.5 x L, syncs = 0 and one file. Heap per deleted partition (DecoratedKey + token + key buffer + TreeMap entry + Builder + MutableDeletionInfo + BTree.Builder) is roughly 400-500 B, so a bulk delete of 10M keys holds about 4-5 GiB, whatever L is. Range tombstones on one key are counted as 0 B. Each one adds two ClusteringBounds plus parallel array slots to the RangeTombstoneList (RangeTombstoneList.java:60-63, grown at :708-730; MutableDeletionInfo.java:115-121), about 250 B each, also without bound (1M disjoint slice deletes is about 250 MB). In mixed streams the deletes still add heap that is not counted.

## OC-599

**Case file:** `maxSSTableSizeInMiB-withMaxSSTableSizeInMiB-size--autonomous` (order 114) · **Agent:** autonomous · **Patterns:** —

**Summary:** Sorted CQLSSTableWriter: the whole current partition held in heap in one PartitionUpdate.Builder

SSTableSimpleWriter.getUpdateFor (SSTableSimpleWriter.java:74-91) keeps adding rows to one Builder until the partition key changes. Only then does writePartition(update.build()) write it (:83, :156-159). maxSSTableSizeInMiB only decides when to switch output files (:105), and its sorted default is -1, no limit (CQLSSTableWriter.java:677-680). Nothing bounds the heap of one partition, and build() (PartitionUpdate.java ~956-975) builds a BTree over all its rows at once. At the measured 1.42 heap bytes per serialized byte, a wide partition of 1 GiB serialized (for example 1M rows x 1 KiB) needs about 1.4 GiB of heap regardless of L. A bulk load of time-series or wide-row data in sorted() mode can OOM a client JVM of a few GiB. The unsorted writer instead splits a wide partition across flushes, because each addRow calls getUpdateFor on the new buffer.

## OC-600

**Case file:** `maxSSTableSizeInMiB-withMaxSSTableSizeInMiB-size--autonomous` (order 114) · **Agent:** guided · **Patterns:** CP-10, CP-1, CP-11

**Summary:** CQLSSTableWriter unsorted-mode row buffer (SSTableSimpleUnsortedWriter.Buffer, a TreeMap<DecoratedKey, PartitionUpdate.Builder>) filled by deletes: partition deletions and range tombstones

Only the overridden PartitionUpdate.Builder.add(Row) counts and calls maybeSync() (SSTableSimpleUnsortedWriter.java:123-131, check at :110). A partition delete goes to Builder.addPartitionDeletion (DeleteStatement.java:72 -> PartitionUpdate.java:936-939) and a range delete to Builder.add(RangeTombstone) (DeleteStatement.java:84,123 -> PartitionUpdate.java:941-944). Neither is counted beyond the per-new-key header at getUpdateFor (:89, about 26 B), and neither ever calls maybeSync, so a delete-only bulk job never flushes until close(). Range tombstones on a key already in the buffer are not counted at all, so the RangeTombstoneList in MutableDeletionInfo grows with nothing charged. Stage 4 measured it (u-del-1): 262,144 partition deletes at L = 1 MiB gave operand 6.5 x L, syncs = 0 and one file. Heap per buffered delete is roughly 300-400 B: TreeMap entry, DecoratedKey + token + ByteBuffer + byte[], PartitionUpdate.Builder with BTree.Builder Object[4] (BTree.java:1477-1483) and MutableDeletionInfo. That is about 12-15x the 26 B counted, and the buffer has no count cap. About 3M partition deletes fill the 1 GiB heap that the javadoc (CQLSSTableWriter.java:556) says the 128 MiB default suits; 10M deletes need about 3-4 GiB whatever L is.

## OC-601

**Case file:** `maxSSTableSizeInMiB-withMaxSSTableSizeInMiB-size--autonomous` (order 114) · **Agent:** guided · **Patterns:** CP-1, CP-8, CP-7

**Summary:** CQLSSTableWriter unsorted-mode row buffer at the shipped default (128 MiB, CQLSSTableWriter.java:395, :679), insert workloads with small cells

The cap compares currentSize, which is serialized bytes: the partition header from a throw-away PartitionUpdate at :89 plus UnfilteredSerializer.serializedSize per row at :103. It is not the heap the buffer holds; the code comment at :98-102 admits this. Up to two full buffers are live at once: one taken by the DiskWriter thread (:216-223) and one full buffer that the producer is offering on the SynchronousQueue (:68, :153-178). Stage 4 measured 1.42 heap bytes per counted byte for 1 KiB values and live heap of about 2.8 x L: 352 MiB above baseline at the 128 MiB default, and L = 256 hit OutOfMemoryError under -Xmx320m. From those numbers the fixed overhead is about 470 B of heap per 1-row partition against about 38 B counted. For a small-cell table (bigint key, int or bigint value) that gives about 46 B counted against about 480 B held, roughly 10x. Two buffers x 128 MiB x 10 is about 2.5 GiB of live heap at the default. The javadoc says that default is reasonable for a 1 GiB heap. The default is a fixed 128 MiB per writer instance (the Buffer field at :60) and does not scale with -Xmx. Nothing caps the sum across several writers in one bulk-load JVM (one per table or per task).

## OC-602

**Case file:** `maxSSTableSizeInMiB-withMaxSSTableSizeInMiB-size--autonomous` (order 114) · **Agent:** guided · **Patterns:** CP-12, CP-2

**Summary:** CQLSSTableWriter sorted-mode current partition (SSTableSimpleWriter.update, a PartitionUpdate.Builder)

In sorted mode the writer keeps the whole current partition in one PartitionUpdate.Builder until the key changes (SSTableSimpleWriter.java:74-91). Only then does it build and append it (:83, :156-159). maxSSTableSizeInMiB only decides when to switch output files (:105); it does not bound heap. Stage 4 confirmed that sorted-mode heap is flat across L, though it measured only with 1-row partitions. Nothing bounds one partition's row count or bytes, so a wide partition in a pre-sorted bulk load (time series, many clustering rows) is materialized whole on the heap at about 470 B of fixed overhead per row plus its values. build() also creates the BTree arrays on top of that. A 100 MB on-disk partition of small rows (about 10x heap per serialized byte) needs about 1 GiB of heap. A larger partition, such as one with tens of millions of rows, needs many GiB, and no setting caps it.

## OC-603

**Case file:** `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous` (order 115) · **Agent:** autonomous · **Patterns:** —

**Summary:** SSTableSimpleUnsortedWriter.Buffer (TreeMap<DecoratedKey, PartitionUpdate.Builder>) in the client/bulk-load JVM: the buffer being filled plus the one the DiskWriter is writing

The 128 MiB default (CQLSSTableWriter.java:677-680, DEFAULT_BUFFER_SIZE_IN_MIB_FOR_UNSORTED at :395) is compared against currentSize, which adds up serialized bytes and not heap: an empty-partition header (SSTableSimpleUnsortedWriter.java:89, about 26 B: table id 16 + key + flags, per PartitionUpdate.java:774-775 and UnfilteredRowIteratorSerializer.java:169-173) and UnfilteredSerializer.serializedSize per row (:103). The check is at :110. The source comment at :98-102 says the in-memory size is 'a lot more'. Each buffered partition keeps a TreeMap.Entry, a BufferDecoratedKey with its token and key ByteBuffer, an anonymous PartitionUpdate.Builder with a MutableDeletionInfo and a BTree.Builder holding an Object[4] (PartitionUpdate.java:834-882, BTree.java:1466-1482, SSTableSimpleUnsortedWriter.java:121-123), and per row a BTreeRow, LivenessInfo, cell array, BufferCell and a value ByteBuffer from the codec. For small rows, e.g. (k bigint PK, v int), that is roughly 450-500 B of heap against about 40 B counted, about 10-12x; for many small cells per row it is about 20x (about 6 B counted per cell against about 110 B of heap). Two buffers are live at once: writeQueue is a SynchronousQueue (:68, :158-170) and the DiskWriter holds the previous buffer while it calls build() on each builder (:216-223). So at the shipped default the writer needs about 2 x 128 MiB x 10-20 = about 2.5-5 GiB of heap, while the Javadoc (CQLSSTableWriter.java:575-576) calls 128 MiB 'reasonable for a 1GiB heap'. Any ordinary bulk-load job of small rows whose total data is several times 128 MiB OOMs the writer JVM. Stage 4 measured only 60,000-byte values (in-memory/serialized about 1), so it did not cover this gap.

## OC-604

**Case file:** `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous` (order 115) · **Agent:** autonomous · **Patterns:** —

**Summary:** SSTableSimpleWriter.update, the PartitionUpdate.Builder for the current partition (sorted CQLSSTableWriter)

With sorted() the default at CQLSSTableWriter.java:679 is -1 (no limit). Even a positive limit is checked only when the writer moves to a new partition: getUpdateFor writes the previous partition only on a key change (SSTableSimpleWriter.java:79-87), and the size check runs only in getOrCreateWriter from writePartition (:103-120). The sorted builder is a plain PartitionUpdate.Builder with no per-row hook (:86; compare the unsorted override at SSTableSimpleUnsortedWriter.java:126-131). So every row of one partition stays on the heap until the next key arrives or close(), and build() then makes the merged BTree while the builder's values array is still live (PartitionUpdate.java:958-962). Nothing bounds one wide partition. For a time-series bulk load with clustering bigint and value int, about 300-350 B of heap per row means a 10M-row partition holds about 3-3.5 GB, which OOMs a writer JVM of a few GiB. The unsorted writer would split that same partition across syncs.

## OC-605

**Case file:** `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous` (order 115) · **Agent:** guided · **Patterns:** CP-1, CP-3, CP-6

**Summary:** SSTableSimpleUnsortedWriter buffer (TreeMap<DecoratedKey, PartitionUpdate.Builder>) in the client/bulk-load JVM, unsorted CQLSSTableWriter at the 128 MiB default

The cap counts serialized bytes, not heap: currentSize += PartitionUpdate.serializedSize(empty PU) per new key (SSTableSimpleUnsortedWriter.java:89; about 26 B for a bigint key: 16 B TableId + key + flag) and UnfilteredSerializer.serializedSize per row (:103; about 17-20 B for one int cell), compared at :110. The source says this itself at :98-102 ('it will take a lot more space in memory'). Held per single-row, single-small-cell partition is about 500 B (TreeMap entry, BufferDecoratedKey + LongToken + key ByteBuffer, anonymous Builder, MutableDeletionInfo, BTree.Builder + Object[4] (BTree.java:1477-1482), BTreeRow, LivenessInfo, cell Object[], BufferCell, value HeapByteBuffer). For clustered rows it is about 300 B per row against about 20 B counted. That is about 12-16x held/counted, so 128 MiB counted is about 1.5-2 GiB per buffer. sync() sets currentSize = 0 at hand-off (:158-160), but the DiskWriter keeps the old buffer for the whole SSTable write (:216-223) and also builds a PartitionUpdate per partition (:223). So two buffers are live: about 3-4 GiB of heap at the default. The javadoc (CQLSSTableWriter.java:556, :576) says 128 MiB 'should be reasonable for a 1GiB heap' and to lower it if you hit OOM. Nothing stops this except the JVM's OutOfMemoryError. A small-cell bulk load at a 1-2 GiB writer heap should OOM at the default.

## OC-606

**Case file:** `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous` (order 115) · **Agent:** guided · **Patterns:** CP-1, CP-10, CP-6

**Summary:** Range tombstones and partition deletions buffered by an unsorted CQLSSTableWriter built with a DELETE statement (builder using() accepts INSERT/UPDATE/DELETE, CQLSSTableWriter.java:508-525)

The anonymous PartitionUpdate.Builder (SSTableSimpleUnsortedWriter.java:121-133) overrides only add(Row) to count the row and call maybeSync(). add(RangeTombstone) (PartitionUpdate.java:941-944, which goes to MutableDeletionInfo.add -> RangeTombstoneList, MutableDeletionInfo.java:115-121) and addPartitionDeletion (PartitionUpdate.java:936-939) are never counted and never check the cap. DeleteStatement sends range deletes there (DeleteStatement.java:84, :123) and partition deletes to addPartitionDeletion (:72). Within one partition, range deletes are charged only the first 26 B header, so non-overlapping ranges (about 250-300 B each: two ClusteringBounds with ByteBuffers plus array slots) pile up with no bound until the JVM's OutOfMemoryError. Across partitions, each key is charged about 26 B while it holds about 450 B of partition structures plus the RT list. That is about 17-30x, so 128 MiB counted (about 5M partitions) is about 2-4 GiB per buffer, times two buffers in flight. Same shape as JIRA 3741 (deletes charged as 0 bytes).

## OC-607

**Case file:** `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous` (order 115) · **Agent:** guided · **Patterns:** CP-12, CP-1, CP-10

**Summary:** SSTableSimpleWriter.update (the current partition's PartitionUpdate.Builder) in a sorted CQLSSTableWriter

On the sorted branch, line 679 sets maxSSTableSizeInMiB = -1 (CQLSSTableWriter.java:677-679). The sorted writer keeps the whole current partition in one builder and writes it only when the key changes or at close (SSTableSimpleWriter.java:79-87, :123-128). Even an explicit positive size is checked only between partitions, against bytes on disk (:103-106). So one wide partition is held whole in heap with no cap, at the same about 12-16x in-memory/serialized ratio for small cells as candidate 1, plus a transient BTree build at update.build(). A 100 MiB serialized partition (the size where Cassandra starts warning about large partitions) is about 1.5 GiB of heap. The unsorted writer splits such a partition (sync within a partition), but the sorted() javadoc (CQLSSTableWriter.java:589-606) recommends sorted for efficiency and says nothing about memory.

## OC-608

**Case file:** `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous` (order 115) · **Agent:** guided · **Patterns:** CP-7, CP-8

**Summary:** Per-writer buffers and DiskWriter threads, summed over the CQLSSTableWriter instances in one JVM

The 128 MiB cap applies per writer instance. Each SSTableSimpleUnsortedWriter has its own buffer, a zero-capacity write queue and its own DiskWriter thread (SSTableSimpleUnsortedWriter.java:60-69, :77), and there is no static or shared accounting across writers. A bulk-load JVM running k writers at once (several tables, or parallel tasks in one executor) holds about k x 2 x 128 MiB with large values, and about k x 3-4 GiB with small cells. Nothing caps the total. Example: 4 writers, large values, about 1 GiB plus 4 DiskWriter SSTableTxnWriters.

## OC-609

**Case file:** `maxSSTableSizeInMiB-SSTableSimpleWriter-maxSSTableSizeInBytes--autonomous` (order 117) · **Agent:** autonomous · **Patterns:** —

**Summary:** Client-side bulk-writer JVM (sorted CQLSSTableWriter): the single PartitionUpdate.Builder that holds the whole current partition on the heap

The sorted writer keeps every row of the current partition in heap. It creates one PartitionUpdate.Builder per key (SSTableSimpleWriter.java:79-87). Each row goes into its BTree rowBuilder (PartitionUpdate.java:913-933). The partition is built and written only when the key changes (SSTableSimpleWriter.java:82-83, writePartition at :156-159) or at close (:96, :123-128). The constraint at :70 is checked only in getOrCreateWriter (:105, :114), after the whole partition has been built, so it limits where files split and never bounds the in-memory partition. No row or byte cap applies to the builder, and build() (PartitionUpdate.java:955-975) adds BTree node arrays for the merged tree while the builder's rows are still live. Stage 4 saw this bypass on disk: in the bigpart run a 5,000-row partition of 5.1 MB went through unsplit at a 1 MiB limit. The heap use was not measured. Rough size at defaults (the sorted writer default is -1, no limit at all): heap is about serialized partition size times object overhead, about 1.3x for 1 KB blobs and about 10x for small cells. A wide partition (a time-series bucket of 1M rows x 1 KB, about 1 GB serialized) needs more than 1.3 GB of heap. A narrow-cell partition of 100 MB serialized needs about 1 GB. Either can exhaust a 1 GB client heap (the -Xmx1G the case's own generator uses, B3a). This is the client process, not the node.

## OC-610

**Case file:** `maxSSTableSizeInMiB-SSTableSimpleWriter-maxSSTableSizeInBytes--autonomous` (order 117) · **Agent:** autonomous · **Patterns:** —

**Summary:** Client-side bulk-writer JVM (unsorted CQLSSTableWriter, the same builder value used as buffer cap, default 128 MiB): the TreeMap Buffer of PartitionUpdate.Builders, two of them live at once

When .sorted() is not called, the same maxSSTableSizeInMiB defaults to 128 MiB (CQLSSTableWriter.java:395, :677-680) and caps a heap buffer (SSTableSimpleUnsortedWriter.java:71-74, :106-111). It counts serialized bytes, not heap: the serializedSize of each new partition (:89) and of each row (:96-104). The code comment there says the in-memory size is much larger and that the cap exists to avoid OOM. sync() hands the full buffer to a SynchronousQueue (:68; BlockingQueues.java:45) and starts a new one (:153-161). The DiskWriter thread holds the handed-over buffer while it builds and writes every partition (:216-225), and the producer fills the next one at the same time, so about 2 x 128 MiB counted is live. Rough size at defaults: a row with small cells (int clustering plus one int or short text value) serializes to about 15-25 B but takes about 200-300 B of heap (BTreeRow, cell array, BufferCell, ByteBuffers, Clustering, LivenessInfo, builder slot), a ratio of about 10-15x. One 128 MiB counted buffer is then about 1.3-1.9 GB of heap, and two live buffers are about 2.5-4 GB. That exceeds a typical 1-2 GB client heap. With 1 KB blobs (the stage-4 workload) the ratio is close to 1, which is why stage 4 saw no problem.

## OC-611

**Case file:** `maxSSTableSizeInMiB-SSTableSimpleWriter-maxSSTableSizeInBytes--autonomous` (order 117) · **Agent:** guided · **Patterns:** CP-1

**Summary:** SSTableSimpleUnsortedWriter buffer: a TreeMap<DecoratedKey, PartitionUpdate.Builder>, SSTableSimpleUnsortedWriter.java:60, :204. This is the default CQLSSTableWriter mode, used when .sorted() is not called. The same builder value maxSSTableSizeInMiB is its in-memory cap, default 128 MiB (CQLSSTableWriter.java:395, :677-680, :740)

The cap charges serialized bytes. Each new partition is charged the serializedSize of an empty PartitionUpdate (:89) and each row its UnfilteredSerializer serializedSize (:103); sync happens when currentSize > cap (:110). The buffer holds the deserialized objects instead. Per partition that is a DecoratedKey with token and key ByteBuffer, a TreeMap entry, the Builder (an anonymous subclass), MutableDeletionInfo and a BTree.Builder Object[4]. Per row it is a BTreeRow, LivenessInfo, a cell array, BufferCell and value ByteBuffers. The code comment at :98-102 admits it counts 'closer to the serialized value ... it will take a lot more space in memory' even though the cap exists 'to avoid OOM'. writeQueue is newBlockingQueue(0), a SynchronousQueue (:68, BlockingQueues.java:45). So while DiskWriter writes one buffer (:216-223), a second full buffer is held in put() (:170): two buffers are live. Rough size at defaults: a one-row partition with small cells is charged about 40 B and holds about 400-600 B, roughly 10-15x. Two buffers of 128 MiB at that ratio come to about 2.5-4 GiB of heap, above a typical 1-2 GiB client or executor heap. With 1 KB blobs the ratio is close to 1: the stage-4 unsorted control at M=4 gave 4.15 MB SSTables, so the gap appears only with small cells. This is outside the case's sorted-writer scope, but case A4 names it.

## OC-612

**Case file:** `maxSSTableSizeInMiB-SSTableSimpleWriter-maxSSTableSizeInBytes--autonomous` (order 117) · **Agent:** guided · **Patterns:** CP-12, CP-6, CP-1

**Summary:** SSTableSimpleWriter (sorted) current partition: PartitionUpdate.Builder `update`, SSTableSimpleWriter.java:52, :79-87, built whole at :82-83 and :128

All rows of the current partition are kept on heap, deserialized, until the key changes. Then update.build() runs and the result is appended. maxSSTableSizeInMiB is checked only between partitions (:105, :114) and counts disk bytes. Nothing bounds one partition's size or row count, and no limit refuses before the JVM's own OutOfMemoryError. Stage 4 (bigpart run) showed this directly: a 5,100,007 B partition went through whole at L = 1 MiB. Rough size: heap is about 1.3x the serialized size for 1 KB values and about 10x for tiny cells. A wide time-series partition of 1 GB serialized therefore needs about 1.3-10+ GiB in the writer JVM, and the default for the sorted writer is no SSTable limit at all (-1).

## OC-613

**Case file:** `dob_doubling_threshold_mb-calculatenewsize-capacity--autonomous` (order 119) · **Agent:** autonomous · **Patterns:** —

**Summary:** ReadResponse.LocalDataResponse.build: one heap DataOutputBuffer per read page (replica side, local or ReadCommandVerbHandler), which holds the whole serialized page; buffer() keeps the full backing array for the response's lifetime

Case dob_doubling_threshold_mb-calculatenewsize-capacity--autonomous (order 119). The constraint (DOUBLING_THRESHOLD, DataOutputBuffer.java:48,166) only switches growth between x2 and x1.5. Nothing caps the bytes serialized into the page buffer (ReadResponse.java:197-203). The read-size guards are off by default: read_thresholds_enabled=false, local_read_size_fail_threshold=null (Config.java:526,530) and partition_size_fail_threshold=null (Config.java:911). Pages are counted in rows, not bytes. With client paging off, a non-aggregate SELECT runs unpaged (SelectStatement.java:338), so the whole partition goes into one buffer. Partitions grow without bound through 16 MiB mutations (DatabaseDescriptor.java:898-899). The only stop is MAX_ARRAY_SIZE of about 2 GiB (DataOutputBuffer.java:118-125,149-155). The capacity overshoots the payload by 1.08-1.46x, and during each resize the old and new arrays are both live (expandToFit, :174-182). Stage 4 measured this on a node: a 200 MiB page gave a 216-292 MiB buffer with transient old+new of 360-487 MiB (about 2.4x S). Size at defaults (T=64): a 1 GiB partition reaches a final capacity of about 1.07 GiB, with transient 729+1094 MiB, about 1.8 GiB. A page of about 1.5-2 GiB saturates to 2 GiB with 1.33 GiB still live, about 3.3 GiB, before any BufferOverflowException. The coordinator then deserializes the rows and encodes the CQL result, which makes more copies. Up to concurrent_reads=32 ReadStage threads, plus native-transport threads that run local reads, can each hold one such buffer. The default heap is half of RAM (cassandra-env.sh:57-66), for example 8 GiB on a 16 GiB host, so 2-3 concurrent unpaged reads of a 1-1.5 GiB partition exhaust it. A read takes about 0.5 s for 200 MiB, well inside read_request_timeout of 5000 ms.

## OC-614

**Case file:** `dob_doubling_threshold_mb-calculatenewsize-capacity--autonomous` (order 119) · **Agent:** autonomous · **Patterns:** —

**Summary:** Internal page of aggregate and GROUP BY queries: DEFAULT_PAGE_SIZE = 10000 rows, serialized into the same LocalDataResponse.build buffer

SelectStatement.java:899-902 says aggregation queries 'will always be paged internally to avoid OOM', but the internal page is 10000 rows (SelectStatement.java:114), a row count with no byte bound. Each internal page is a separate local read whose whole result goes into one heap DataOutputBuffer (ReadResponse.java:197-203; stage 4 observed this path for SELECT max(v)). With rows of about 200 KiB or more (each row may be up to max_mutation_size = 16 MiB), a 10000-row page passes 2 GiB. The buffer then grows to MAX_ARRAY_SIZE: the last resize allocates 2 GiB while the 1.33 GiB old array is still live, about 3.3 GiB per query, and only after that does BufferOverflowException fail the query (DataOutputBuffer.java:149-155,174-182). Below 2 GiB the query succeeds while holding 1.08-1.5x the page plus the transient old array. Two or three concurrent aggregate queries such as SELECT max(v) or count(*) over a large partition, at the default heap of half RAM (8 GiB on a 16 GiB host), exhaust the heap. The safeguard meant to prevent OOM bounds rows, not bytes.

## OC-615

**Case file:** `dob_doubling_threshold_mb-calculatenewsize-capacity--autonomous` (order 119) · **Agent:** guided · **Patterns:** CP-12, CP-2, CP-1, CP-6, CP-7, CP-8

**Summary:** The heap byte[] of the per-read DataOutputBuffer in ReadResponse.LocalDataResponse.build. It holds a whole read page, intra-node serialised, together with its resize slack and the old+new copy that exists during each resize. The same build is used both for a coordinator's local read and for a replica's response to a remote read.

ReadResponse.java:197-203 serialises the whole UnfilteredPartitionIterator of a page into a single new DataOutputBuffer() and returns buffer.buffer(), which is a duplicate sharing the full backing array (DataOutputBuffer.java:227-245). The response therefore keeps the whole capacity, not just the bytes written. Growth goes through expandToFit/calculateNewSize (DataOutputBuffer.java:158-182). Growth is x2 while capacity <= 64 MiB and x1.5 above it (DOB_DOUBLING_THRESHOLD_MB default 64, CassandraRelevantProperties.java:203). For heap buffers the old array is still live during the copy, so the transient peak is old + new. Nothing refuses before MAX_ARRAY_SIZE = 2^31-9 (validateReallocation, :149-155), and only then does it throw BufferOverflowException. Nothing bounds the page in bytes. The page is a row count: an aggregate or GROUP BY query with no fetch size is paged internally at DEFAULT_PAGE_SIZE = 10000 rows (SelectStatement.java:114, 899-902, where the comment says 'paged internally to avoid OOM'), and an unpaged plain SELECT has no row limit at all. The only byte check, local_read_size_fail_threshold (ReadCommand.java:662-736), is null by default and needs read_thresholds_enabled, which ships false (Config.java:526-530, cassandra.yaml:2015-2026). Even when enabled, it counts rows' unsharedHeapSize, not this buffer's capacity or transient copy. The native-transport in-flight byte limit counts the request size (a SELECT is about 100 B), not the response. Concurrency: each local read takes a READ-stage permit (AbstractReadExecutor.java:165 -> SEPExecutor.maybeExecuteImmediately), so up to concurrent_reads = 32 of these buffers can be built at once on a node (cassandra.yaml:722). Sizes measured in stage 4 (o119, 4 GiB G1 heap, default T): a 200 x 1 MiB page gave a 216 MiB buffer (216-292 MiB across T values), with a transient old+new of 360-487 MiB per read, and the 16 MiB G1 humongous regions reached 141-179 (2.2-2.8 GiB) at GC start. At defaults, about 32 concurrent 200 MiB-page reads come to 32 x (216-360) MiB, roughly 7-11 GiB, which is more than the 8 GiB cassandra-env.sh heap cap and far more than 4 GiB. A single 10000-row page of 1 MiB cells saturates one buffer at about 2 GiB, with a transient of about 3.4 GiB (1.43 + 2 GiB), before the BufferOverflowException. Two such reads exhaust an 8 GiB heap.

## OC-616

**Case file:** `max_buffer_size-roundbuffersize-size--autonomous` (order 120) · **Agent:** autonomous · **Patterns:** —

**Summary:** Direct read buffers of SSTable data readers that are open at the same time (one BufferManagingRebufferer buffer per reader: 64 KiB on uncompressed tables, which this constant caps; chunk_length on compressed tables, 16 KiB by default)

MAX_BUFFER_SIZE caps the buffer of one reader only (DiskOptimizationStrategy.java:32,49,72; FileHandle.java:428-429). Each reader takes its buffer when it is created and keeps it until it is closed (BufferManagingRebufferer.java:42-54). Nothing limits how many readers are open at once. A partition-range read opens one scanner per live SSTable that intersects the range (PartitionRangeReadCommand.java:331-341), and each scanner opens its data reader as soon as it is built (SSTableScanner.java:78, SSTableReader.java:1383-1385). A single-partition read keeps one reader open per SSTable it touches until the merge ends (SinglePartitionReadCommand.java:757-818, AbstractSSTableIterator.java:114, SSTableReader.java:1111). STCS major compaction, anticompaction and repair validation open one scanner per SSTable for the whole task (SizeTieredCompactionStrategy.java:205-215, AbstractCompactionStrategy.java:257-263, CompactionTask.java:201, CompactionManager.java:1792, CassandraValidationIterator.java:223). Once file_cache_size (min(512 MiB, heap/4), DatabaseDescriptor.java:576-577) is reached, the chunk-cache pool refuses new chunks (BufferPool.java:443-450) and falls back to an unpooled ByteBuffer.allocateDirect (BufferPool.java:904-923, 233-238), which only -XX:MaxDirectMemorySize limits (cassandra-env.sh:62-66: a quarter of RAM, or 7.75 GiB on large hosts). Rough size at defaults, uncompressed table: 2,000 SSTables (STCS with a compaction backlog, or TWCS with many windows) x 64 KiB = 125 MiB per full-range read; x concurrent_reads 32 (Config.java:179) = about 4 GiB, which exceeds the 4 GiB direct limit of a 16 GiB host. A compressed default table holds 16 KiB per reader, so it needs about 4x as many SSTables. Stage 4 measured exactly K x 64 KiB (2 MiB for K=32), confirming that the total grows linearly with the number of open readers.

## OC-617

**Case file:** `max_buffer_size-roundbuffersize-size--autonomous` (order 120) · **Agent:** autonomous · **Patterns:** —

**Summary:** Per-reader decompression buffer of compressed SSTables sized by the table option chunk_length_in_kb, which bypasses MAX_BUFFER_SIZE

On compressed tables (the default), each reader's buffer is metadata.chunkLength() (CompressedChunkReader.java:81-84,93-95 -> BufferManagingRebufferer.java:42-46). MAX_BUFFER_SIZE never clamps it. CompressionParams.validate only checks that chunk_length_in_kb is a positive power of two (CompressionParams.java:444-452), and parsing only rejects values above Integer.MAX_VALUE/1024 KiB (CompressionParams.java:352). So any user who can ALTER a table can set chunk buffers up to 1 GiB. Buffers over 128 KiB (NORMAL_CHUNK_SIZE, BufferPool.java:128) are never pooled: they go straight to allocateDirect, are counted only as overflow, and are not checked against file_cache_size (BufferPool.java:910-923, 233-238). Stage 4's v1m run showed this overflow path: 32 readers x 1 MiB gave 32 MiB of overflow and +31.99 MiB of JVM direct memory. Rough size: with chunk_length_in_kb=65536, each reader holds 64 MiB. 32 concurrent reads x 4 SSTables each = 128 readers = 8 GiB of direct memory, more than the default MaxDirectMemorySize (cassandra-env.sh:62-66), so the result is OutOfMemoryError: Direct buffer memory. It needs a non-default table option, but the server settings stay at their shipped defaults.

## OC-618

**Case file:** `max_buffer_size-roundbuffersize-size--autonomous` (order 120) · **Agent:** guided · **Patterns:** CP-7, CP-6, CP-8

**Summary:** Direct read buffers held by every open SSTable reader during one operation. MAX_BUFFER_SIZE caps only the size of one buffer, and nothing caps how many readers are open at once. A major compaction or validation opens one scanner per input SSTable, all at the same time (AbstractCompactionStrategy.java:257-269, CompactionTask.java:201). An STCS range read opens one per SSTable (PartitionRangeReadCommand.java:340). With default compression, each scanner also holds its own 256 KiB direct read-ahead buffer, allocated outside the pool (CompressedChunkReader.java:237,244, ThreadLocalReadAheadBuffer.java:84).

Per reader: 64 KiB for uncompressed data (DiskOptimizationStrategy.java:32,49,72; BufferManagingRebufferer.java:44). For the default compressed table it is a 16 KiB pooled chunk plus 256 KiB read-ahead, about 272 KiB per SSTable in a scan. At the pool threshold file_cache_size (min(512 MiB, heap/4), DatabaseDescriptor.java:576-577) the pool does not refuse: BufferPool.get falls back to allocateDirect (BufferPool.java:904-923, 233-239). The only real stop is MaxDirectMemorySize, which cassandra-env.sh sets to heap/2 or RAM/4 (conf/cassandra-env.sh:62,66). Rough size at defaults: a major compaction of 5,000 compressed SSTables holds about 1.3 GiB. 32 concurrent range reads (concurrent_reads=32) over 500 STCS SSTables hold about 4.3 GiB, which is above the 4 GiB direct limit of an 8 GiB heap. Stage 4 measured the per-reader linear growth: 32 readers = 2 MiB, 8 readers = 0.5 MiB.

## OC-619

**Case file:** `max_buffer_size-roundbuffersize-size--autonomous` (order 120) · **Agent:** guided · **Patterns:** CP-10, CP-16, CP-6, CP-14, CP-7

**Summary:** Compressed tables (the default) bypass the 64 KiB cap. The per-reader decompressed buffer is sized by the table's chunk_length_in_kb. Each thread also keeps a compressed-chunk buffer at the largest size it has ever needed.

CompressedChunkReader.chunkSize() returns metadata.chunkLength() (CompressedChunkReader.java:81-83). Every reader therefore takes BufferPools.forChunkCache().get(chunkLength) (BufferManagingRebufferer.java:44), and any size above 128 KiB is allocated directly, outside the pool (BufferPool.java:904-923). chunk_length_in_kb is a per-table schema option. Its only checks are > 0, power of 2 and at most Integer.MAX_VALUE/1024 KiB (CompressionParams.java:344-353, 444-451), so up to 1 GiB is accepted, and no guardrail covers it. Separately, ThreadLocalByteBufferHolder.getBuffer replaces its buffer only to grow it, never to shrink it (ThreadLocalByteBufferHolder.java:71-77): each read or compaction thread keeps a direct buffer as large as the biggest compressed chunk it has read. Rough size: at chunk_length_in_kb=65536 (64 MiB), 32 ReadStage threads each reading 2 SSTables hold 4 GiB of decompressed buffers, plus up to 2 GiB of thread-local compressed buffers kept after the reads end. At 1048576 (1 GiB), a few concurrent reads exceed the default direct limit (heap/2). The only stop is OutOfMemoryError: Direct buffer memory. Anyone with ALTER permission on the table can set this option.

## OC-620

**Case file:** `frameencoder_payload_max_size-payload-max_size--autonomous` (order 124) · **Agent:** autonomous · **Patterns:** —

**Summary:** Outbound CQL v5 response frames (networking BufferPool frame buffers, plus the CBUtil direct response body) queued in Netty's ChannelOutboundBuffer for a client that reads slowly or not at all

Flusher.flushLargeMessage (transport/Flusher.java:163-199) allocates every <=128 KiB frame of a response in one loop and calls writeAndFlush with no writability check. FlushBuffer.finish (:286-305) does the same for small responses. No transport code reads isWritable. The WriteBufferWaterMark(8 KiB, 32 KiB) at PipelineConfigurator.java:139 only sets a flag. The inbound in-flight permits are released when the response is handed to the Flusher, before the socket drains (CQLMessageHandler.java:71-72, 480-504), so they do not bound outbound bytes. Each SELECT request is small, so the bytes-in-flight reserves barely move anyway. Defaults add no other stop: rate limiting is off (Config.java:299-300), connections are unlimited (Config.java:289-290), one v5 connection has up to 32768 stream IDs, and read size thresholds are disabled (Config.java:526-530). The networking pool caps only its pooled part at 128 MiB (BufferPool.java:441-452). Beyond that, BufferPool.allocate (BufferPool.java:233-238) calls ByteBuffer.allocateDirect with no cap, up to MaxDirectMemorySize. cassandra-env.sh:58-66 sets that to 1/4 of RAM by default (7.75 GiB above 62 GiB of RAM). The full response body is also built first in a direct CBUtil PooledByteBufAllocator(true) buffer (Message.java:366, CBUtil.java:60), so about 2*S exists briefly per response. Size: stage 4 measured this. With the client paused, K=8 pipelined 8 MiB SELECTs held dU = 57.9 MB, which scales with K (K=4 gave 23.9 MB). With networking_cache_size 16MiB the excess went to uncapped overflow (+44.8 MB). So held memory is about (number of stalled responses) x (response size). On a 32 GiB node (8 GiB direct), about 1000 stalled 8 MiB responses would reach it: one connection pipelining about 1000 SELECTs of 8 MiB cells, or more connections each holding fewer. The end is OutOfMemoryError: Direct buffer memory in allocateDirect or in Netty's pooled arena.

## OC-621

**Case file:** `frameencoder_payload_max_size-payload-max_size--autonomous` (order 124) · **Agent:** autonomous · **Patterns:** —

**Summary:** Inbound multi-frame (>~128 KiB) CQL v5 request buffers (ShareableBytes slices from the networking BufferPool) that are never put back to the pool after the request completes successfully

AbstractMessageHandler.LargeMessage.onIntactFrame keeps each frame with frame.contents.sliceAndConsume(..).share() (net/AbstractMessageHandler.java:572). Those buffers go back to the pool only through releaseBuffers (:593-596, ShareableBytes.java:122-139 -> BufferPools.forNetworking().put). CQLMessageHandler.LargeMessage.onComplete (transport/CQLMessageHandler.java:822-834) calls processRequest(assembleFrame()) on the success path. assembleFrame wraps the buffers in Unpooled.wrappedBuffer (:762-771), and releasing that wrapper does not return them to the pool. releaseBuffers is called only on the corrupt and abort paths (:812, :841). Internode, by contrast, calls message.releaseBuffers() after processing (net/InboundMessageHandler.java:508). The result is that BufferPool.put/FileUtils.clean (BufferPool.java:811-820) is never reached for these buffers. Overflow (allocateDirect) buffers are freed only when the GC runs their Cleaner. Pooled-chunk slices, if any, keep their chunk pinned for good, which can eat into the 128 MiB pooled cap and push later networking allocations into uncapped overflow. The OverflowSize/UsedSize counters also climb with no bound. Stage 4 saw this directly: after 8 inbound 8 MiB INSERTs, the networking OverflowSize stayed at 67,113,472 B (64 MiB + 4.5 KiB) for the rest of the JVM's life. NMT 'Other' dropped by about 64 MB only when a G1 GC ran, which fits memory reclaimed only by GC. Size: writes up to native_transport_max_message_size (default 16 MiB) leave about the full message size as GC-only direct garbage per request. For example, 100 writes/s of 8 MiB is about 800 MB/s, against a default MaxDirectMemorySize of RAM/4. Whether this ends in OOM depends on old-gen GC frequency: Bits.reserveMemory's System.gc() fallback is not disabled in conf (no DisableExplicitGC), so this is a weaker clue than #1. The pinned pooled chunks are a permanent leak capped at networking_cache_size.

## OC-622

**Case file:** `frameencoder_payload_max_size-payload-max_size--autonomous` (order 124) · **Agent:** guided · **Patterns:** CP-5, CP-6, CP-3, CP-1, CP-7, CP-12, CP-2

**Summary:** Outbound v5 frame buffers for large CQL responses, held in Netty's outbound buffer (networking BufferPool chunks, then uncapped ByteBuffer.allocateDirect overflow) while a client is slow, paused, or not reading

For a response envelope >= MAX_FRAMED_PAYLOAD_SIZE, Flusher.flushLargeMessage (Flusher.java:152, :163-199) loops over the whole body, allocating ceil(S/131060) frame buffers back to back and calling writeAndFlush on each (:197, :202-206). It never checks channel writability: no transport code reads isWritable, so WriteBufferWaterMark(8 KiB, 32 KiB) at PipelineConfigurator.java:139 is set but never checked. The request's in-flight capacity is returned at hand-off: Flusher.java:250 item.release() runs CQLMessageHandler.release (:500-509), which calls releaseCapacity with the REQUEST body size. Response bytes are never charged against any reserve, so a SELECT of about 50 B charges about 50 B while about 8 MiB stays held. Frames beyond networking_cache_size (default min(128 MiB, heap/16); BufferPool.java:441-452) go to overflow allocateDirect (BufferPool.java:233-238), which has no cap. The only stop is -XX:MaxDirectMemorySize, which cassandra-env.sh:62/66 sets to heap/2 (or RAM/4), with OutOfMemoryError 'Direct buffer memory' at that point. While each frame is built, the whole body (Message.java:366, CBUtil pooled direct allocator) also coexists with its frames, about 2xS. Nothing bounds response size: no outbound size check exists, native_transport_max_message_size is inbound only, and the page limit counts rows, not bytes. Requests per connection are bounded only by stream ids, and connections are unlimited by default. Measured in stage 4: one connection with a paused client held deltaU = 57,948,160 B of networking-pool memory for K=8 x 8 MiB SELECTs (K=4: 23.9 MB); with networking_cache_size 16 MiB the excess went to overflow (+44.8 MB), so the pool cap does not stop it. Rough size at defaults: about 8 MiB per in-flight 8 MiB response, so about 500 such responses (or 50 clients x 10) fill a 4 GiB direct limit (8 GiB heap). MAX_SIZE itself only sets frame granularity. This likely shares its mechanism with phase-2 case C2 as described in the patterns file (responses queued to slow clients, no writability check), so it may be closed as covered.

## OC-623

**Case file:** `frameencoder_payload_max_size-payload-max_size--autonomous` (order 124) · **Agent:** guided · **Patterns:** CP-14, CP-11, CP-9

**Summary:** Inbound CQL v5 multi-frame (large) request buffers: the ShareableBytes slices that LargeMessage collects from the frame decoder's networking-pool buffers

On the success path, CQLMessageHandler.LargeMessage.onComplete (CQLMessageHandler.java:822-836) wraps the collected buffers with Unpooled.wrappedBuffer (assembleFrame, :762-770) and calls processRequest. That wrapper does not free the underlying ByteBuffers, and releaseBuffers() (AbstractMessageHandler.java:593-595 -> ShareableBytes.release -> BufferPools.forNetworking().put, ShareableBytes.java:127-139) is called only on the corrupt and abort paths (CQLMessageHandler.java:812, :841). It is never called after a completed request; the release at :500-504 releases only the wrapper. Effects: (a) pooled slices are never returned to their chunk, so the networking pool (default 128 MiB, shared with internode messaging and streaming) can stay permanently full; (b) overflow allocateDirect buffers are never cleaned explicitly (BufferPool.java:816-820 is not reached), so their direct memory is freed only when GC runs the DirectByteBuffer Cleaner, and the OverflowSize counter grows forever. Stage-4 side observation: after 8 x 8 MiB INSERTs, OverflowSize stayed at 67,113,472 B for the rest of the JVM's life, and NMT Other fell about 64 MB at a later G1 GC. That points to direct memory released only by GC, not explicitly. Rough size: about the request size (up to native_transport_max_message_size, default 16 MiB) per large write, held until the next GC that collects the buffer object. Under a sustained large-write load with buffers promoted to old gen, uncollected direct garbage can approach MaxDirectMemorySize (heap/2). The JDK's System.gc retry in Bits.reserveMemory is the only backstop, and -XX:+DisableExplicitGC is not set. Lower confidence than the first candidate: the real memory is eventually reclaimed by GC and the pooled leak is capped by networking_cache_size; the clue is the missing explicit release plus the measured counter that never drops.

## OC-624

**Case file:** `parent_repair_status_cache_size-ActiveRepairService-repairStatusByCmd--autonomous` (order 127) · **Agent:** autonomous · **Patterns:** —

**Summary:** ActiveRepairService.repairStatusByCmd (Guava Cache<Integer, Pair<ParentRepairStatus, List<String>>>), one entry per repair command

The cap counts entries (maximumSize = cassandra.parent_repair_status_cache_size, default 100,000; expiry 1 day), not bytes. The source comment assumes about 100 B per entry. On the --ignore-unreplicated-keyspaces skip path, the COMPLETED entry holds a SkipRepairException message that embeds the whole option range set, state.options.getRanges(). StorageService.repair fills that set with every local full-replica range when the caller names none, and a JMX caller can pass any number of ranges through the 'ranges' option or -st/-et. Nothing bounds the message length, and the fail() path stores raw exception messages the same way. Rough size: stage 4 measured about 11.5 KB per entry at num_tokens 256 (11.3K-char message), so the default 100,000 entries hold about 1.15 GB for a day. At the shipped num_tokens 16 with RF 3 (about 48 ranges) an entry is about 2.4 KB, about 240 MB in total. Stage 4 issued 30,000 such repairs in about 140 s and measured +354.7 MB of live heap, so the full 100,000 is reachable well inside the 1-day expiry. That is more than the 1 GB auto-sized heap of a small node. Where: ActiveRepairService.java:242-248 (maximumSize at :247, comment at :244-246), :525-528 (recordRepairStatus); RepairCoordinator.java:204-209 (success stores ImmutableList.of(msg)), :222-237 (fail stores reason), :402-407 (skip message embeds getRanges()); StorageService.java:4780-4801 (ranges filled from local replicas; only RF<2 or empty ranges short-circuit); RepairOption.java:205 (parseRanges of user 'ranges'); CassandraRelevantProperties.java:392-393.

## OC-625

**Case file:** `parent_repair_status_cache_size-ActiveRepairService-repairStatusByCmd--autonomous` (order 127) · **Agent:** autonomous · **Patterns:** —

**Summary:** ActiveRepairService.repairs cache of CoordinatorState (and participates of ParticipateState), one entry per repair

Lower confidence: this is a companion holder on the same path. Stage 4 pinned it to 10 entries, so it was never measured. It is a count cap too, repair_state_size (default 100,000), with a 3-day expiry. Each CoordinatorState keeps the full RepairOption including the Range set, the same message String, and on the normal path a map of SessionState objects. Each SessionState holds a CommonRange, the table names and per-table JobStates. Rough size: at least about 120 B per Range (Range plus two tokens plus a set node) × 48 ranges (num_tokens 16, RF 3), plus the shared message, so at least about 6-8 KB per entry. 100,000 entries come to roughly 0.6-0.8 GB, retained for 3 days. At 256 vnodes it is about 30 KB per entry, about 3 GB, more than the status cache it shares strings with. Where: ActiveRepairService.java:250-260 (repairs/participates built with maximumSize(getRepairStateSize())); Config.java:957-958 (repair_state_expires 3d, repair_state_size 100_000); RepairCoordinator.java:127-131 (new CoordinatorState(... options) registered); CoordinatorState.java:48-57 (options, sessions map, neighborsAndRanges); SessionState.java:41-47 (commonRange, cfnames, jobs map); ActiveRepairService.java:466 (session state registered into the coordinator state).

## OC-626

**Case file:** `parent_repair_status_cache_size-ActiveRepairService-repairStatusByCmd--autonomous` (order 127) · **Agent:** guided · **Patterns:** CP-2, CP-1, CP-8

**Summary:** ActiveRepairService.repairStatusByCmd, the Guava Cache<Integer, Pair<ParentRepairStatus, List<String>>> of parent-repair status (ActiveRepairService.java:226, built :242-248, maximumSize = cassandra.parent_repair_status_cache_size, default 100000, CassandraRelevantProperties.java:392; expireAfterWrite 1 day, :393)

The cap counts entries, not bytes. The code comment (ActiveRepairService.java:244-246) assumes about 100 B per entry, but the message strings have no size bound. The skip message for --ignore-unreplicated-keyspaces embeds the whole option range set (RepairCoordinator.java:405-407, stored via success() at :204-209). The preview-repair success message appends a per-table SyncStatSummary (PreviewRepairTask.java:89-93). Failure reasons carry exception messages (RepairCoordinator.java:213-237, :311-323). Nothing refuses a large entry: eviction drops old statuses only by count, and expiry happens a day later. Stage 4 measured this (results.md 4.1, cluster tier): with 256 vnodes, one skip-path entry is about 11.5 KB (11,292-11,330-char message, about 115 times the assumed 100 B). 30,000 commands held +354.7 MB of live heap. Unit tier: deep size scales 34 times from len 100 to len 10000 while the entry count stays fixed. Rough size at the shipped cap of 100000: about 1.15 GB of heap held for up to 1 day at 256 vnodes. At the shipped num_tokens 16 a skip message is about 1 KB, so about 100 MB. The cap is a fixed number that does not scale with the heap, and cassandra-env.sh defaults give a 1-8 GB heap. Reaching the cap needs about 1.2 repair commands per second for a day from automation. Plain subrange repairs carry 1 range, so the large entries need the skip, preview or failure paths. This is a moderate clue, not a strong one.

## OC-627

**Case file:** `parent_repair_status_cache_size-ActiveRepairService-repairStatusByCmd--autonomous` (order 127) · **Agent:** guided · **Patterns:** CP-2, CP-8, CP-14

**Summary:** ActiveRepairService.repairs (CoordinatorState) and participates (ParticipateState) caches (ActiveRepairService.java:250-260), count-capped by repair_state_size = 100000 with repair_state_expires = 3d (Config.java:957-958). This is another constraint, named in this case's A4 as the other consumer

Both are count caps with no byte bound, and they keep finished repairs for 3 days, three times longer than the status cache. Each CoordinatorState keeps: the RepairOption range HashSet (RepairOption.java:295, filled with all local or primary ranges at StorageService.java:4780-4795); NeighborsAndRanges; a SessionState per common range with a JobState per table (SessionState.java:41-47); the Result message, the same unbounded string as candidate 1 (Completable.java:68-79), which stays reachable after the 1-day status entry expires; and a List<ColumnFamilyStore> (CoordinatorState.java:53), which keeps a dropped table's store reachable for 3 days. ParticipateState on every replica keeps its ranges, table IDs and per-job validation and sync states (ParticipateState.java:45-62, 155-156). Rough size at the defaults, with 256 vnodes: about 256 Range objects at roughly 100 B each (about 25 KB), plus the 11 KB message, plus session and job state, so about 35 KB or more per coordinator entry. Times 100000, that is about 3.5 GB. At num_tokens 16 it is a few KB per entry, a few hundred MB. That sits on the same heap as candidate 1. Not measured: the stage-4 run pinned repair_state_size to 10 to isolate the status cache. This belongs to the repair_state_size case if one exists.

## OC-628

**Case file:** `max_framed_payload_size-flusher-normal_chunk_size--autonomous` (order 132) · **Agent:** autonomous · **Patterns:** —

**Summary:** Outbound CQL response frames queued in Netty's channel outbound buffer for a client that reads slowly or not at all (v5 frames from the networking BufferPool, which overflow to ByteBuffer.allocateDirect; v3/v4 envelopes from CBUtil.allocator)

Flusher.flushLargeMessage loops until the whole response body is copied into frames of about 128 KiB and writeAndFlushes each one (Flusher.java:163-206). FlushBuffer.finish does the same for small responses (Flusher.java:294-314). Nothing in transport/ checks channel writability: WriteBufferWaterMark(8 KiB, 32 KiB) is set at PipelineConfigurator.java:139 and nothing reads it. The only setAutoRead calls are inbound rate/queue backpressure (PreV5Handlers.java:224,236). The inbound bytes-in-flight reserves are given back when the response is handed to Netty, not when it reaches the socket (CQLMessageHandler.java:500-511, called from Flusher.flushWrittenChannels :246-250). So per-IP and global in-flight limits count only the small request bytes. Rate limiting is off by default (Config.java:299). hasQueueCapacity looks only at the execution queue age (Dispatcher.java:342-348). A client can therefore pipeline many small SELECTs that each return a large value or page, never read, and the server keeps every response frame off-heap. The pooled part stops at networking_cache_size, default min(128 MiB, heap/16) (DatabaseDescriptor.java:573-574). Past that, every frame is an unpooled allocateDirect with no total limit (BufferPool.java:233-239, 904-923). MaxDirectMemorySize is not set by default (conf/jvm-server.options:174 commented out), so direct memory is capped only by the heap size. With LZ4 every full frame also takes a second unpooled buffer of 131601 B (FrameEncoderLZ4.java:76-77). Size: about response bytes x pending responses, x1.0 at K=131060. Stage 4 measured 125.6 MiB held for 32 x 4 MiB and 253.7 MiB for 64 x 4 MiB behind one stalled reader on one connection, with no limit reached. About 2,000 pending 4 MiB responses (or fewer, larger pages; many connections allowed, native_transport_max_concurrent_connections unlimited) reach an 8 GiB direct limit at an 8 GiB heap, which gives OutOfMemoryError: Direct buffer memory.

## OC-629

**Case file:** `max_framed_payload_size-flusher-normal_chunk_size--autonomous` (order 132) · **Agent:** autonomous · **Patterns:** —

**Summary:** Inbound multi-frame (large, > ~128 KiB) CQL v5 request frame buffers in the networking BufferPool, never returned after the request is processed

For each intact frame of a large message, AbstractMessageHandler.LargeMessage.onIntactFrame keeps frame.contents.sliceAndConsume(frameSize).share() (AbstractMessageHandler.java:572). The slice increments the owner's refcount (ShareableBytes.java:150-166). The buffer goes back to BufferPools.forNetworking() only when that count reaches 0 (ShareableBytes.java:139). CQLMessageHandler.LargeMessage.onComplete calls processRequest(assembleFrame()) (CQLMessageHandler.java:833-834). assembleFrame wraps the ByteBuffers in Unpooled.wrappedBuffer and retains only that wrapper (:762-771). Envelope release (:503) therefore never releases the ShareableBytes. releaseBuffers is called only on the corrupt/abort paths (:812, :841). The internode handler does release them (InboundMessageHandler.java:508). Stage 4 saw this at runtime without tracing it: after 64 v5 prepared inserts of 4 MiB, the networking pool UsedSize stayed at 268,518,368 B (64 x 4 MiB + 81 KiB) for about 6 min until restart. A node that served no writes read 0. Size: every large v5 request leaks its full size, up to native_transport_max_message_size (default min(max_mutation_size, in-flight limits), DatabaseDescriptor.java:3237-3244, i.e. ~16 MiB). Pooled chunks stay pinned for the life of the process, so about 32 x 4 MiB writes use up the default 128 MiB networking_cache_size for good. After that, every networking allocation (CQL in/out frames, internode frames) becomes unpooled allocateDirect. The leaked overflow buffers are never put() back (BufferPool.java:241-247), so their native memory is freed only when GC collects the DirectByteBuffer, and the UsedSize/OverflowSize metrics climb without limit. This could combine with candidate 1, or end in direct-memory OOM when leaked buffers reach the old generation faster than they are collected. The permanent part alone is bounded at about networking_cache_size.

## OC-630

**Case file:** `max_framed_payload_size-flusher-normal_chunk_size--autonomous` (order 132) · **Agent:** guided · **Patterns:** CP-5, CP-6, CP-3, CP-4, CP-7, CP-12

**Summary:** Outbound CQL v5 response frames held in each native-transport channel's Netty outbound buffer, as networking BufferPool slices plus unpooled allocateDirect overflow, when the client reads slowly or not at all

MAX_FRAMED_PAYLOAD_SIZE (K=131060, Flusher.java:47-49) only sets how big each frame is. flushLargeMessage loops until the whole response body has been framed and calls writeAndFlush for every frame (Flusher.java:170-198, 201-206). Small responses are batched the same way (FlushBuffer, Flusher.java:294-314). Nothing in transport/ checks channel writability: the only watermark, WriteBufferWaterMark(8 KiB, 32 KiB) at PipelineConfigurator.java:139, is never read. The inbound limits (native_transport_max_request_data_in_flight[_per_ip], receive_queue_capacity 1 MiB) count request bytes and give them back when the response is handed to the flusher (CQLMessageHandler.java:500-511, Flusher.java:249-250), before the frames reach the client. So a client can keep sending small SELECTs and the node keeps every framed response. networking_cache_size (default min(128 MiB, heap/16), DatabaseDescriptor.java:573-574) caps only the pooled part. Past it, allocateMoreChunks returns null (BufferPool.java:443-450) and buffers become unpooled overflow with no total limit. With LZ4 negotiated, every full frame's compressed output is 12+maxCompressedLength(K)=131601 B, more than NORMAL_CHUNK_SIZE, so it is always unpooled allocateDirect (FrameEncoderLZ4.java:76-77). The whole response body is also built in the CBUtil direct arena before framing (Message.java:367,392). Defaults: native_transport_idle_timeout 0 (Config.java:139) and max_concurrent_connections -1 (Config.java:289). Measured in stage 4: 32 x 4 MiB responses behind one stalled v5 connection kept 125.6 MiB in the networking pool (64 responses: 2.02x), with only 2.4 MiB in kernel Send-Q. With the pool capped at 32 MiB, 93.7 MiB went to overflow. The only bound is MaxDirectMemorySize: about 8 stalled connections x 32 pending 4 MiB responses reach 1 GiB.

## OC-631

**Case file:** `max_framed_payload_size-flusher-normal_chunk_size--autonomous` (order 132) · **Agent:** guided · **Patterns:** CP-14, CP-10, CP-8

**Summary:** Inbound multi-frame (larger than about 128 KiB) CQL v5 request frame buffers (ShareableBytes slices of networking BufferPool buffers) that are never released back to the pool after a large request completes normally

For each frame of a large message, AbstractMessageHandler.LargeMessage.onIntactFrame keeps frame.contents.sliceAndConsume(..).share(), which retains the owner buffer (net/AbstractMessageHandler.java:572, net/ShareableBytes.java:162-167). On normal completion, CQLMessageHandler.LargeMessage.onComplete calls processRequest(assembleFrame()) (CQLMessageHandler.java:822-834). assembleFrame wraps the nio buffers in Unpooled.wrappedBuffer and calls retain (CQLMessageHandler.java:762-771). Neither this path nor the later Envelope release (release(FlushItem), CQLMessageHandler.java:500-505) calls releaseBuffers / ShareableBytes.release. releaseBuffers runs only on corrupt, expired or abort (CQLMessageHandler.java:808-846), and ShareableBytes.doRelease is the only path that does BufferPools.forNetworking().put (ShareableBytes.java:~125-139). Internode does release: InboundMessageHandler.java:360-381 and 508. Measured in stage 4 (stated there as unverified and untraced): after 64 v5 prepared inserts of 4 MiB, the node's networking BufferPool UsedSize stayed at 268,518,368 B (64 x 4 MiB + 81 KiB) and Size at 264 MiB of macro chunks, across 9 reads and about 6 minutes until restart. A JVM that served no such writes read 0. At defaults the pooled regions stay pinned for good, up to networking_cache_size = min(128 MiB, heap/16), because a chunk with an unreleased region is never recycled. After that, every networking allocation, including internode frames that share forNetworking(), falls to unpooled allocateDirect, freed only by GC. The UsedSize/OverflowSize metrics then grow without limit. That is about 128 MiB of direct memory lost per node plus GC-driven direct churn after a few dozen 4 MiB writes. It adds to the CP-8 direct-memory budget.

## OC-632

**Case file:** `native-write-buffer-water-mark-initializechannel-pendingoutboundbytes--autonomous` (order 133) · **Agent:** autonomous · **Patterns:** —

**Summary:** Response bytes queued in Netty's ChannelOutboundBuffer on a CQL native-transport connection whose client keeps sending requests but stops reading (v4: CBUtil.allocator pooled direct ByteBufs from Envelope.Encoder; v5: FrameEncoder.Payload buffers from BufferPools.forNetworking(), which overflows to plain ByteBuffer.allocateDirect once its 128 MiB pool is used)

The 8 KiB/32 KiB WRITE_BUFFER_WATER_MARK (PipelineConfigurator.java:139) only flips Channel.isWritable(); no code in src/java/org/apache/cassandra/transport reads writability (grep for writab/watermark finds only line 139). Flusher writes without a check (Flusher.java:145 v4 write, :205 v5 writeAndFlush) and then releases the request's in-flight accounting (Flusher.java:250 -> PreV5Handlers.java:110 endpointPayloadTracker.release and :129 unpauseConnection; CQLMessageHandler.java:504-509), so native_transport_max_request_data_in_flight[_per_ip] and receive_queue_capacity count only request bytes and keep the server reading. idle timeout defaults to 0ms/off (Config.java:139), connections are unlimited (-1, Config.java:289-290), v5 networking pool overflows to allocateDirect (BufferPool.java:233-238, DatabaseDescriptor.java:573-574). Per connection, held bytes = requests sent x response size (+~192 B Netty overhead each); response size is up to an unpaged partition (max_value_size 256 MiB per cell). Stage 4 measured it: 1.05-67.2 MB pending in the unit tier regardless of a 32 KiB/1 MiB/64 MiB mark, and +336 MiB NMT Other (heap flat) on a real node from ONE connection sending 256 x 1 MiB SELECTs at 100/s. At defaults MaxDirectMemorySize = 1/4 RAM capped ~7.75 GiB (cassandra-env.sh:61-66,139-158), e.g. 4 GiB on a 16 GiB host: ~4,000 unread 1 MiB responses (~40 s from one slow/stalled client at 100 req/s, faster with more connections or pipelining) exhaust direct memory -> OutOfDirectMemoryError / OutOfMemoryError: Direct buffer memory for every connection and internode use.

## OC-633

**Case file:** `native-write-buffer-water-mark-initializechannel-pendingoutboundbytes--autonomous` (order 133) · **Agent:** guided · **Patterns:** CP-6, CP-5, CP-3, CP-4, CP-7, CP-8

**Summary:** CQL native-transport response buffers queued in Netty's ChannelOutboundBuffer on a client channel that has stopped reading. In v4 these are the Envelope.Encoder header and body ByteBufs from CBUtil.allocator, a pooled direct allocator (CBUtil.java:59-60, Envelope.java:503-512). In v5 they are FrameEncoder payloads from BufferPools.forNetworking() (net/FrameEncoder.java:32, Flusher.java:205/313), which falls back to unpooled ByteBuffer.allocateDirect once the 128 MiB networking pool is used up (BufferPool.java:233-239).

The 8 KiB/32 KiB WriteBufferWaterMark at PipelineConfigurator.java:139 is the only writability reference anywhere in transport/ (checked with grep). No handler consumes isWritable() or channelWritabilityChanged. Flusher writes and flushes with no writability check: processUnframedResponse at Flusher.java:145, writeAndFlush at :205. Flusher then releases each FlushItem at :249-250. That release returns only the REQUEST bytes to the per-channel, per-endpoint and global in-flight reserves and re-enables autoRead (PreV5Handlers.java:99-112). Responses are never charged, so the server keeps reading ~60-byte requests and keeps queuing full responses. The only read pauses are on inbound bytes, the rate limit and queue time (PreV5Handlers.java:200-237); the rate limit ships off (Config.java:299). The idle timeout ships at 0ms (off, Config.java:139) and would not fire anyway for a client that keeps sending. There is no write timeout. Connections are unlimited (native_transport_max_concurrent_connections and _per_ip = -1, Config.java:289-290). Response size is bounded only by paging, which the client chooses, and unpaged queries are allowed. Nothing refuses before Netty's OutOfDirectMemoryError / MaxDirectMemorySize. MaxDirectMemorySize defaults to 1/4 of RAM, capped at about 7.75 GiB (cassandra-env.sh:58-66), and is shared with the chunk cache, the networking pool and internode traffic. Stage-4 measurement (results.md section 4.1): pending bytes = K*(R+192) and were byte-identical at marks of 32 KiB, 1 MiB and 64 MiB. Unit tier: 67 MB from 256 x 256 KiB responses. Real node: NMT Other rose +336 MiB for K=256 unpaged 1 MiB responses on ONE connection, heap flat, released only on drain. Rough size at defaults: one non-reading client sending ~2,000 unpaged 1 MiB SELECTs (20 s at 100/s, about 120 KB of requests) queues about 2 GiB, which is the default direct limit on an 8 GiB host. A few such connections reach the 7.75 GiB maximum. It is reachable after login by any client that stops reading its socket (slow or stalled consumer, or deliberate).

## OC-634

**Case file:** `default_max_capacity-protocolversiontracker-capacity--autonomous` (order 134) · **Agent:** autonomous · **Patterns:** —

**Summary:** Cumulation buffer of each pre-STARTUP native-transport connection (InitialConnectionHandler's Envelope.Decoder)

Before STARTUP, InitialConnectionHandler.java:67-71 calls Envelope.Decoder.decode, which returns null until the whole body has arrived (Envelope.java:441-442). The only size check is the frame-size limit, MAX_TOTAL_LENGTH = native_transport_max_frame_size, 16 MiB by default (Envelope.java:197, :428-438; Config.java:285). Netty's ByteToMessageDecoder keeps the partial envelope on the heap or in direct memory. Nothing charges these bytes: the per-IP and global in-flight limits are only taken at STARTUP (InitialConnectionHandler.java:111). Connections are unlimited by default (native_transport_max_concurrent_connections and _per_ip are -1, cassandra.yaml:1048,1052; Config.java:289). The idle timeout is off by default (Config.java:139, 0ms), so a client that sends a header declaring a body just under 16 MiB and then trickles bytes keeps the buffer indefinitely. Size: up to 16 MiB per connection; about 256 such connections hold 4 GiB and 64 hold 1 GiB. This may duplicate an existing candidate about pre-login partial envelopes.

## OC-635

**Case file:** `default_max_capacity-protocolversiontracker-capacity--autonomous` (order 134) · **Agent:** autonomous · **Patterns:** —

**Summary:** ClientResourceLimits.PER_ENDPOINT_ALLOCATORS, one entry per client IP whose reference count is never released after a failed or repeated v5 STARTUP

For a v5+ STARTUP, InitialConnectionHandler.java:111 takes a reference with getAllocatorForEndpoint (ClientResourceLimits.java:50-60, refCount+1) and :119 calls allocate(bodySize). Both are released only in the success branch of the write listener (:124-125, then resourceProvider.release on close, PipelineConfigurator.java:308). The failure branch (:127-139) releases neither. That branch runs when the client resets the connection right after sending STARTUP, so the STARTUP reply cannot be written. The same leak happens when a second STARTUP is pipelined on one connection: the extra reference is taken at :111, and the second configureModernPipeline call fails at pipeline.remove(ENVELOPE_ENCODER) (PipelineConfigurator.java:331). The map entry is removed only when refCount drops back to 0 (ClientResourceLimits.java:174-178), so the entry for that IP stays forever and the map has no cap or expiry. This is the uncapped twin of the tracker's per-IP history. Each entry holds an Allocator, an AtomicInteger, a ResourceLimits.Concurrent, an EndpointAndGlobal, a WaitQueue with a ManyToOneConcurrentLinkedQueue, a CHM node and an Inet address: roughly 250-300 B. That makes about 250-300 MB per 1 M distinct client IPs. Reaching that needs IPv6 or a very large address pool, so this is a weak clue at defaults. The leaked STARTUP bytes also stay counted against the per-IP and global in-flight limits. That is a counter leak, which over-throttles rather than using memory.

## OC-636

**Case file:** `default_max_capacity-protocolversiontracker-capacity--autonomous` (order 134) · **Agent:** guided · **Patterns:** CP-7, CP-8, CP-6

**Summary:** Live native-transport connections and their per-connection state: Server.ConnectionTracker.allChannels / event groups (Server.java:284-302), each connection's Netty channel + pipeline, ServerConnection/ClientState, and per-IP Allocator in ClientResourceLimits.PER_ENDPOINT_ALLOCATORS (ClientResourceLimits.java:44,50-60). Named by this case only in A4 as 'other consumers' outside DEFAULT_MAX_CAPACITY.

The case's own constraint is not a clue: ProtocolVersionTracker caps each of 6 Caffeine caches at maximumSize(100) (ProtocolVersionTracker.java:36,51), stage 4 confirmed caps on both tiers (44.8 KB at the cap vs 2.58 MB uncapped at 20k IPs), and the measured transient overshoot before Caffeine maintenance drains is bounded (~16k entries, about 2-2.5 MB on a 40-core node), so it is not an OOM candidate. The clue is next to it: nothing caps how many live client connections there are. native_transport_max_concurrent_connections and _per_ip ship as -1 = unlimited (Config.java:289-290, conf/cassandra.yaml:1048,1052; ConnectionLimitHandler enforces them only when set). Each connection that finishes STARTUP adds itself to allChannels (Server.java:298) and holds Netty channel/pipeline objects, a ServerConnection with ClientState, and while it has requests in flight a per-IP Allocator. The only stop is the OS fd limit, which Cassandra's install docs recommend setting to about 1M. Rough size: several KB to ~10 KB of heap per idle authenticated or pre-auth connection, so ~10^5-10^6 connections from many clients or IPs come to about 1-10 GB, against a default heap of at most 8 GB. Nothing refuses before the JVM's error. Likely the same mechanism as existing native-connection candidates (e.g. the per-connection frame-buffer row); phase 2 may mark it duplicate. Not a candidate, for the record: ConnectionTracker.send (Server.java:313-325) writeAndFlush's events to registered channels with no writability check (CP-5 shape). Events are ~100 B, though, and fire only on topology or schema changes, so no reachable rate gets near GB.

## Extension batch 1 of 2026-11-24, orders 116 and 125: stage 5 of 2026-11-25, chunk 1

Stage 5 for the two extension-set case files whose stage 4 ran on `ms0640` on 2026-11-25: 116 `maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes--autonomous` and 125 `flushhighwatermark-outboundconnectionsettings-flushingbytes--autonomous`. One autonomous and one guided agent per case. 7 candidates, `OC-637`–`OC-643` (autonomous 4, guided 3), all open. Each section gives the agent's closing-JSON holder (Summary) and details, then its row text. All seven repeat holders already listed (the `CQLSSTableWriter` unsorted buffer of orders 114/115/117, and the internode outbound send queue, phase-2 B6's holder); they carry "(likely same holder as OC-n)" and are filed as written, nothing closed. Every read found at least one candidate.

## OC-637

**Case file:** `maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes--autonomous` (order 116) · **Agent:** autonomous · **Patterns:** —

**Summary:** SSTableSimpleUnsortedWriter Buffer -> PartitionUpdate.Builder MutableDeletionInfo RangeTombstoneList (range/slice DELETEs) (likely same holder as OC-598)

add(RangeTombstone) is not overridden by the unsorted writer's builder, so range tombstones from clustering-prefix or slice DELETEs are never counted (only a ~26 B header per new key) and never trigger maybeSync(); RangeTombstoneList grows without limit until close(). ~250-300 B heap per non-overlapping range; ~10 M ranges ~2.5-3 GB regardless of maxSSTableSizeInMiB (default 128). SSTableSimpleUnsortedWriter.java:85-91,121-133; PartitionUpdate.java:941-944; DeleteStatement.java:84,123; CQLSSTableWriter.java:289-297; MutableDeletionInfo.java:115-121; RangeTombstoneList.java:60-63,680-683

**Row text (agent output):**

**Range deletions are never counted or checked.** A `DELETE` with a clustering prefix (`DELETE FROM t WHERE k=? AND c1=?` on a table with 2+ clustering columns) or a clustering slice (`... AND c > ? AND c < ?`) goes to `PartitionUpdate.Builder.add(RangeTombstone)`, which the unsorted writer's anonymous builder does not override (it overrides only `add(Row)`), so neither `countRow` nor `maybeSync()` runs. The tombstone goes into the partition's `MutableDeletionInfo` → `RangeTombstoneList` (four parallel arrays of `ClusteringBound` start/end, `markedAt`, deletion time), which grows with no limit. `currentSize` grows only by one partition header (~26 B) the first time a key is seen, so with all deletions in one partition the counter stays near 26 B for ever. Non-overlapping ranges are kept as separate entries (overlapping ones merge). Heap per entry ≈ 2 bounds × (bound object + `ByteBuffer[]` + `HeapByteBuffer` 48 B + `byte[]`) + array slots ≈ 250–300 B, none counted. Everything stays in one `Buffer` until `close()`. Size at the default 128 MiB knob: unbounded by the knob; ~10 M range deletes (a bulk export of row-range deletions) ≈ 2.5–3 GB of heap. The knob can't cap this even at 1 MiB. Where: `io/sstable/SSTableSimpleUnsortedWriter.java:121-133` (only `add(Row)` counted/checked), `:85-91` (header counted once per key, no check); `db/partitions/PartitionUpdate.java:941-944` (`add(RangeTombstone)` → `deletionInfo.add`); `cql3/statements/DeleteStatement.java:84` (clustering-prefix delete → range tombstone), `:123` (slice delete); `io/sstable/CQLSSTableWriter.java:289-297` (slice path calls `addUpdateForKey(writer.getUpdateFor(key), slice, …)`); `db/MutableDeletionInfo.java:115-121`; `db/RangeTombstoneList.java:60-63` (storage arrays), `:680-683` (grow by factor, no cap)

## OC-638

**Case file:** `maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes--autonomous` (order 116) · **Agent:** autonomous · **Patterns:** —

**Summary:** SSTableSimpleUnsortedWriter Buffer (TreeMap<DecoratedKey, PartitionUpdate.Builder>) under partition-level DELETEs (likely same holder as OC-598)

getUpdateFor counts ~26 B per new partition but never calls maybeSync(); DELETE FROM t WHERE k=? only calls addPartitionDeletion, so no hand-off happens until close() (stage 4 Udel: 0 hand-offs at 12.4 x a 1 MiB limit). ~300-350 B heap per key (TreeMap entry, DecoratedKey, builder, MutableDeletionInfo, BTree.Builder); ~10 M deletes ~3-3.5 GB at any knob value. SSTableSimpleUnsortedWriter.java:85-91,106-111,126-131,136-139; DeleteStatement.java:72; PartitionUpdate.java:936-939,988-991

**Row text (agent output):**

**Partition-level DELETEs are counted but never checked** (confirmed at stage 4: Udel, 500,000 deletes, 0 hand-offs, counted 12.4 × a 1 MiB limit). `DELETE FROM t WHERE k=?` calls only `addPartitionDeletion`, and `getUpdateFor` adds a ~26 B header to `currentSize` without calling `maybeSync()`. Each key leaves a `TreeMap` entry (~40 B) + `BufferDecoratedKey` + token + key `HeapByteBuffer`/`byte[]` (~120 B) + the anonymous `PartitionUpdate.Builder` (~50 B) + `MutableDeletionInfo` and `DeletionTime` (~50 B) + a `BTree.Builder` with an `Object[4]` (~70 B) ≈ 300–350 B of heap, all kept in one `Buffer` until `close()`. At any knob value: 10 M partition deletes ≈ 3–3.5 GB of heap, enough to OOM a client with a 1–2 GiB heap. The same holds for any statement that touches a new partition without adding a row (for example a slice delete on a new key, clue 1). Where: `io/sstable/SSTableSimpleUnsortedWriter.java:85-91` (count, no check), `:106-111` (check only from `add(Row)`, `:126-131`), `:136-139` (only `close()` syncs); `cql3/statements/DeleteStatement.java:72`; `db/partitions/PartitionUpdate.java:936-939`, `:877` (per-key `BTree.Builder`, `rowBuilder(4)` at `:988-991`); stage 4 `results.md` §4.1 Udel row

## OC-639

**Case file:** `maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes--autonomous` (order 116) · **Agent:** autonomous · **Patterns:** —

**Summary:** SSTableSimpleUnsortedWriter Buffer rows/cells (BTreeRow, BufferCell, HeapByteBuffer) vs serialized-size count (likely same holder as OC-601)

currentSize counts serialized bytes (countRow, :96-104); a fixed-length int cell serializes to ~5 B but takes ~104 B on heap, and stage 4 measured ~300-330 B uncounted heap per row. For ~25 B rows heap ~13x the count: default 128 MiB -> ~1.7 GB per buffer, two buffers live (SynchronousQueue hand-off + DiskWriter) ~3.4 GB, against the javadoc's 'reasonable for a 1GiB heap'; up to ~20x for wide tables of small fixed-length columns. SSTableSimpleUnsortedWriter.java:68,96-110,153-178,206-226; Cell.java:254-304; BufferCell.java:35-43; CQLSSTableWriter.java:395,556,676-680

**Row text (agent output):**

**The limit counts serialized bytes, while heap per buffered item is a fixed overhead of a few hundred bytes, so for small rows or cells heap is many times the knob.** `countRow` adds the serialized row size. A fixed-length cell (int, bigint, uuid, timestamp) serializes to 1 flag byte + value, with no length or timestamp when it uses the row timestamp: an `int` cell = 5 B. On heap the same cell is a `BufferCell` (~40 B) + `HeapByteBuffer` (48 B) + `byte[4]` (16 B) ≈ 104 B, about 20×. Each row also carries a `BTreeRow`, its cell `Object[]`, `LivenessInfo`, and a clustering with its own `ByteBuffer`s. Stage 4 measured ≈ 300–330 B of uncounted heap per 1 KiB row (r = 1.15–1.24 × L at ~1,067 counted B/row, U4/U16/U64), so a ~25 B row (`k int, c int, v int`) takes ~325 B of heap, ≈ 13× its count. At the default 128 MiB (also forced when the user passes 0 or a negative value): ~5.4 M such rows per buffer ≈ 1.7 GB of heap. Up to two buffers are live (one being written by `DiskWriter`, one full and blocked in `put`), so ≈ 3.4 GB. Wide tables of small fixed-length columns go towards 20×, ≈ 2.5 GiB per buffer. The builder's javadoc says the default "should be reasonable for a 1GiB heap". That holds for 1 KiB rows (stage 4: ≈ 158 MiB per buffer) but not for small rows. The comment at `:98-102` admits the count is "closer to the serialized value" while the buffer takes "a lot more space in memory". Where: `io/sstable/SSTableSimpleUnsortedWriter.java:96-104` (`countRow` = `UnfilteredSerializer.serializedSize`), `:110` (check against serialized count), `:68` + `:153-178` + `:206-226` (two buffers live: `SynchronousQueue` hand-off while `DiskWriter` writes the previous one); `db/rows/Cell.java:254-304` (cell serialization: flags, optional timestamp, value size omitted for fixed-length types); `db/rows/BufferCell.java:35-43` (per-cell heap fields); `io/sstable/CQLSSTableWriter.java:395`, `:556`, `:676-680` (128 MiB default, also for non-positive input; "reasonable for a 1GiB heap"); stage 4 `results.md` §4.1 (U4/U16/U64 r values)

## OC-640

**Case file:** `maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes--autonomous` (order 116) · **Agent:** guided · **Patterns:** CP-1, CP-3, CP-8, CP-7

**Summary:** SSTableSimpleUnsortedWriter buffer (TreeMap<DecoratedKey, PartitionUpdate.Builder>) of CQLSSTableWriter, unsorted mode, two buffers live (likely same holder as OC-597)

Counter charges serialized size (SSTableSimpleUnsortedWriter.java:89, :103) against a fixed default 128 MiB (CQLSSTableWriter.java:395, :676-680); held heap per row adds ~160-260 B of objects (stage 4: r = 1.15-1.24 x L for 1 KiB rows), i.e. ~10-14x counted for ~20 B narrow rows; values not copied (Constants.java:483-489, UpdateParameters.java:159-173). sync() resets the counter at hand-off while the DiskWriter still holds the buffer (:153-161, :216-225), so 2 buffers are live: ~2.6-3.6 GiB heap at the default for a narrow-row bulk load vs the javadoc's 1 GiB heap (CQLSSTableWriter.java:549-562); per writer, no cap across writers in one JVM.

**Row text (agent output):**

**Bulk-writer buffer counts serialized bytes, heap holds ~10–14× that for narrow rows, and two buffers are live.** `SSTableSimpleUnsortedWriter` charges `serializedSize` per partition and row (`SSTableSimpleUnsortedWriter.java:89`, `:103`) against the fixed default 128 MiB (`CQLSSTableWriter.java:395`, `:676-680`), while each buffered row holds `BTreeRow` + `Clustering` + `BufferCell` + `LivenessInfo` + value `ByteBuffer` (not copied: `Constants.java:483-489`, `UpdateParameters.java:159-173`) and each partition a `TreeMap` entry, `DecoratedKey`, builder and `MutableDeletionInfo`. Stage 4 measured ≈ 160–260 B heap overhead per row (r = 1.15–1.24 × L for 1 KiB values); for a ≈ 20 B serialized row (`k bigint, c int, v int`) that is ≈ 10–14× counted. `sync()` resets the counter at hand-off (`:153-161`) while the `DiskWriter` still holds the full buffer (`:216-225`), so two full buffers are live. At the default: ≈ 2 × 128 MiB × 10–14 ≈ **2.6–3.6 GiB** of heap for a narrow-row bulk load, against the javadoc's "reasonable for a 1GiB heap" (`CQLSSTableWriter.java:549-562`); per writer instance, with no cap over several writers in one JVM. The source itself warns the count "will take a lot more space in memory" (`:98-102`).

## OC-641

**Case file:** `maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes--autonomous` (order 116) · **Agent:** guided · **Patterns:** CP-10, CP-6, CP-1, CP-12

**Summary:** SSTableSimpleUnsortedWriter buffer on the DELETE paths (partition deletions and range tombstones) (likely same holder as OC-598)

The limit check (:110) is reached only from add(Row) (:126-131); partition deletes go through getUpdateFor (:81-94, header counted, no maybeSync) + addPartitionDeletion (DeleteStatement.java:69-72), clustering-prefix and slice deletes through add(RangeTombstone) (DeleteStatement.java:80-84, :116-124; PartitionUpdate.java:941-944), counted 0 B. A delete-only bulk load buffers all input until close(), bounded only by OutOfMemoryError; stage 4 confirmed 12.4 x L counted with 0 hand-offs. ~350-400 B held per partition delete, ~250 B per range tombstone (RangeTombstoneList): ~10 M partition deletes ~3.5-4 GiB.

**Row text (agent output):**

**Delete-only bulk loads never reach the buffer check; range tombstones are not even counted.** The check (`SSTableSimpleUnsortedWriter.java:110`) runs only from `add(Row)` (`:126-131`). A partition delete calls only `getUpdateFor` (`:81-94`, header charged, no `maybeSync`) and `addPartitionDeletion` (`DeleteStatement.java:69-72`); a clustering-prefix or slice delete calls `add(RangeTombstone)` (`DeleteStatement.java:80-84`, `:116-124`; `PartitionUpdate.java:941-944`), charged 0 B. So a DELETE-only `CQLSSTableWriter` buffers its whole input until `close()` regardless of the knob; only the JVM's `OutOfMemoryError` stops it. Stage 4 confirmed it (500,000 partition deletes: counted 13.0 MB = 12.4 × a 1 MiB limit, 0 hand-offs, one SSTable). Held ≈ 350–400 B per partition delete (map entry, key, token, builder, deletion info) and ≈ 250 B per range tombstone (`RangeTombstoneList` bounds and arrays, `RangeTombstoneList.java:56-66`): ≈ 10 M partition deletes ≈ **3.5–4 GiB**, or ≈ 4 M range deletes in one partition ≈ 1 GiB of heap with counted size ≈ 0, past a 1 GiB heap the javadoc deems enough.

## OC-642

**Case file:** `flushhighwatermark-outboundconnectionsettings-flushingbytes--autonomous` (order 125) · **Agent:** autonomous · **Patterns:** —

**Summary:** OutboundMessageQueue (on-heap outbound send queue per OutboundConnection, behind the flushHighWaterMark stop) (likely same holder as OC-168 (closed: covered by B6))

flushHighWaterMark only stops serialization (OutboundConnection.java:854-859); the backlog stays on heap as Message objects, bounded only by send-queue capacity counted in serialized bytes at current_version (OutboundConnection.java:325-356, 1045-1048), while the heap holds the object graph plus a cached serialized byte[] copy per mutation < 1 MB (Mutation.java:439-463, StorageProxy.java:1501), so heap >= ~2x counted bytes (more for small-cell rows); per-link 4 MiB x 3 links x peers sits outside the 128 MiB endpoint / 512 MiB global reserves (OutboundConnection.java:383-433, Config.java:250-254): ~1.7 GiB counted at 100 peers, >= 3.4 GiB heap at 2x, vs default heap 1/2 RAM; bounded in practice by mutation expiry at write_request_timeout 2 s with prune-on-add (OutboundMessageQueue.java:88-95), so filling needs ~66 MB/s per slow peer; stage 4 saw 45-132 MiB backlog and back-to-back G1 old-gen GCs at a 2 GiB heap

**Row text (agent output):**

**The on-heap outbound send queue behind the flush mark.** `flushHighWaterMark` only limits how much of a backlog is serialized off-heap (about 64–128 KiB per small/urgent connection, stage-4 unit tier: caps). Everything else stays in `OutboundMessageQueue` as live `Message` objects on the heap. The only bound on them is the send-queue capacity, which is counted in **serialized bytes at `current_version`** (`canonicalSize`), not in heap bytes. The heap actually holds the full object graph (for a `Mutation`: `PartitionUpdate`, rows, cells, value buffers) **plus** a cached `byte[]` copy of its serialization. The coordinator forces that copy for every mutation under 1 MB before sending. So the heap held is at least about 2× the counted bytes, and much more for rows of many small cells, where each cell is tens of bytes of objects but a few bytes on the wire. The capacity is also not one budget. Each link (3 per peer) first takes its own 4 MiB, outside the 128 MiB per-endpoint and 512 MiB global reserves. The send-side total is therefore 512 MiB + peers × 3 × 4 MiB counted. That is ≈ 1.7 GiB counted at 100 peers, or ≥ 3.4 GiB of heap at 2× and more at a realistic ratio, against a default heap of half of RAM (4 GiB on a 8 GiB node, 8 GiB on a 16 GiB node), which memtables (¼ heap) and request state already share. Stage 4 saw this holder at work. With one slow (not stalled) peer, node A held 45–67 MiB of backlog, 132 MiB when the peer was stalled, and ran back-to-back G1 old-generation collections at a 2 GiB heap. What does stop it is message expiry: mutations expire after `write_request_timeout` (2 s), and every enqueue prunes expired messages. Filling the per-endpoint reserve to one slow peer therefore needs about 66 MB/s of outbound mutations to it, and filling the global reserve needs that to several slow peers at once (a slow DC/rack, or GC-paused replicas under a heavy write load). This makes it a reachable but load-dependent clue, not a default-traffic OOM. Where: `net/OutboundConnection.java:325-356` (enqueue: capacity by `canonicalSize`, message kept on heap), `:383-433` (per-link capacity first, reserves only for the excess), `:1045-1048` (`canonicalSize` = serialized size at `current_version`), `:854-859` (the mark only stops serialization; the queue keeps the rest); `net/OutboundMessageQueue.java:88-95, 209-218` (prune of expired messages on add); `db/Mutation.java:78, 439-463` (cached serialized `byte[]` per mutation under `CACHEABLE_MUTATION_SIZE_LIMIT`); `config/CassandraRelevantProperties.java:80` (limit 1 000 000 B); `service/StorageProxy.java:1501` (copy forced before send); `config/Config.java:250-254` (4 MiB / 128 MiB / 512 MiB defaults); `net/Verb.java:116` (MUTATION_REQ expires at `writeTimeout`); `conf/cassandra-env.sh:51-68` (default heap = ½ RAM)

## OC-643

**Case file:** `flushhighwatermark-outboundconnectionsettings-flushingbytes--autonomous` (order 125) · **Agent:** guided · **Patterns:** CP-1, CP-3, CP-4, CP-5, CP-7, CP-8

**Summary:** OutboundMessageQueue of each internode SMALL/URGENT OutboundConnection (deserialized Message objects on heap) — backlog kept on heap by flushHighWaterMark (likely same holder as OC-168 (closed: covered by B6))

Delivery stops serializing at flushingBytes >= 64 KiB (OutboundConnection.java:759-760, 851-859); the rest of the backlog stays on heap as deserialized messages. Bound only by send-queue capacity charged in serialized canonical bytes (:1045-1048, :325-356, :383-420): 4 MiB per link x 3 links per peer outside any global limit (cassandra.yaml:1374-1377) + 128 MiB/endpoint + 512 MiB global reserve; capacity released at kernel hand-off (:866) while write handlers live up to write_request_timeout 2 s. Stage 4: unstalled slow replica held 45-67 MiB, 132 MiB stalled, coordinator in back-to-back G1 old-gen GCs at 2 GiB heap. Defaults: N x 12 MiB + 512 MiB serialized (30 peers ~870 MiB, 100 ~1.7 GiB) x heap/serialized ratio, vs default heap 1/2 RAM (2-4 GiB), shared with receive queues and memtables.

**Row text (agent output):**

**Internode outbound backlog held on heap behind the flush high-water mark.** Once 64 KiB is in flight on a SMALL/URGENT link, delivery stops serializing (`OutboundConnection.java:759-760, 851-859`) and every further message stays in `OutboundMessageQueue` as a deserialized `Message` (mutation, partition update) on the heap. The only bound is the send-queue capacity, charged in canonical **serialized** bytes (`:1045-1048`, `:325-356`, `:383-420`): 4 MiB per link × 3 links per peer, consumed **outside** any endpoint or global limit (yaml `:1374-1377`), plus 128 MiB per endpoint and 512 MiB global reserve. Capacity is returned when a frame reaches the kernel (`:866`), while write handlers stay in `RequestCallbacks` up to `write_request_timeout` 2 s. Stage 4 measured it: a merely slow (not stalled) replica held 45–67 MiB of backlog at ~6 000 op/s with 1 KiB values, 132 MiB per endpoint once stalled, with the coordinator in back-to-back G1 old-gen collections at a 2 GiB heap. Size at defaults: N peers × 12 MiB + 512 MiB serialized (e.g. 30 slow peers ≈ 870 MiB; 100 ≈ 1.7 GiB) × the heap/serialized ratio of the queued objects (≈ 1–2× for 1 KiB values, far more for many tiny cells), against a default heap of ½ RAM (2–4 GiB on 4–8 GiB hosts), shared with the receive-side queues of the same defaults and with memtables.

## OC-644

**Case file:** `writequeue_capacity-put-writequeue--autonomous` (order 64) · **Agent:** autonomous · **Patterns:** —

**Summary:** SSTableSimpleUnsortedWriter.buffer (TreeMap<DecoratedKey, PartitionUpdate.Builder>) under DELETE statements

Partition deletes (DeleteStatement:72 -> PartitionUpdate.Builder.addPartitionDeletion) and range deletes (DeleteStatement:84/:123 -> add(RangeTombstone) -> MutableDeletionInfo/RangeTombstoneList) bypass the only overridden method add(Row) (SSTableSimpleUnsortedWriter:126-131), so countRow and maybeSync (:110) never run; getUpdateFor adds ~22 B per new key (:89) but never checks it. A delete-only CQLSSTableWriter never syncs and keeps every key until close() (:138); ~320 B heap per partition-delete key, ~3.3 M keys fill a 1 GiB heap, 10 M ~3.2 GiB, independent of the 128 MiB default; range tombstones ~250-300 B each, uncounted.

**Row text (agent output):**

**Deletes are never counted and never trigger a sync, so a delete-only writer buffers its whole input until `close()`.** The only call to the buffer-size check is `maybeSync()` inside the anonymous `PartitionUpdate.Builder.add(Row)` override (:126-131 → :110). A `CQLSSTableWriter` built with `using("DELETE FROM t WHERE k = ?")` (a supported statement; `using` accepts INSERT/UPDATE/DELETE, and `CQLSSTableWriterTest` uses partition, row and range deletes) reaches `updateBuilder.addPartitionDeletion(...)` (DeleteStatement:72), and a range delete (`... AND c >= ?`, or a slice) reaches `updateBuilder.add(RangeTombstone)` (DeleteStatement:84, :123). Neither is overridden by the writer, so neither calls `countRow` or `maybeSync`. For partition deletes, `getUpdateFor` adds only ~22 B per new key to `currentSize` (:89: 16 B table id + key + flags) but never compares it with the limit; for range deletes on an existing key nothing is added at all, and the `RangeTombstoneList` keeps growing (MutableDeletionInfo:115-121, RangeTombstoneList:143). So `sync()` (:153) is never reached, `writeQueue` (:68/:170) never sees a buffer, and the single `Buffer` (a `TreeMap`, :204) keeps every key until `close()` (:138). Heap per partition-delete key ≈ 320 B (`DecoratedKey` + token + key `ByteBuffer` ≈ 120 B, `TreeMap.Entry` 40 B, builder subclass ≈ 48 B, `MutableDeletionInfo` + `DeletionTime` ≈ 48 B, `BTree.Builder` + `Object[4]` ≈ 64 B; same order as the ≈ 490 B per-row non-value overhead stage 4 measured, see #2). A bulk purge of ~3.3 M keys fills the 1 GiB heap the builder Javadoc calls reasonable (CQLSSTableWriter:556-557); 10 M keys ≈ 3.2 GiB, regardless of the 128 MiB default limit. A range tombstone (two `ClusteringBound`s + deletion time) is ≈ 250-300 B each and is not counted even for new keys.

**Where:** `SSTableSimpleUnsortedWriter.java:81-94, :106-111, :121-133, :136-139, :153-161`; `cql3/statements/DeleteStatement.java:67-86, :115-124`; `db/partitions/PartitionUpdate.java:936, :941`; `db/MutableDeletionInfo.java:109-121`; `db/RangeTombstoneList.java:143`; `CQLSSTableWriter.java:522-527, :265-317`; `test/.../CQLSSTableWriterTest.java:291, :401, :455`

Full agent output: stage-5 autonomous draft of order 64 (filed 2026-11-29 from the stopped 2026-11-25 node session).

## OC-645

**Case file:** `writequeue_capacity-put-writequeue--autonomous` (order 64) · **Agent:** autonomous · **Patterns:** —

**Summary:** SSTableSimpleUnsortedWriter.Buffer contents (2 per writer) for small rows

maxSSTableSizeInMiB counts serialized size (:89, :103; comment :96-102), but heap per buffered row carries ~490 B of object overhead (measured in stage 4: ~1,532 B heap vs ~1,058 B serialized per 1 KiB row) against ~34 B serialized overhead; for (int,int) rows k ~ 14, so one 128 MiB-default buffer (~3.6 M rows) is ~1.7 GiB and the two buffers the capacity-0 hand-off allows (:68, :170, :216-226) ~3.4 GiB per writer, against the Javadoc's 1 GiB heap (CQLSSTableWriter:556-557).

**Row text (agent output):**

**The limit counts serialized bytes, but buffered heap per small row is ~13-15× that, so one default buffer of small rows is ~1.7 GiB and the two the hand-off allows are ~3.4 GiB per writer.** `countRow` adds `UnfilteredSerializer.serializedSize` (:103) and `getUpdateFor` adds the empty-partition size (:89); the code comment says this is not heap (:96-102). Stage 4 measured, for single-row partitions `(k int, v blob(1024))`, ≈ 1,532 B heap per row (S=64 stall: (191.31 − 6.0) MiB / 126,859 rows, results.md §4.1) against ≈ 1,058 B serialized (2·64 MiB / 126,859); i.e. ≈ 490 B of heap per row beyond the 1 KiB value against ≈ 34 B of serialized overhead (key `DecoratedKey`/token/`ByteBuffer`, `TreeMap.Entry`, `PartitionUpdate.Builder` + `BTree.Builder` + `Object[4]` (PartitionUpdate:834-882, BTree:1477-1483), `BTreeRow`, `LivenessInfo`, `BufferCell`, value `ByteBuffer`). With `(k int, v int)` rows that is ≈ 37 B serialized vs ≈ 515 B heap (k ≈ 14): the 128 MiB default (CQLSSTableWriter:395, :679) is reached only after ≈ 3.6 M rows ≈ 1.7 GiB heap; while the `DiskWriter` writes it (:216-226) the producer fills a second one, ≈ 3.4 GiB live per writer. Javadoc: "128MiB … reasonable for a 1GiB heap" (CQLSSTableWriter:556-557). Clustering rows or collection elements of small values have the same per-row/per-cell overhead.

**Where:** `SSTableSimpleUnsortedWriter.java:68, :89, :96-104, :110, :153-161, :170, :216-226`; `CQLSSTableWriter.java:395, :549-558, :679, :740`; `db/partitions/PartitionUpdate.java:834-882`; `utils/btree/BTree.java:1477-1483`

Full agent output: stage-5 autonomous draft of order 64 (filed 2026-11-29 from the stopped 2026-11-25 node session).

## OC-646

**Case file:** `writequeue_capacity-put-writequeue--autonomous` (order 64) · **Agent:** autonomous · **Patterns:** —

**Summary:** Per-instance buffers summed across parallel CQLSSTableWriter / compaction-stress writer threads

Each unsorted writer owns its own writeQueue, DiskWriter and two buffers (:68-69, :77); nothing caps the sum. compaction-stress defaults -t 2 -b 128 (CompactionStress:290-297, :315-320) with no -Xmx (JVM default 1/4 RAM): ~740 MiB at 1 KiB rows (k 1.45), ~7 GiB with small rows (k ~14); stage 4 B3 run 4 (-t 2) saw 5 live Buffers.

**Row text (agent output):**

**No process-wide cap across writer instances: each unsorted writer has its own queue, `DiskWriter` and two buffers, so heap multiplies with the number of writers.** The Javadoc allows many instances in parallel (CQLSSTableWriter:123-125); `compaction-stress write` creates one writer per thread with defaults `-t 2`, `-b 128` (CompactionStress:290-297, :315-320), and the launcher passes no `-Xmx`, so the JVM gets its ergonomic default (1/4 of RAM) (`tools/bin/compaction-stress`, `conf/jvm-clients.options` set no heap). At the shipped defaults with 1 KiB values (k ≈ 1.45, stage 4): 2 writers × 2 × 128 MiB × 1.45 ≈ 740 MiB + fixed; with small rows (#2, k ≈ 14) ≈ 7 GiB, which exceeds the default heap of any node with < 28 GiB RAM. The stage-4 B3 run with `-t 2` saw 5 live Buffers (2T+1), confirming the per-instance multiplication.

**Where:** `SSTableSimpleUnsortedWriter.java:68-69, :77`; `CQLSSTableWriter.java:123-125, :740`; `tools/stress/src/org/apache/cassandra/stress/CompactionStress.java:290-297, :315-320`; `tools/bin/compaction-stress`

Full agent output: stage-5 autonomous draft of order 64 (filed 2026-11-29 from the stopped 2026-11-25 node session).

## OC-647

**Case file:** `writequeue_capacity-put-writequeue--autonomous` (order 64) · **Agent:** guided · **Patterns:** CP-1, CP-7, CP-8, CP-16

**Summary:** SSTableSimpleUnsortedWriter.buffer (TreeMap<DecoratedKey, PartitionUpdate.Builder>) plus the buffer held by its DiskWriter, per unsorted CQLSSTableWriter / compaction-stress writer

Size check (SSTableSimpleUnsortedWriter.java:110) counts serialized bytes (:89, :103; authors' warning :98-102); the capacity-0 hand-off (:68, :170) caps buffers at 2 per writer, not heap. Stage 4 measured k ~1.45 only for 1 KiB blobs; tiny cells give k ~10-17 (layout estimate). Default 128 MiB (CQLSSTableWriter.java:395, :679) -> ~1.3-2.1 GiB per buffer, ~2.6-4.3 GiB per writer vs the Javadoc's 1 GiB heap (:556); compaction-stress defaults -t 2, -b 128 (CompactionStress.java:288-295) -> ~5-8 GiB vs a default 1/4-RAM heap; instances multiply with no total cap (:123-125); no upper bound on the buffer-size setting (:537-545).

Full agent output: stage-5 guided draft of order 64 (filed 2026-11-29 from the stopped 2026-11-25 node session).

## OC-648

**Case file:** `writequeue_capacity-put-writequeue--autonomous` (order 64) · **Agent:** guided · **Patterns:** CP-6, CP-14, CP-5

**Summary:** SSTableSimpleUnsortedWriter.buffer of a writer whose DiskWriter has failed, pinned by the never-ending DiskWriter thread

After a DiskWriter exception (:228-233; e.g. ENOSPC, client disk_failure_policy=ignore, Config.java:124; or a throwing listener :225), each addRow inserts the row (:128) before sync/put/checkForWriterException throws (:110, :158, :167) and the buffer is never reset (:159-160 skipped): a caller that continues after the IOException grows it without bound. close() throws at sync()/put(SENTINEL) (:138-139), so the non-static inner DiskWriter thread (:206) blocks in take() forever (:212-216) and pins the writer and its full buffer (>=128 MiB counted; ~190 MiB at 1 KiB cells, GiB-scale at tiny cells). compaction-stress swallows it via closeQuietly (CompactionStress.java:319-330); a process that recreates writers leaks one full buffer per failed writer.

Full agent output: stage-5 guided draft of order 64 (filed 2026-11-29 from the stopped 2026-11-25 node session).

## OC-649

**Case file:** `writequeue_capacity-put-writequeue--autonomous` (order 64) · **Agent:** guided · **Patterns:** CP-10, CP-12, CP-1

**Summary:** SSTableSimpleWriter.update (the current partition's PartitionUpdate.Builder) in sorted CQLSSTableWriter mode

sorted() (CQLSSTableWriter.java:606-610, :739) bypasses the buffer and queue; rows of a partition accumulate until the key changes (SSTableSimpleWriter.java:74-89) with no size check; the buffer size is ignored (Javadoc :602), maxSSTableSizeInMiB defaults to -1 in sorted mode (:679) and is only an on-disk check between partitions (SSTableSimpleWriter.java:103-106). One wide partition of P serialized bytes holds ~k*P heap: ~1.5 GiB for a 1 GiB partition of 1 KiB cells, ~1-1.7 GiB for 100 MiB of tiny rows, against a 1 GiB-class client heap.

Full agent output: stage-5 guided draft of order 64 (filed 2026-11-29 from the stopped 2026-11-25 node session).

## OC-650

**Case file:** `native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous` (order 70) · **Agent:** autonomous · **Patterns:** —

**Summary:** V4 request Envelope body (retained slice of Envelope.Decoder's cumulation buffer) on the throw-on-overload discard path

PreV5Handlers.discardAndThrow (PreV5Handlers.java:240-253, called at 157-160 and 166-173) throws OverloadedException without request.getSource().release(); the body is a retained slice of the ByteToMessageDecoder cumulation (Envelope.java:448-449); SimpleChannelInboundHandler auto-release does nothing because Message is not ReferenceCounted (Message.java:48); not charged to any limit, never returned to the Netty pool. Stage 4 logged two Netty LEAK reports for a cumulation buffer. Each rejected request leaks at least its body (up to 16 MiB frame); ~1000 rejected 1 MiB requests from one THROW_ON_OVERLOAD client leak about 1 GiB direct, building up until a direct OOM (MaxDirectMemorySize = Xmx).

**Row text (agent output):**

**V4 throw-on-overload discard never releases the request body (direct-memory leak).** V4 `Envelope.Decoder` gives each request a *retained slice of the decoder's cumulation buffer* as its body. On the normal path that body is released after flush. But when a request is rejected with `OverloadedException` (bytes in flight over the per-IP or global limit, or the QUEUE_TIME/REQUESTS paths), `discardAndThrow` builds the exception and throws, and nothing calls `request.getSource().release()`. `LegacyDispatchHandler` is a `SimpleChannelInboundHandler<Message.Request>`, and its auto-release does nothing because `Message` is not reference-counted. `ExceptionHandler` only writes the error frame. Compare: the decode-error path does release (`source.release()`), and V5 handles the same rejection by skipping the bytes in its own buffer. No limit counts the leaked buffer: `tryAllocate` failed, so nothing was charged, and the bytes are never returned to Netty's pool. Stage 4 saw this: two runs logged Netty `LEAK: ByteBuf.release() was not called` for a `ByteToMessageDecoder` cumulation buffer, and every run used throw-on-overload with 16–161 rejections. Stage 4 guessed "connection killed mid-frame", but this discard path fits the evidence. **Size:** each rejected request permanently loses at least its body (up to 16 MiB, the default `native_transport_max_frame_size`), and more when the slice pins a larger cumulation. One client that sends `THROW_ON_OVERLOAD=1` and keeps pipelining 1 MiB requests past the default per-IP budget (`Xmx/40`) gets thousands of rejections. 1 000 rejections × 1 MiB ≈ 1 GiB of leaked direct memory. It builds up over time and across connections until a direct-memory OOM (`MaxDirectMemorySize` defaults to `-Xmx`).

**Where:** `transport/Envelope.java:448-449` (retained slice); `transport/PreV5Handlers.java:157-160`, `:166-173`, `:240-253` (throws at 252 without releasing); `:56` (`SimpleChannelInboundHandler`); `:104-106` (release on the normal path only); `:293` (release on the decode-error path); `transport/Message.java:48` (not `ReferenceCounted`); `transport/messages/StartupMessage.java:111`; contrast with V5 `transport/CQLMessageHandler.java:274-289`

Full agent output: stage-5 autonomous draft of order 70 (stage 4/5 run of 2026-11-29).

## OC-651

**Case file:** `native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous` (order 70) · **Agent:** autonomous · **Patterns:** —

**Summary:** V4 admitted request (direct Envelope body + heap copy of bound values) force-allocated per connection in pause mode

PreV5Handlers.java:177-187 force-allocates past both per-IP and global limits and only pauses that connection; :127 unpauses when the connection's own in-flight bytes reach 0 even while global is over; connections unlimited by default (Config.java:289-290); V4 message up to 16 MiB frame (Envelope.java:197, Config.java:285); heap copy at CBUtil.java:480; executor queue unbounded (Config.java:1394). n_conn x ~15 MiB direct + same on heap beyond G = Xmx/10: 64 connections at -Xmx2G hold about 1 GiB direct + 1 GiB heap.

**Row text (agent output):**

**V4 default (pause) mode admits one more message per connection past both limits, and connections are unlimited.** Without throw-on-overload, a request that fails `tryAllocate` is force-allocated (`allocate`) and still dispatched. Only that one connection is paused, and it is unpaused as soon as *its own* bytes in flight reach 0, even while the global counter is still over (`channelPayloadBytesInFlight == 0 \

**Where:** \| …`). Then it admits the next message the same way. So every connection keeps about one message in flight above `native_transport_max_request_data_in_flight` (G = `Xmx/10`) and the per-IP limit. `native_transport_max_concurrent_connections` and `_per_ip` default to −1 (unlimited). A V4 message can be up to the 16 MiB frame limit. Each admitted message holds its direct body and also a heap copy of every bound value, made at decode (`ByteBuffer.wrap(readRawBytes)`). The executor queue is unbounded at the default `native_transport_queue_max_item_age_threshold = Double.MAX_VALUE`. **Size:** n_conn × ~15 MiB direct, plus about the same on heap, beyond G. At `-Xmx2G` (stage-4 node: G = 205 MiB), 64 connections each sending ~15 MiB inserts hold ≈ 1 GiB direct and ≈ 1 GiB heap. At `-Xmx8G`, ~300 connections hold ≈ 4.5 GiB of each. | `transport/PreV5Handlers.java:177-187` (force-allocate + pause), `:127` (unpause condition), `:166-173`; `transport/Envelope.java:197`, `:426-437` (16 MiB frame limit only); `config/Config.java:285`, `:289-290`, `:1394`; `conf/cassandra.yaml:1044-1052`; `transport/CBUtil.java:480` (heap copy)

Full agent output: stage-5 autonomous draft of order 70 (stage 4/5 run of 2026-11-29).

## OC-652

**Case file:** `native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous` (order 70) · **Agent:** autonomous · **Patterns:** —

**Summary:** Netty ChannelOutboundBuffer of encoded CQL responses (pooled direct) per client connection

Request bytes are released when the response is written, not when it is sent (Flusher.java:248-250 -> PreV5Handlers.java:104-110; CQLMessageHandler.java:500-505); nothing under transport/ checks Channel.isWritable (watermark only set at PipelineConfigurator.java:139), so a client that pipelines large-result requests and does not read grows the outbound buffer without bound while the in-flight counters stay near 0. 10 000 SELECTs of a 1 MiB row queue about 10 GiB direct on one connection.

**Row text (agent output):**

**Response bytes are not bounded by any limit, and the request budget is returned before the response leaves.** The request's in-flight bytes are released when the Flusher has *written* the response to the channel (`item.release()` after `flushWrittenChannels`), not when the client has received it. Nothing in the native transport checks `Channel.isWritable()`: the 8/32 KiB write watermark is set but never read, and no handler pauses reads on writability. So a client that pipelines requests with large results (V4 or V5) and does not read its socket makes Netty's `ChannelOutboundBuffer` grow without bound in pooled direct memory. Meanwhile the per-IP and global counters show almost 0, because requests are small and released at once. **Size:** response size × number of requests sent. For example, 10 000 `SELECT`s of a 1 MiB row (~1 MiB of requests in total) queue ≈ 10 GiB of encoded responses for one connection. A single V4 connection can have up to 32 768 stream IDs in flight. This exceeds the default direct-memory limit (= `-Xmx`), so the result is an OOM.

**Where:** `transport/Flusher.java:139-143` (unframed write), `:201-206`, `:226-253` (release after flush, line 248-250); `transport/PreV5Handlers.java:91-110`; `transport/CQLMessageHandler.java:500-505`; `transport/PipelineConfigurator.java:134-139` (watermark set; no `isWritable` use anywhere under `transport/`)

Full agent output: stage-5 autonomous draft of order 70 (stage 4/5 run of 2026-11-29).

## OC-653

**Case file:** `native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous` (order 70) · **Agent:** autonomous · **Patterns:** —

**Summary:** V5 per-connection receive queue (native_transport_receive_queue_capacity, 1 MiB) outside the per-IP and global reserves

AbstractMessageHandler.acquireCapacity charges reserves only above queueCapacity (AbstractMessageHandler.java:411-423); default 1 MiB per connection (Config.java:302), connections unlimited (Config.java:289-290); each byte also has a heap copy (CBUtil.java:480). 2048 connections hold about 2 GiB direct + 2 GiB heap beyond G.

**Row text (agent output):**

**V5: each connection's receive-queue capacity sits outside the per-IP and global reserves, and connections are unlimited.** `acquireCapacity` charges the reserves only for bytes above the connection's own `queueCapacity` (`native_transport_receive_queue_capacity`, default 1 MiB). So each V5 connection can hold up to 1 MiB of admitted request bytes (direct, plus the heap copy of bound values) that neither limit sees. Connections default to unlimited. **Size:** n_conn × 1 MiB (×~2 with heap copies) on top of G. 2 048 connections from one or a few IPs hold ≈ 2 GiB direct plus ≈ 2 GiB heap. That is a reachable OOM at `-Xmx2G`–`-Xmx4G`.

**Where:** `net/AbstractMessageHandler.java:411-423` (charged only above `queueCapacity`), `:425-459`; `config/Config.java:289-290`, `:302`; `transport/CBUtil.java:480`

Full agent output: stage-5 autonomous draft of order 70 (stage 4/5 run of 2026-11-29).

## OC-654

**Case file:** `native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous` (order 70) · **Agent:** guided · **Patterns:** CP-14, CP-6

**Summary:** V4 request Envelope body (retained slice of the Envelope.Decoder pooled cumulation buffer) of a request rejected under THROW_ON_OVERLOAD

discardAndThrow (PreV5Handlers.java:157-160, 168-173) never releases request.getSource(); the only releases are at flush (PreV5Handlers.java:106) and on decode error (:293); SimpleChannelInboundHandler auto-release does nothing (Message.Request is not ReferenceCounted, Message.java:198); ExceptionHandler (PreV5Handlers.java:328-369) releases nothing. Each rejection permanently pins its cumulation buffer (Envelope.java:448-449; about 2 MiB for a 1 MiB body), uncounted and never reclaimed, until OutOfDirectMemoryError at the direct limit (half the heap by default, cassandra-env.sh:62,66,139-140,157-158): about 2,000 rejected 1 MiB requests at -Xmx8G (4 GiB direct). Any client can opt in (StartupMessage.java:111). Stage 4: NMT Other followed bytes received, not admitted; two LEAK reports for a ByteToMessageDecoder cumulation buffer.

Full agent output: stage-5 guided draft of order 70 (stage 4/5 run of 2026-11-29).

## OC-655

**Case file:** `native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous` (order 70) · **Agent:** guided · **Patterns:** CP-1, CP-3, CP-8

**Summary:** Admitted native request data: pooled cumulation buffers pinned by V4 body slices plus heap copies of bound values, counted only as bodySizeInBytes

Counter charges bodySizeInBytes (PreV5Handlers.java:153,182); held = whole power-of-two cumulation buffer (Envelope.java:448-449, about 2x for bodies just over 2^n) + heap copy of each bound value (CBUtil.java:480 from QueryOptions.java:626). Stage 4: heap after GC 1.0-1.4x RequestsSize, direct about 2.3x received bytes, so about 3x counted. The confirmed reconnect bypass (ClientResourceLimits.java:167,174-178; release on channelInactive PreV5Handlers.java:256-258) lets one IP fill the global maxMemory/10 (DatabaseDescriptor.java:649-652). At -Xmx8G: 819 MiB counted is about 0.8-1.1 GiB heap + 1.6 GiB direct (40% of the 4 GiB default direct limit), on top of memtables and caches.

Full agent output: stage-5 guided draft of order 70 (stage 4/5 run of 2026-11-29).

## OC-656

**Case file:** `native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous` (order 70) · **Agent:** guided · **Patterns:** CP-7, CP-8

**Summary:** V5 per-connection receive queue (native_transport_receive_queue_capacity, 1 MiB) of decoded request messages

acquireCapacity charges only the connection's queueSize up to 1 MiB (AbstractMessageHandler.java:419-423; Config.java:302); only the excess hits the endpoint/global reserves (:427-436). Connection caps default to -1 (Config.java:289-290) and the limiter is not installed (PipelineConfigurator.java:240-241). In-flight = global + C x 1 MiB: 2,000 connections add about 2 GiB unseen by the limits.

Full agent output: stage-5 guided draft of order 70 (stage 4/5 run of 2026-11-29).

## OC-657

**Case file:** `native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous` (order 70) · **Agent:** guided · **Patterns:** CP-6, CP-7

**Summary:** V4 request force-allocated past the limit in pause mode (one or more frames per connection, up to 16 MiB each)

Without THROW_ON_OVERLOAD, a request failing tryAllocate is force-allocated and the channel paused (PreV5Handlers.java:182-187); frames already in the cumulation are admitted too. V4 frames up to native_transport_max_frame_size 16 MiB (Envelope.java:197,428; max_message_size not applied on V4). Connections uncapped (-1, PipelineConfigurator.java:240-241): 200 connections with 16 MiB writes add about 3.2 GiB direct + heap copies past the 10%-of-heap global limit (direct limit 4 GiB at -Xmx8G).

Full agent output: stage-5 guided draft of order 70 (stage 4/5 run of 2026-11-29).

## OC-658

**Case file:** `newSize-copy-size--autonomous` (order 145) · **Agent:** guided · **Patterns:** CP-14, CP-3, CP-9, CP-10

**Summary:** SerializingCache row-cache entries (RefCountedMemory, JNA malloc) removed by clear()/keyIterator().remove() on nodetool invalidaterowcache, TRUNCATE and DROP TABLE

Caffeine removal cause EXPLICIT; listener frees only on cause.wasEvicted() (SerializingCache.java:54-58); clear() (:144-147) and keyIterator().remove() (:258-261, via CacheService.java:292-305, ColumnFamilyStore.java:723, 2436-2442, 2820) never unreference, so native memory is never freed (Memory.java:59-70, no cleaner) while its weight leaves row_cache_size accounting. Each warm+truncate cycle leaks up to row_cache_size outside -Xmx and MaxDirectMemorySize; e.g. 512 MiB x 10 cycles ~ 5 GiB RSS. Requires SerializingCacheProvider, row_cache_size > 0, rows_per_partition != NONE (shipped: OHC, 0 MiB, NONE).

Full agent output: stage-5 guided draft of order 145 (stage 4/5 run of 2026-11-29).

## OC-659

**Case file:** `newSize-copy-size--autonomous` (order 145) · **Agent:** guided · **Patterns:** CP-12, CP-2, CP-11

**Summary:** Row-cache miss materialization: CachedBTreePartition on heap (SinglePartitionReadCommand.java:604) plus one serializedSize malloc up to 2 GiB (SerializingCache.java:93-100)

rows_per_partition ALL (or any positive on clusterless tables, :547-549) caches the whole partition; rows counted, not bytes; race losers (:561) also build it; Caffeine weighs only after the malloc and put (:175, :236), entries larger than the cache are allocated then evicted. One 500 MiB partition ~ 0.5-1 GiB heap + 0.5 GiB native per miss; 32 concurrent_reads on distinct wide partitions ~ 16-32 GiB heap. Requires row cache enabled (shipped off).

Full agent output: stage-5 guided draft of order 145 (stage 4/5 run of 2026-11-29).

## OC-660

**Case file:** `newSize-copy-size--autonomous` (order 145) · **Agent:** guided · **Patterns:** CP-1, CP-8

**Summary:** SerializingCache per-entry overhead not in the weight (RowCacheKey, Caffeine/CHM nodes, RefCountedMemory object, malloc header)

Weigher = value.size() serialized bytes only (SerializingCache.java:67-75; RowCacheKey.java:34-63). ~150-190 B uncounted per entry, mostly heap; small partitions (~60-100 B) hold 2.5-4x the counted bytes: row_cache_size 1 GiB of ~100 B entries ~ 10.7 M entries ~ 1.6-2 GiB heap outside the cap. Requires row cache enabled (shipped off).

Full agent output: stage-5 guided draft of order 145 (stage 4/5 run of 2026-11-29).

## OC-661

**Case file:** `queueLimit-newBlockingQueue-capacity--autonomous` (order 137) · **Agent:** autonomous · **Patterns:** —

**Summary:** LOCAL_READ_TIME MaxSampler (TableMetrics.topLocalReadQueryTime) and the 1000-task Sampler queue holding full CQL strings

While LOCAL_READ_TIME is enabled (default sampler set of nodetool profileload/toppartitions), every local read builds command.toCQLString() with every bound key/clustering value in full (blob = 0x+hex, 2 chars/byte; clustering IN list printed in full) and submits it (ReadExecutionController.java:134,210-211,236-243; ClusteringIndexNamesFilter.java:166-197; BytesSerializer.java:65-67). MaxSampler keeps the `capacity` slowest entries, which are the largest strings, counted in entries not bytes (MaxSampler.java:40-75; -s default 256, max 1024 checked only on the client, ProfileLoad.java:52-53,79; no server check, ColumnFamilyStore.java:2056-2059). finishSampling removes only count+2 entries (MaxSampler.java:59-60), so about 244 strings stay referenced after the window until the next sampling. A ~16 MiB request is allowed by default (frame size 16 MiB, Config.java:285; max message size min(16 MiB, heap/40), DatabaseDescriptor.java:3237-3244; IN guardrails off, cassandra.yaml:2098-2105) and gives a ~33 MB string, so 256 x 33 MB is about 8 GiB per table (about 7.8 GiB still held after the window). k IN (N keys) multiplies it N-fold, since there is one string per command (SelectStatement.java:725-730). The 1000-task queue can add up to 1000 x that item size, and 32 concurrent reads each build their own transient string.

**Row text (agent output):**

**LOCAL_READ_TIME sampler retains full CQL text of the slowest reads, and keeps it after sampling ends.** While the sampler is enabled, every local read builds `command.toCQLString()` and submits it (`ReadExecutionController.java:134`, `:210-211`, `:236-243`). The text contains every bound partition and clustering value; a blob is printed as `0x` + hex, so 2 chars per byte (`BytesSerializer.java:65-67`). A clustering `IN` list goes into the text in full (`ClusteringIndexNamesFilter.java:166-197`, called from `SinglePartitionReadCommand.java:1226-1236`). `MaxSampler` keeps the `capacity` entries with the largest time (`MaxSampler.java:40-49`, `:66-75`), and large `IN` reads are also the slow ones, so the biggest strings are the ones it keeps. Nothing bounds the bytes: `capacity` counts entries (nodetool default `-s 256`, max 1024 checked only on the client, `ProfileLoad.java:52-53`, `:79`; no check on the server, `ColumnFamilyStore.java:2056-2059`). `finishSampling` takes only `count+2` entries out of the queue (`MaxSampler.java:52-63`, loop at `:59-60`). The other `capacity − k − 2` (244 at the defaults `-s 256 -k 10`) stay referenced from the table's `TableMetrics` sampler until that sampler starts again, which may be never. LOCAL_READ_TIME is in the default sampler set of `nodetool profileload`/`toppartitions` (`ProfileLoad.java:58-59`; `TopPartitions` is the same class). **Size:** one read can carry about 16 MiB of bound values. That is the default `native_transport_max_frame_size` of 16 MiB (`Config.java:285`), and the default max message size is min(max_mutation_size = 16 MiB, heap/10, heap/40) (`DatabaseDescriptor.java:3237-3244`). The IN-list guardrails are off by default (`conf/cassandra.yaml:2098-2105`). Such a read gives a CQL string of about 33 M chars (≈ 33 MB as a Latin-1 String). 256 × 33 MB ≈ **8 GiB per table**, and ≈ 244 × 33 MB ≈ 7.8 GiB stays after the window ends. A `k IN (k1..kN)` on top multiplies this: one request gives N commands that share the same clustering filter but each build their own string (`SelectStatement.java:725-730`). The 1000-task Sampler queue adds at most 1000 × the same item size (stage 4 confirmed only the count). On top of that, every concurrent read (`concurrent_reads: 32`, `conf/cassandra.yaml:722`) builds its own ≈ 33 MB+ string with StringBuilder growth copies, even when the sampler then discards it.

**Where:** `db/ReadExecutionController.java:134, 210-211, 236-243`; `metrics/MaxSampler.java:40-75`; `metrics/Sampler.java:100-113`; `db/filter/ClusteringIndexNamesFilter.java:166-197`; `db/SinglePartitionReadCommand.java:1226-1236`; `db/AbstractReadQuery.java:101-108`; `serializers/BytesSerializer.java:65-67`; `cql3/statements/SelectStatement.java:725-730`; `tools/nodetool/ProfileLoad.java:52-59, 79`; `db/ColumnFamilyStore.java:2056-2059`; `config/Config.java:285`; `config/DatabaseDescriptor.java:3237-3244`; `conf/cassandra.yaml:2098-2105`

Full agent output: stage-5 autonomous draft of order 137 (stage 4/5 run of 2026-11-29).

## OC-662

**Case file:** `queueLimit-newBlockingQueue-capacity--autonomous` (order 137) · **Agent:** autonomous · **Patterns:** —

**Summary:** MonitoringTask slow/failed OperationsQueue (newBlockingQueue(50) at BlockingQueues.java:46) and its 5 s report string

Each queue is capped at 50 entries (cassandra.monitoring_max_operations default 50, CassandraRelevantProperties.java:361), and each entry keeps the whole read command (MonitoringTask.java:310-345). A read is queued when it is slower than slow_query_log_timeout 500 ms or aborted at its timeout (MonitorableImpl.java:95-122; StorageProxy.java:2205; ReadCommandVerbHandler.java:86). Every 5 s (CassandraRelevantProperties.java:363) popOperations builds the full toCQLString name of every entry (MonitoringTask.java:235-248,340-345), even with debug off. getLogMessage then adds every String.format("<%s>...") into one StringBuilder (277-298,368-375), which is logged at DEBUG (153-158,174-179); DEBUG is on by default, logback.xml:123,132. One 16 MiB request k IN (50 keys) AND c IN (~250 x 64 KiB blobs) gives 50 slow entries with ~33 M-char names. One report then makes names ~1.7 GB + format copies ~1.7 GB + builder ~1.7 G chars (~2.7 GB during growth) + toString ~1.7 GB + slf4j formatting ~1.7 GB, about 6-9 GB short-lived (x2 with the failed queue), against a default heap of half the RAM (cassandra-env.sh:50-67). The builder also nears the ~2^31 array-length limit, past which StringBuilder throws OutOfMemoryError. The count cap bounds none of the bytes.

**Row text (agent output):**

**MonitoringTask slow/timed-out queues (the third line-46 queue, 50 entries) are capped in count only, and every 5 s report turns all of them into one giant debug string.** Each `FailedOperation`/`SlowOperation` keeps a reference to the whole read command (`MonitoringTask.java:310-345`). Entries are queued by `offer` into `newBlockingQueue(50)` (`:207-226`; `MONITORING_MAX_OPERATIONS` default 50, `CassandraRelevantProperties.java:361`). A read gets there when it takes longer than `slow_query_log_timeout` 500 ms (`conf/cassandra.yaml:1398`) or is aborted at the 5 s timeout (`MonitorableImpl.java:95-122`). Local reads are timed from the start of the request, so time waiting in the read stage counts (`StorageProxy.java:2205`); remote reads are timed from message creation (`ReadCommandVerbHandler.java:86`). Every `MONITORING_REPORT_INTERVAL_MS` = 5000 ms (`CassandraRelevantProperties.java:363`), `popOperations` builds `name()` = full `toCQLString()` for every entry (`MonitoringTask.java:235-248`, `:340-345`). This happens even when debug logging is off. Then `getLogMessage` adds every entry's `String.format("<%s>…", name())` to one `StringBuilder` (`:277-298`, `:368-375`), and the result goes through `logger.debug` (`:153-158`, `:174-179`). `org.apache.cassandra` logs at DEBUG to the async debug.log by default (`conf/logback.xml:123`, `:132`). **Size:** a single 16 MiB request `k IN (50 small keys) AND c IN (≈ 250 × 64 KiB blobs)` gives 50 commands. When they are slow, they fill the slow queue with 50 distinct names of ≈ 33 M chars each. At one report that means: names ≈ 1.7 GB, plus per-op `String.format` copies ≈ 1.7 GB, plus a combined StringBuilder of ≈ 1.7 G chars (old and new arrays live during growth, ≈ 2.7 GB), plus `toString` ≈ 1.7 GB, plus slf4j message formatting ≈ 1.7 GB. That is **≈ 6–9 GB of short-lived heap on one scheduled-tasks thread** (×2 if the failed queue is also full), against a default heap of half the RAM (`conf/cassandra-env.sh:50-67`, so 8 GiB on a 16 GiB node). The combined builder also comes close to the JVM's ~2^31 array-length limit, where a `StringBuilder` throws `OutOfMemoryError` whatever heap is free. The 50-entry cap bounds none of these bytes.

**Where:** `db/monitoring/MonitoringTask.java:64, 88-91, 145-181, 207-248, 277-298, 310-345, 368-375`; `db/monitoring/MonitorableImpl.java:95-122`; `service/StorageProxy.java:2205`; `db/ReadCommandVerbHandler.java:86`; `config/CassandraRelevantProperties.java:361, 363`; `conf/cassandra.yaml:1398`; `conf/logback.xml:123, 132`; `utils/concurrent/BlockingQueues.java:46`

Full agent output: stage-5 autonomous draft of order 137 (stage 4/5 run of 2026-11-29).

## OC-663

**Case file:** `queueLimit-newBlockingQueue-capacity--autonomous` (order 137) · **Agent:** autonomous · **Patterns:** —

**Summary:** Sampler key holders (FrequencySampler StreamSummary, MaxSampler queues, 1000-task Sampler queue) pinning 1 MiB on-heap memtable slab regions

With the default memtable_allocation_type heap_buffers (cassandra.yaml:825; SlabPool, AbstractAllocatorMemtable.java:100-102), partition keys are cloned as slices of shared 1 MiB on-heap regions (SkipListMemtable.java:115; ByteBufferCloner.java:44-46; SlabAllocator.java:51-52,92-100,139,197-205). READS / READ_SSTABLE_COUNT / READ_ROW_COUNT samples of memtable-resident partitions take the memtable's key object (UnfilteredRowIterators.java:411; SkipListMemtable.java:200-207; SinglePartitionReadCommand.java:913-917,1053-1056; ReadCommand.java:612-615). After the memtable flushes and the pool releases its accounting, each held key keeps its whole 1 MiB region alive (on-heap regions are freed only by GC, SlabAllocator.java:59-60). FrequencySampler.finishSampling does not clear `summary` (FrequencySampler.java:46,67-79), and MaxSampler keeps capacity-k-2 entries (MaxSampler.java:52-63), so the pinning lasts past the window until each table is sampled again. Size: up to 1 MiB per distinct sampled key, which is about 256 MiB per table at -s 256 (1 GiB at -s 1024), plus about 1 GiB for a full 1000-task queue. profileload/toppartitions with no keyspace samples every table (ProfileLoad.java:83-104,162-163). The total is bounded by the memtable regions live during the window: about one memtable_heap_space (heap/4) per flushed generation, held unaccounted while new memtables refill.

**Row text (agent output):**

**Sampled partition keys pin whole 1 MiB memtable slab regions, during sampling and after it ends.** Under the default `memtable_allocation_type: heap_buffers` (`conf/cassandra.yaml:825`, `Config.java:524`), memtables use `SlabPool` (`AbstractAllocatorMemtable.java:100-102`). The partition key is cloned into a slice of a shared 1 MiB on-heap region (`SkipListMemtable.java:115`; `ByteBufferCloner.java:44-46`; `SlabAllocator.java:51-52`, `:139`, `:197-205`; keys ≤ 128 KiB are always sliced, `:92-100`). For a partition in the memtable, the READS / READ_SSTABLE_COUNT sample key is the memtable's key object: `merged.partitionKey()` takes the first iterator's key, and the memtable iterators come first (`UnfilteredRowIterators.java:411`; `SkipListMemtable.java:200-207`; `AbstractBTreePartition.java:72-74`; samples at `SinglePartitionReadCommand.java:913-917`, `:1053-1056`; READ_ROW_COUNT / READ_TOMBSTONE_COUNT at `ReadCommand.java:612-615`). The sampler holds the slice, so after the memtable is flushed and the pool has released its accounting, the whole 1 MiB `byte[]` region stays alive. GC is the only thing that frees on-heap regions (only off-heap regions are tracked for release, `SlabAllocator.java:59-60`). The memtable pool no longer counts them and lets new memtables fill up to `memtable_heap_space` again. Holders: `FrequencySampler`'s `StreamSummary` (up to `capacity` keys, and **not cleared** by `finishSampling`, `FrequencySampler.java:46`, `:55-61`, `:67-79`), the `MaxSampler` queues (the `capacity − k − 2` remainder kept after finish, `MaxSampler.java:52-63`), and the 1000-task Sampler queue (`Sampler.java:100-113`). **Size:** up to 1 MiB per distinct sampled key. That is ≈ 256 MiB per table at the default `-s 256` and ≈ 1 GiB at `-s 1024`, plus ≈ 1 GiB for a full sampler queue. `profileload`/`toppartitions` with no keyspace samples every table (`ProfileLoad.java:83-104`, `:162-163`). The total is bounded by the slab regions of the memtables live during the window: about a full `memtable_heap_space` (heap/4 by default) per memtable generation, and more if flushes happen within the window. It stays pinned, unaccounted, after the window until each table is sampled again.

**Where:** `utils/memory/SlabAllocator.java:51-52, 59-60, 92-100, 139, 197-205`; `db/memtable/AbstractAllocatorMemtable.java:100-102`; `db/memtable/SkipListMemtable.java:115, 200-207`; `utils/memory/ByteBufferCloner.java:44-46`; `db/rows/UnfilteredRowIterators.java:411`; `db/SinglePartitionReadCommand.java:913-917, 1053-1056`; `db/ReadCommand.java:612-615`; `metrics/FrequencySampler.java:46, 55-79`; `metrics/MaxSampler.java:52-63`; `metrics/Sampler.java:100-113`; `conf/cassandra.yaml:825`

Full agent output: stage-5 autonomous draft of order 137 (stage 4/5 run of 2026-11-29).

## OC-664

**Case file:** `queueLimit-newBlockingQueue-capacity--autonomous` (order 137) · **Agent:** guided · **Patterns:** CP-1, CP-3, CP-14, CP-7, CP-2, CP-8

**Summary:** Sampler key slices of memtable slab regions (samplerExecutor queue <=1001 tasks; FrequencySampler.summary / MaxSampler.queue per table, kept after finishSampling)

Under default heap_buffers a partition key read from a SkipListMemtable is a duplicate() slice of a 1 MiB heap region (SkipListMemtable.java:115, ByteBufferCloner.java:44-46, SlabAllocator.java:51,139,205); read samplers keep it (SinglePartitionReadCommand.java:915-917,1054-1056; ReadCommand.java:612-615). Memtable pool charge (heap/4) returns at discard while sampler references keep regions reachable; FrequencySampler.summary is never cleared and MaxSampler polls only count+1 (FrequencySampler.java:54-79, MaxSampler.java:52-63). Size: 4 read samplers x 256 keys x 1 MiB ~ 1 GiB per table at default -s (4 GiB at -s 1024), x tables sampled (profileload with no args = all, --interval = continuous); queue adds up to ~1 GiB while the sampler thread lags.

Full agent output: stage-5 guided draft of order 137 (stage 4/5 run of 2026-11-29).

## OC-665

**Case file:** `queueLimit-newBlockingQueue-capacity--autonomous` (order 137) · **Agent:** guided · **Patterns:** CP-2, CP-1, CP-3, CP-5, CP-12, CP-6

**Summary:** TracingStage queue (1000 tasks) of trace mutations; start-session mutation carries the full CQL text or rendered bound values; rejected FutureTasks kept in TraceStateImpl.pendingFutures

Any client can set the TRACING flag (Message.java:236-247); begin() queues a start-session mutation with the whole query (QueryMessage.java:136-146, TraceKeyspace.java:115-136) or each bound value rendered to <=1000 chars for up to 65,535 variables (ExecuteMessage.java:215-239). Cap counts tasks (Stage.java:196-203). Single consumer blocks on each CL ANY write ack up to 2 s (StorageProxy.java:905-906, cassandra.yaml:1330) when a system_traces replica (RF 2) is slow. Native in-flight charge ends at response (Message.java:250-259) while the copy waits. Rejected tasks are returned and kept with their mutation until session end (ThreadPoolExecutorPlus.java:48-52, TraceStateImpl.java:104-110, FutureTask.java:64-81). Size: max message 16 MiB -> 1000 x 16 MiB = 16 GiB theoretical; ~1-2 GiB with ~10% large entries.

Full agent output: stage-5 guided draft of order 137 (stage 4/5 run of 2026-11-29).

## OC-666

**Case file:** `queueLimit-newBlockingQueue-capacity--autonomous` (order 137) · **Agent:** guided · **Patterns:** CP-14, CP-4, CP-15, CP-6

**Summary:** Tracing.sessions map: replica-side TraceStateImpl (with never-pruned pendingFutures) for traced requests whose response is never sent

initializeFromMessage puts a session per traced inbound request (Tracing.java:248-270, InboundMessageHandler.java:395); only doneWithNonLocalSession removes it, reached only when a response is written (Tracing.java:191-195,296-297; OutboundConnection.java:815,982). Requests dropped as expired (InboundMessageHandler.java:420-423), responses expiring in the outbound queue, or a dead coordinator leave the entry forever: no timeout, no count cap. pendingFutures is add-only (TraceStateImpl.java:56,107); rejected event futures keep their Mutation (FutureTask.java:79). Size: ~0.5-2 KB per leaked session; settraceprobability 1 with 10k traced drops/s -> 5-20 MB/s (8 GiB heap in ~7-25 min); p=0.001 -> ~1-2 GB/day of sustained drops.

Full agent output: stage-5 guided draft of order 137 (stage 4/5 run of 2026-11-29).

## OC-667

**Case file:** `queueLimit-newBlockingQueue-capacity--autonomous` (order 137) · **Agent:** guided · **Patterns:** CP-2, CP-1, CP-3, CP-11, CP-12

**Summary:** MonitoringTask slow/failed operation queues (50 ops each) holding whole read commands, plus per-report toCQLString names and one concatenated debug log message

Cap counts operations (cassandra.monitoring_max_operations=50; MonitoringTask.java:65,88-89,207-226); each Operation holds the whole read command (MonitoringTask.java:309-330) for up to 5 s. A single-partition read with a clustering IN of any length (guardrails off, cassandra.yaml:2098-2105) up to the 16 MiB message limit is one command; slow = >500 ms (cassandra.yaml:1398). popOperations renders name()=toCQLString() for every op regardless of log level (MonitoringTask.java:235-250; ReadCommand.java:895-898; ClusteringIndexNamesFilter.java:166-195), and getLogMessage joins all names in one StringBuilder logged at DEBUG, on by default (MonitoringTask.java:277-293; logback.xml:132). Native in-flight charge already released. Size: 2 x 50 x 16 MiB ~ 1.6 GiB commands (more after deserialization) + ~3 GiB names + ~3-6 GiB joined message per 5 s report.

Full agent output: stage-5 guided draft of order 137 (stage 4/5 run of 2026-11-29).

## OC-668

**Case file:** `queueLimit-newBlockingQueue-capacity--autonomous` (order 137) · **Agent:** guided · **Patterns:** CP-2, CP-12, CP-14, CP-11

**Summary:** LOCAL_READ_TIME sampler CQL strings (samplerExecutor queue <=1000; MaxSampler<String> <=capacity per table, slowest kept after finishSampling)

While enabled (profileload default -a = all, ProfileLoad.java:58; --interval for continuous), every local read builds command.toCQLString() (ReadExecutionController.java:134,209-211,236-243): key as hex (<=128 KiB) and every clustering of an IN (ClusteringIndexNamesFilter.java:166-195), re-rendered per key of a partition-key IN. Kept in the queue (<=1000) and in MaxSampler<String> (TableMetrics.java:447), which keeps the slowest = largest queries and keeps them after sampling ends (MaxSampler.java:52-63). Size: 256 x 1 MiB renderings ~ 256 MiB per table, indefinitely; 1000 x 16-32 MiB renderings of 16 MiB requests = GiBs while the thread lags.

Full agent output: stage-5 guided draft of order 137 (stage 4/5 run of 2026-11-29).

## OC-669

**Case file:** `OnDiskIndexBuilder.BLOCK_SIZE-hasSpaceFor-sizeAfter--autonomous` (order 167) · **Agent:** autonomous · **Patterns:** —

**Summary:** SASI CONTAINS-mode SuffixSA in OnDiskIndexBuilder.finish (long[charCount] suffix array + LongTimSort tmp + per-term CharBuffer + per-suffix DynamicTokenTreeBuilder copies)

About 14 B transient heap per character of every distinct term (8 B long[] SuffixSA.java:122, 4 B TimSort tmp LongTimSort.java:138-140/607, 2 B CharBuffer SuffixSA.java:99), plus merged token maps for shared suffixes (SuffixSA.java:193,205; ~100-160 B/key), none counted by estimatedMemoryUse (OnDiskIndexBuilder.java:180-194), so the segment rule PerSSTableIndexWriter.java:247 does not bound it. At the compaction/index-build default cap 0.15 GiB: ~0.7 GB per segment finish for 100-char values, ~1.85 GB for ~1000-char values (5-12x the cap). Up to 8 run at once on the shared SASI-General pool (PerSSTableIndexWriter.java:63-73), 6-15 GB against a default ½-RAM heap. Reached via compaction, CREATE CUSTOM INDEX on existing data (SASIIndexBuilder.java:85, OperationType.COMPACTION) or streaming. Not via memtable flush for literal text: the memtable suffix trie is accounted at ~L^2 B per term (TrieMemIndex.java:116-137,268-281).

**Row text (agent output):**

**SASI CONTAINS-mode suffix sort in `finish()` (SuffixSA) is not counted by the segment memory rule.** For a text (UTF8/Ascii) column indexed with `mode: CONTAINS`, `OnDiskIndexBuilder.finish` picks `SuffixSA` whatever the analyzer is. SuffixSA decodes every distinct term into a CharBuffer (2 B per char) and then allocates `long[charCount]`, one entry per character of every distinct term (8 B per char). `LongTimSort` adds a temporary array of up to n/2 longs (4 B per char). That is about 14 B of transient heap per indexed character. On top of that, each distinct suffix gets its own `DynamicTokenTreeBuilder` copy of its terms' token maps. A suffix shared by many terms (for example `.com`, `com`, `om`, `m` in an e-mail column) merges every such row's token, about 100–160 B per key, and a data block's worth of these containers stays live until the block is flushed. The only memory rule, `estimatedMemoryUse() < maxMemorySize`, counts 220+L B per distinct term and nothing that `finish()` allocates. At the compaction / index-build default cap (0.15 GiB estimate) a segment holds about 0.15 GiB × L/(220+L) characters. For L = 100 that is about 50 M chars, about 0.7 GB transient per segment finish. For L ≈ 1000 (just under MAX_TERM_SIZE) it is about 132 M chars, about 1.85 GB. That is 5–12× the cap, per segment. Up to 8 segments finish at once on the shared static SASI-General pool, so 6–15 GB, beyond a default heap (½ RAM, e.g. 8 GiB on a 16 GiB node). The memtable-flush path is not the way to reach it for literal text: the in-memory CONTAINS suffix trie is accounted in the memtable at about L² B per distinct term, so flushes stay small. Compaction, `CREATE CUSTOM INDEX` on existing data (SASIIndexBuilder) and streaming are not bounded that way.

**Where:** `index/sasi/disk/OnDiskIndexBuilder.java:254-258` (SuffixSA for CONTAINS text); `index/sasi/sa/SuffixSA.java:97-100` (CharBuffer per term), `:122` (`new long[charCount]`), `:142-147` (sort), `:193,205` (per-suffix `DynamicTokenTreeBuilder` copy); `utils/LongTimSort.java:138-140,607` (tmp array); `index/sasi/disk/DynamicTokenTreeBuilder.java:38-41,48-55`; `index/sasi/disk/OnDiskIndexBuilder.java:582,609,638` (containers held per block); rule `index/sasi/disk/PerSSTableIndexWriter.java:247`, estimate `OnDiskIndexBuilder.java:180-194`; caps `PerSSTableIndexWriter.java:365-369`, `conf/IndexMode.java:59-60,186-188`; pool `PerSSTableIndexWriter.java:63-73,349-352`; index build as COMPACTION `index/sasi/SASIIndexBuilder.java:85`; memtable trie accounting `index/sasi/memory/TrieMemIndex.java:60-62,116-137,268-281`

Full agent output: stage-5 autonomous draft of order 167 (stage 4/5 run of 2026-11-29).

## OC-670

**Case file:** `OnDiskIndexBuilder.BLOCK_SIZE-hasSpaceFor-sizeAfter--autonomous` (order 167) · **Agent:** autonomous · **Patterns:** —

**Summary:** SASI segment builders queued on the unbounded SASI-General/SASI-Memtable executor (PerSSTableIndexWriter.Index.scheduleSegmentFlush)

Each cap crossing (PerSSTableIndexWriter.java:247-251) submits a callable holding the full old builder (:254-261) to a static 8-thread pool whose queue is unbounded (ThreadPoolExecutorBuilder.java:160-168). The writer waits only at complete() (:150-154), after the whole SSTable (SASIIndexBuilder.java:78-119). The per-builder cap therefore does not bound the sum: live heap = queued+running segments x cap x SASI indexes on the table, with real heap 1.13-1.71x the estimate (stage-4 measured), ~0.17-0.27 GB per 0.15 GiB segment. For CONTAINS indexes finish (suffix sort with a comparator that UTF-8-encodes both suffixes per compare, SuffixSA.java:142-147, CharTerm.java:40-43) takes minutes per segment, while reading the next segment takes seconds. A 1 GB SSTable of ~100-char values gives ~13 segments, ~3 GB queued + 8 x ~0.7 GB finishing = ~9 GB. A 10 GB SSTable gives >25 GB. Both exceed a default 8 GiB heap.

**Row text (agent output):**

**Segment builders handed to the SASI flush executor have no back-pressure.** Each time a builder's estimate reaches the cap, `Index.add` swaps in a new builder and submits a callable that holds the full old builder until `finish()` completes on the SASI pool. The pool has 8 static threads shared by all tables, indexes and SSTables, with an **unbounded** queue (`queueLimit` unset gives `Integer.MAX_VALUE`). The writing thread waits only at `complete()`, at the end of the SSTable. So the cap bounds one builder, not the sum: live builder heap = (segments queued or finishing) × cap × (number of SASI indexes on the table). Stage 4 measured real builder heap at 1.13–1.71× the estimate (results §4.2 side reading), so each segment is about 0.17–0.27 GB at the 0.15 GiB default. When finish is slower than reading, the queue grows with SSTable size. This is the CONTAINS case of clue 1: sorting about 50 M suffixes with a comparator that UTF-8-encodes both suffixes on every compare takes minutes per segment, while reading the next 0.15 GiB of rows takes seconds. Building a CONTAINS index over a 1 GB SSTable of ~100-char values gives about 13 segments, about 3 GB queued, plus 8 running finishes of about 0.7 GB each, about 9 GB. A 10 GB SSTable gives about 130 segments, more than 25 GB. Either is beyond a default 8 GiB heap.

**Where:** `index/sasi/disk/PerSSTableIndexWriter.java:247-251` (submit when the cap is reached), `:254-261` (callable captures `builder`), `:63-73` (static pools of 8), `:150-154` (wait only at `complete`), `:299-304`; `concurrent/ThreadPoolExecutorBuilder.java:160-168` (unbounded queue); `index/sasi/SASIIndexBuilder.java:78-119` (whole SSTable fed before `completeSSTable`); `index/sasi/sa/SuffixSA.java:142-147` (slow comparator, `sa/CharTerm.java:40-43`)

Full agent output: stage-5 autonomous draft of order 167 (stage 4/5 run of 2026-11-29).

## OC-671

**Case file:** `OnDiskIndexBuilder.BLOCK_SIZE-hasSpaceFor-sizeAfter--autonomous` (order 167) · **Agent:** guided · **Patterns:** CP-1, CP-11, CP-12, CP-7

**Summary:** SASI CONTAINS-mode OnDiskIndexBuilder.finish(): SuffixSA long[charCount] suffix array + decoded CharBuffer per term

SuffixSA.java:41 decodes each term (2 B/char), SuffixSA.java:64 allocates new long[charCount] (8 B per char of every term in the segment), after the last segment-rule check (PerSSTableIndexWriter.java:247 compares only the add()-time estimate, OnDiskIndexBuilder.java:182,194, ~1 B/byte + ~220 B/term). ~10 KB transient per 1000-char term vs 1.22 KB charged (~8x). Compaction default segment 153.6 MiB est (~132k terms) -> ~1.3 GiB arrays + ~0.17 GiB builder per finishing segment, up to 8 at once in SASI-General (~12 GiB). Memtable flush (1 GiB cap, ~683 MiB memtable on 8 GiB heap, ~0.5M 1000-char rows) -> one ~4 GiB long[] + ~1 GiB chars while the memtable is live. Needs sasi_indexes_enabled and a CONTAINS index on text.

Full agent output: stage-5 guided draft of order 167 (stage 4/5 run of 2026-11-29).

## OC-672

**Case file:** `OnDiskIndexBuilder.BLOCK_SIZE-hasSpaceFor-sizeAfter--autonomous` (order 167) · **Agent:** guided · **Patterns:** CP-1, CP-8, CP-7

**Summary:** SASI OnDiskIndexBuilder heap vs its estimatedMemoryUse(), under the fixed 1 GiB memtable-flush segment cap

PerSSTableIndexWriter.java:247,368 caps the estimate (OnDiskIndexBuilder.java:182,194), which omits HashMap nodes/table, key ByteBuffer objects and real LongHashSet size; stage 4 measured real heap 1.13-1.71x the estimate (+~163 B per distinct term). Flush cap 1 GiB est (~1.7 GiB real) per SASI index per SSTable, fixed regardless of -Xmx, outside memtable_heap_space accounting, x indexes per table x 2 default flush writers (e.g. 2 indexes x 2 flushes ~7 GiB on an 8 GiB heap with 2 GiB of memtables; reachable with offheap_objects). Compaction default 153.6 MiB est ~260 MiB real per index per compaction.

Full agent output: stage-5 guided draft of order 167 (stage 4/5 run of 2026-11-29).

## OC-673

**Case file:** `OnDiskIndexBuilder.BLOCK_SIZE-hasSpaceFor-sizeAfter--autonomous` (order 167) · **Agent:** guided · **Patterns:** CP-3, CP-5, CP-7

**Summary:** SASI segment-flush builders queued on the static SASI-General/SASI-Memtable pools (8 threads, unbounded queue)

scheduleSegmentFlush captures the full builder and resets currentBuilder (PerSSTableIndexWriter.java:256-257), so the per-index charge returns to 0 while the old builder lives until finish() runs (:266) on a static 8-thread pool shared by all tables/indexes (:63,69-73) with an Integer.MAX_VALUE queue (ThreadPoolExecutorBuilder.java:163-166); nothing slows the producer. Live heap per index = current builder + all queued/finishing segments: ~260 MiB real per pending compaction segment (16-byte terms) to ~1.5 GiB (1000-char CONTAINS); 8 finishing ~2-12 GiB plus any queue from concurrent compactions or many SASI indexes.

Full agent output: stage-5 guided draft of order 167 (stage 4/5 run of 2026-11-29).

## OC-674

**Case file:** `MAX_ARRAY_SIZE-append-scratch_buffer_capacity--autonomous` (order 169) · **Agent:** autonomous · **Patterns:** —

**Summary:** per-thread SSTable row-body scratch DataOutputBuffer (direct, DataOutputBuffer.scratchBuffer) on flush/compaction threads

Grows to the 2,147,483,639 B MAX_ARRAY_SIZE cap with old+new buffers live during the copy, so up to ~3.87e9 B per thread (measured in stage 4). The row body is unbounded before that: max_mutation_size 16 MiB is per mutation, collection appends add up in one row, guardrails are off by default. The cap is far above the default MaxDirectMemorySize = RAM/4 (cassandra-env.sh:51-67); there are >= 2 compactors + 2 flush writers, plus chunk cache 512 MiB and networking 128 MiB. On a 16 GiB node one ~1.8-2.1 GB row compaction (3.87e9 + caches) exceeds 4.29e9 B. On a 32 GiB node R3 already reached 6.28e9 B absolute with one compactor, so a second compaction of a >= 1.2 GB row exceeds 8.59e9 B. The result is OOM 'Direct buffer memory' in expandToFit before validateReallocation (stage-4 c3); JVMStabilityInspector forces a heap OOM, then OnOutOfMemoryError kill -9. DataOutputBuffer.java:55,63-92,149-187; UnfilteredSerializer.java:193-204; DatabaseDescriptor.java:573-578,777-778,898-899; cassandra.yaml:899-912,2121-2122,2158-2169; JVMStabilityInspector.java:105-131,184-205; cassandra-env.sh:209

**Row text (agent output):**

**Per-thread SSTable row-body scratch buffer (direct memory) vs the default `MaxDirectMemorySize`.** Every flush/compaction thread serializes each row body into its thread-local `DataOutputBuffer.scratchBuffer`, which is `DIRECT` by default and grows ×2 then ×1.5 with old and new buffers live together during each copy. The only stop is `MAX_ARRAY_SIZE` (2,147,483,639 B per buffer), so one thread can hold ≈ 1.72e9 + 2.15e9 = **3.87e9 B** transiently (measured byte-exact in stage 4: U2 and R2/R3). Nothing caps the row body before that point: `max_mutation_size` (16 MiB at the default 32 MiB segment) limits one mutation, but appends to a non-frozen collection add up in one row, and the collection, item-count and partition-size guardrails are off by default (the partition guardrail only logs at SSTable write time). Compaction merges the pieces into one row. The JVM limit is much lower than the constant: `cassandra-env.sh` sets `MaxDirectMemorySize` = RAM/4 (≤ 15,872 MiB). On top of that, the chunk cache takes up to 512 MiB and networking up to 128 MiB of direct memory, and there are ≥ 2 compaction threads plus 2 flush writers, each with its own buffer. On a 16 GiB node (4,096 MiB = 4.29e9 B direct), one compaction of a 1.72–2.1 GB row body (3.87e9) plus the caches goes over the limit by itself. Two compactions of ~1.2 GB rows (2 × 2.87e9) also go over. On a 32 GiB node (8.59e9 B), stage 4's R3 already reached **6.28e9 B absolute** direct (2.41e9 baseline + 3.87e9) with a single compactor, so a second concurrent compaction of a ≥ 1.2 GB row (2.87e9) passes the limit. The result is `OutOfMemoryError: Direct buffer memory` in `allocateDirect` ← `expandToFit`, before the constant's check (stage 4 c3 observed this at 3 GiB). On a node, `JVMStabilityInspector` turns that into a forced heap OOM, and the shipped `-XX:OnOutOfMemoryError=kill -9 %p` then kills the process.

**Where:** `DataOutputBuffer.java:55,63-92` (direct scratch, freed only on `close()`), `:118` (cap), `:149-172` (growth, check), `:174-187` (allocate new before freeing old); `UnfilteredSerializer.java:193-204`; `SortedTableWriter.java:132-160`; `CompactionTask.java:222-233`; `DatabaseDescriptor.java:777-778` (`concurrent_compactors` ≥ 2), `:898-899` (`max_mutation_size`), `:573-577` (networking/file cache sizes); `conf/cassandra.yaml:899-912` (2 flush writers), `:2121-2122,2158-2169` (guardrails null/−1); `conf/cassandra-env.sh:51-67,153-159,209`; `conf/jvm11-server.options:63` (G1); `JVMStabilityInspector.java:105-131,184-205`; `ExecutionFailure.java:48-67`; stage-4 `run1/cluster/R3/summary.txt` (peak_direct 6,277,907,433), `run1/unit/c3-U2-2240.out`

Full agent output: stage-5 autonomous draft of order 169 (stage 4/5 run of 2026-11-29).

## OC-675

**Case file:** `MAX_ARRAY_SIZE-append-scratch_buffer_capacity--autonomous` (order 169) · **Agent:** autonomous · **Patterns:** —

**Summary:** the fully materialized merged row (all cells, incl. every non-frozen collection element) in heap, per compaction/flush thread

deserializeRowBody/readComplexColumn put every cell of the row into a Row.Builder, and Row.Merger builds the merged row before append serializes it. MAX_ARRAY_SIZE bounds only the serialized body and fires after the row is in heap. No default limit on cells per row (16 MiB per mutation adds up; collection/items/partition guardrails off). Heap per cell ~100 B (ArrayCell + byte[] value + CellPath + byte[] path + BTree slot) vs ~10-12 B serialized for map<int,int>: ~8-10x. A ~0.8 GB row body (~7e7 cells) needs ~7-8 GB live heap per compacting thread, i.e. the whole default heap (RAM/2, G1) on a 16 GiB node; a body near the 2 GiB cap needs ~18-20 GB; >= 2 compactors double it. With 1 MiB values the ratio is ~1x: stage-4 heap peak 9.08e9 B (12 GiB heap) for the 2.35 GB R3 row. UnfilteredSerializer.java:564-635,662-690; Row.java:694-700; CompactionTask.java:222-226; DatabaseDescriptor.java:777-778,898-899; cassandra.yaml:2158-2169; cassandra-env.sh:51-67

**Row text (agent output):**

**The whole merged row is held in heap by each compaction (and flush) thread. `MAX_ARRAY_SIZE` bounds only the serialized body, and it fires after the row is already in memory.** Cassandra deserializes a row completely: `deserializeRowBody` adds every cell, including every element of a non-frozen collection, to a `Row.Builder`. `Row.Merger` then builds the merged row before `append` serializes it into the scratch buffer. No setting limits the number of cells in a row at defaults (same reasons as #1: 16 MiB per mutation adds up, guardrails off). The heap a row uses can be far larger than its serialized body. With 1 MiB values the ratio is ≈ 1× (stage 4: heap peak 9.08e9 B with a 12 GiB heap for the 2.35 GB row in R3, 8.19e9 in R2, 3.59e9 in R1; these peaks include garbage). With small cells, e.g. `map<int,int>`, the serialized body is ~10–12 B per cell, but each deserialized cell is an `ArrayCell` (~40 B) + `byte[]` value (~24 B) + `CellPath` with its `byte[]` (~40 B) + a BTree slot. That is ~100 B, or **~8–10× amplification**. So a row body of only ~0.8 GB (≈ 7e7 cells) needs ≈ 7–8 GB of live heap per compacting thread. That is the entire default heap on a 16 GiB node (RAM/2 = 8 GiB with G1), and memtables (¼ heap) are also live. With ≥ 2 concurrent compactors, two such rows double it. A body just under the 2 GiB cap (~1.8e8 cells) needs ~18–20 GB per thread, which is above half of the 31 GiB maximum default heap. The result is a heap `OutOfMemoryError` long before `validateReallocation` can throw.

**Where:** `UnfilteredSerializer.java:564-635` (`deserializeRowBody` builds the full row), `:662-690` (`readComplexColumn`: all collection cells into the builder); `Row.java:694-700` (`Row.Merger`); `BufferCell.java:35-43` / cell fields; `SortedTableWriter.java:132-160`; `CompactionTask.java:222-226`; `DatabaseDescriptor.java:777-778,898-899`; `conf/cassandra.yaml:2158-2169`; `conf/cassandra-env.sh:51-67`; `conf/jvm11-server.options:63`; stage-4 `run1/cluster/R1..R3/summary.txt` (peak_heap_used)

Full agent output: stage-5 autonomous draft of order 169 (stage 4/5 run of 2026-11-29).

## OC-676

**Case file:** `MAX_ARRAY_SIZE-append-scratch_buffer_capacity--autonomous` (order 169) · **Agent:** guided · **Patterns:** CP-1, CP-6, CP-7, CP-8, CP-9, CP-11, CP-12

**Summary:** DataOutputBuffer.scratchBuffer: per-thread direct buffer holding each whole SSTable row body (SortedTableWriter.append -> UnfilteredSerializer.serialize)

The MAX_ARRAY_SIZE cap (2,147,483,639 B) is per buffer and checked only at saturation (DataOutputBuffer.java:149-155). expandToFit (:174-188) holds the old and new buffers at once: measured peak 3,867,439,949 B = 1.8x the cap (stage 4 U2/R2/R3). Growth never checks free direct memory, and nothing caps the sum over threads: at defaults 2 compactors + 2 flush writers + stream receivers (DatabaseDescriptor.java:753-755,777-778; CassandraStreamReader.java:200). Default MaxDirectMemorySize = RAM/4 from host free -m, <= 8,321,499,136 B (cassandra-env.sh:58-67), shared with the chunk cache (512 MiB) and the networking pool (128 MiB). At 16 GiB RAM one row body >= ~1.72e9 B gives OOM Direct buffer memory before the graceful PartitionSerializationException (stage-4 c3 shows this order); JVMStabilityInspector forces a heap OOM -> kill -9 -> the node dies. At the largest default direct limit, two concurrent such compactions need ~8.41e9 B > 8.32e9 B.

Full agent output: stage-5 guided draft of order 169 (stage 4/5 run of 2026-11-29).

## OC-677

**Case file:** `MAX_ARRAY_SIZE-append-scratch_buffer_capacity--autonomous` (order 169) · **Agent:** guided · **Patterns:** CP-2, CP-8, CP-11, CP-12

**Summary:** Heap Row objects of one wide multi-cell-collection row, materialized whole by reads, the compaction merge and streaming (UnfilteredSerializer.deserializeRowBody :564-635, Row.Merger Row.java:694-730)

Each write is bounded by max_mutation_size (16 MiB, Mutation.java:169-177), but the accumulated row is not: the collection guardrails check only the added elements (Maps.java:476-488, by design), and collection/items/partition-size/read-size guardrails ship off (cassandra.yaml:2015-2026,2121-2122,2160,2169). Stage 4 R3 built a 2.35e9 B row from 160 accepted 14 MiB updates. MAX_ARRAY_SIZE acts only on the SSTable write, after the row is on the heap, and never on reads; SSTable-write guardrails only warn, after the fact (SortedTableWriter.java:244,393-428). Each concurrent SELECT of the partition holds >= 2.35e9 B on the heap plus the response (concurrent_reads 32), and so does each compaction of it: about 3 concurrent reads exceed the default 8 GiB heap at 16 GiB RAM.

Full agent output: stage-5 guided draft of order 169 (stage 4/5 run of 2026-11-29).

## OC-678

**Case file:** `max_array_size-saturatedarraysizecast-size--autonomous` (order 172) · **Agent:** autonomous · **Patterns:** —

**Summary:** ReadResponse.LocalDataResponse.build heap DataOutputBuffer (whole read result per local/replica read)

Each read serializes its whole result into one heap DOB (ReadResponse.java:196-207). MAX_ARRAY_SIZE caps only one buffer at 2147483639 B (DataOutputBuffer.java:118-155). No aggregate or byte bound: read thresholds are off (Config.java:526-530), pages count rows, concurrent_reads is 32, and the 128 MiB internode cap is checked only at send (OutboundConnection.java:331). Growth is x1.5, so the last copy holds old+new: about 3.4-3.6 GiB for one read, as stage 4 measured (1719979288 then 2147483656 B arrays; heap +9 GiB in one 4 s read). The coordinator's ResultSet decode copies every value again (ByteBufferUtil.java:444-451). At the default heap of min(1/2 RAM, 15.5 GiB), 4-5 concurrent ~1.5 GB reads, or 1-2 on a 16 GiB node, exceed it; 32 x 2 GiB = 64 GiB.

**Row text (agent output):**

**Whole-result heap `DataOutputBuffer` of every read, with no aggregate or byte bound.** Every local or replica read serializes its entire result into one `new DataOutputBuffer()` on the heap before anything is sent. `MAX_ARRAY_SIZE` caps only that one buffer at 2147483639 B; nothing caps the sum or a single read below 2 GiB: read size thresholds are off by default, the page size is a row count (a 5000-row default page of 100 KiB rows is ~500 MB; paging off reads the whole partition), and up to `concurrent_reads` = 32 reads build such buffers at once on the ReadStage. Growth is ×1.5 above 64 MiB, so the last copy holds old + new (~1.5× + 1×). Stage 4 measured this: one read allocated a 1719979288 B then a 2147483656 B array (≈3.6 GiB live during the copy) and heap use rose 2.68 → 11.77 GiB within that one 4 s read; a 420 MB result left a 509623504 B array; the node served 420 MB in 959 ms, so the 5 s read timeout does not stop reads of hundreds of MB. A replica builds the full buffer before the 128 MiB internode message cap is checked at send, so the cap does not limit it. On a coordinator a successful read also keeps a second copy: each cell value is copied into its own `byte[]` when the response is decoded for the `ResultSet` (plus the encoded response, see #2), so one ~1.4 GB result takes ~4–5 GiB. **Size at defaults:** max heap = min(½ RAM, 15.5 GiB). 4–5 concurrent reads of ~1.5 GB partitions (≈3.4 GiB each at the last growth) exceed 15.5 GiB, and 32 × 2 GiB = 64 GiB. On a 16 GiB node (8 GiB heap), one or two such reads are enough. A 2 GiB humongous array also needs 128 contiguous 16 MiB G1 regions.

**Where:** `io/util/DataOutputBuffer.java:118,121-125,149-155,158-172,174-182`; `db/ReadResponse.java:196-207` (build), `:248-262` (decode); `db/ReadCommand.java:366-383`; `db/ReadCommandVerbHandler.java:93-96`; `net/OutboundConnection.java:331-332` + `config/DatabaseDescriptor.java:990-996` (128 MiB cap checked only at send); `db/ReadCommand.java:777-792` (timeout abort only); `config/Config.java:526-530` + `conf/cassandra.yaml:2015-2026` (thresholds off); `conf/cassandra.yaml:722` (concurrent_reads 32); `db/marshal/AbstractType.java:582-599` → `db/marshal/ByteBufferAccessor.java:100-102` → `utils/ByteBufferUtil.java:444-451` (copy per value); `conf/cassandra-env.sh:51-67` (heap default)

Full agent output: stage-5 autonomous draft of order 172 (stage 4/5 run of 2026-11-29).

## OC-679

**Case file:** `max_array_size-saturatedarraysizecast-size--autonomous` (order 172) · **Agent:** autonomous · **Patterns:** —

**Summary:** Native-transport outbound response buffers (encoded CQL result ByteBuf / v5 frames in Netty ChannelOutboundBuffer, direct memory)

The full response is encoded into a direct pooled ByteBuf (CBUtil.java:60). For v5 it is copied into frames from the networking BufferPool, which overflows to allocateDirect (BufferPool.java:214-239, FrameEncoder.java:64). Each frame goes out with writeAndFlush and no writability check (Flusher.java:163-206); the water mark (PipelineConfigurator.java:139) is never read, and autoRead throttles only inbound bytes (PreV5Handlers.java:224-236). A slow client therefore pins the whole result in direct memory; stage 4 saw a 420 MB result take 544 s to drain while the read itself took 959 ms. Default MaxDirectMemorySize is 1/4 RAM, at most 7.75 GiB: about 20 slow ~400 MB responses in flight cause 'OutOfMemoryError: Direct buffer memory'.

**Row text (agent output):**

**Encoded CQL responses wait in the Netty outbound buffer with no bound or writability check.** The coordinator encodes the full response into a direct `ByteBuf` (pooled, prefers direct). For protocol v5 it copies that into ~128 KiB frames taken from the networking `BufferPool`, which falls back to `ByteBuffer.allocateDirect` when the pool is used up. It then calls `writeAndFlush` on each frame without checking `isWritable()`. Nothing in the native transport reads channel writability: the 8/32 KiB water mark is set and ignored, and `setAutoRead(false)` is used only for inbound request bytes. So the whole response stays in direct memory until the client's TCP window drains it. A small `SELECT` costs almost nothing against the inbound request-byte limits, and one connection can have thousands of stream IDs in flight. Stage 4 fits this picture: a 420 MB result took 544 s to reach a slow (pure-Python) client while the node finished the read in 959 ms. **Size at defaults:** MaxDirectMemorySize = ¼ RAM, at most 7.75 GiB. About 20 slow-read responses of ~400 MB in flight (one client, many streams, or several clients) reach it, giving `OutOfMemoryError: Direct buffer memory`. Results up to the 2 GiB per-read ceiling make that a handful of requests.

**Where:** `transport/Flusher.java:143-146` (v4 write), `:149-155,163-199` (large v5 message split into frames), `:201-206` (writeAndFlush, no writability check); `net/FrameEncoder.java:58-64` + `utils/memory/BufferPool.java:214-239` (off-heap pool, overflow `allocateDirect`); `transport/CBUtil.java:59-60` (pooled direct allocator); `transport/PipelineConfigurator.java:138-139` (water mark set, never read; `grep isWritable` over `transport/` is empty); `transport/PreV5Handlers.java:224-236` (autoRead is for inbound only); `conf/cassandra-env.sh:60-67,140,158` (direct memory default)

Full agent output: stage-5 autonomous draft of order 172 (stage 4/5 run of 2026-11-29).

## OC-680

**Case file:** `max_array_size-saturatedarraysizecast-size--autonomous` (order 172) · **Agent:** guided · **Patterns:** CP-12, CP-2, CP-7, CP-6, CP-8, CP-1, CP-10

**Summary:** Read-path result buffer: ReadResponse.LocalDataResponse.build serializes a whole data-read result into one heap DataOutputBuffer (ReadResponse.java:196-207), bounded only by MAX_ARRAY_SIZE = 2 GiB per buffer

No byte limit precedes it at defaults: read_thresholds_enabled=false and local/coordinator read-size fail thresholds null (Config.java:526-530); pages counted in rows (SelectStatement.java:1923), unpaged when pageSize<=0 (:338); remote replies rejected at internode_max_message_size (128 MiB) only after the DOB is built (OutboundConnection.java:331), coordinator-local reads never. Growth keeps old+new live (DataOutputBuffer.java:178-180): stage 4 measured 3.6 GiB for one read and heap-used +9.1 GiB in 4 s (C3, 16 GiB heap); coordinator re-materializes rows (SelectStatement.java:1004). Per-read cap x concurrent_reads 32, no aggregate. Default heap = 1/2 RAM: on a 16 GiB host two concurrent unpaged reads of ~1.5 GB partitions, or one on an <=8 GiB host, exceed the heap -> OutOfMemoryError -> kill -9 (cassandra-env.sh:209, JVMStabilityInspector.java:108-131).

Full agent output: stage-5 guided draft of order 172 (stage 4/5 run of 2026-11-29).

## OC-681

**Case file:** `max_array_size-saturatedarraysizecast-size--autonomous` (order 172) · **Agent:** guided · **Patterns:** CP-12, CP-7, CP-8, CP-6

**Summary:** Thread-local direct scratch DataOutputBuffer used for each SSTable row body on flush/compaction (UnfilteredSerializer.java:193-205; DataOutputBuffer.java:55,84-88), bounded only by MAX_ARRAY_SIZE = 2 GiB per thread

A row is bounded per write (max_mutation_size 16 MiB) but not across writes; collection/column guardrails ship off (Config.java:917-920), so a collection or many columns appended over many writes merge into one large row at compaction. Each of concurrent_compactors (2 at defaults, DatabaseDescriptor.java:777-778) and 2 flush writers grows its own direct scratch to the row size, old+new coexisting during growth (~1.67x, DataOutputBuffer.java:178-188). Default MaxDirectMemorySize = 1/4 RAM (cassandra-env.sh:66,139-158), shared with the chunk cache (min(512 MiB, heap/4)) and networking: on a 16 GiB host (4 GiB direct) two compactions writing ~1 GiB rows need ~5 GiB transient direct -> 'Direct buffer memory' OOM, forced into a heap OOM and the kill hook (JVMStabilityInspector.java:184-205).

Full agent output: stage-5 guided draft of order 172 (stage 4/5 run of 2026-11-29).

## OC-682

**Case file:** `MAX_ARRAY_SIZE-checkedArraySizeCast-size--autonomous` (order 173) · **Agent:** autonomous · **Patterns:** —

**Summary:** Read result materialized whole: ReadResponse.LocalDataResponse.build's heap DataOutputBuffer (capacity up to 1.5x result, plus the old array during growth), the deserialized cell copies, and the direct CQL response ByteBuf (Message.encode) plus v5 frame copies

MAX_ARRAY_SIZE caps only one DOB (DataOutputBuffer.java:118,124,152-153). A paging-off read, or a row-counted page (default 5000 rows), up to ~1.9 GB succeeds and holds the DOB (ReadResponse.java:197-203; duplicate keeps the backing array, DataOutputBuffer.java:227-240; 1.72e9+2.15e9 B transient at the last growth, :178-181), a full copy of the cells (ByteBufferUtil.java:444-451), and the whole response in one pooled direct ByteBuf (Message.java:338,367; CBUtil.java:60), then v5 frame copies flushed without a writability check (Flusher.java:163-206). No byte limit at defaults: read thresholds disabled/null and partition_size null (Config.java:526-532,910-911); page guardrail -1 and in rows (Config.java:873-874); internode_max_message_size 128 MiB is checked only after the replica has built the buffer (OutboundConnection.java:330-332); concurrency only by concurrent_reads=32. Stage 4 measured one 1.89e9 B read taking a 12 GiB heap from 4.41e9 to 11.25e9 B (87%), and an over-cap read +3.98e9 B before the BOE. At the default 8 GiB heap on a 16 GiB node, 2-3 concurrent ~1.9 GB reads or ~8 concurrent ~500 MB reads exceed the heap.

**Row text (agent output):**

**A read result is built whole in memory, several times over, and the only size stop is the 2 GiB per-buffer cap.** A data read serializes the full result (a whole partition when paging is off, or a page counted in **rows**: a driver's default 5000 rows) into one heap `new DataOutputBuffer()` (`ReadResponse.java:197-203`, called at `StorageProxy.java:2211` for local reads and `ReadCommandVerbHandler.java:95` on replicas). `MAX_ARRAY_SIZE` caps only that one buffer (`DataOutputBuffer.java:118,124,152-153`). Up to the cap the read succeeds, and while it runs the node holds: (a) the buffer, whose capacity is up to 1.5×S because it grows by 1.5× above 64 MiB (`:163-169`), plus the previous array during each copy (`:178-181`), so ≈ 1.72e9 + 2.15e9 B at the last growth. `buffer()` returns a duplicate that keeps the whole backing array alive (`:227-240`); (b) a second copy, because deserialization copies every cell value into a new `byte[]` (`ByteBufferAccessor.java:100-102` → `ByteBufferUtil.java:444-451`); (c) a third copy for the client: the whole CQL response goes into one ByteBuf of `messageSize` from the pooled **direct** allocator (`Message.java:338,367`; `CBUtil.java:60`). Under protocol v5 that body is then copied again into 128 KiB frames that are written and flushed with no check on writability (`Flusher.java:163-199,201-206`). **No byte limit applies on this path at defaults:** `read_thresholds_enabled=false`, every `*_read_size_*_threshold` is null, and so are `partition_size_*` (`Config.java:526-532,910-911`; commented out in `cassandra.yaml:2015-2026`). The page-size guardrail is −1 and counts rows (`Config.java:873-874`, `SelectStatement.java:517`). `native_transport_max_frame_size` checks only inbound frames, and `native_transport_max_request_data_in_flight` counts request bytes, not response bytes. The internode cap (`internode_max_message_size`, default 128 MiB, `DatabaseDescriptor.java:991-996`) is checked only at `OutboundConnection.java:330-332`, after the replica has already built the full buffer. Concurrency is bounded only by thread counts (`concurrent_reads=32`, `Config.java:179`). An over-cap read also allocates the full ≈ 3.9 GB before it fails with BOE. **Size measured in stage 4** (12 GiB heap; results §4.1): one paging-off read of a 1.89e9 B partition (stock N=1800, under the cap, `READ_OK`) took heap used from 4.41e9 to 11.25e9 B, which is 87 % of the heap from one query. The failing N=2600 read raised the heap by 3.98e9 B. **At defaults** (`cassandra-env.sh:58-66`: heap = ½ RAM, max 15.5 GB; direct = ¼ RAM), a 16 GiB node has an 8 GiB heap. There, 2–3 concurrent reads of ~1.9 GB partitions, or ~8 concurrent reads of ~500 MB results (≈ 0.5 GB buffer + 0.5 GB copied cells each, plus 0.5 GB direct), go past the heap. Partitions or pages that large are reachable with ordinary 1 MiB writes (each write is under `max_mutation_size`, 16 MiB).

**Where:** `ReadResponse.java:197-203`; `DataOutputBuffer.java:118,124,152-153,163-169,178-181,227-240`; `ByteBufferUtil.java:444-451`; `Message.java:338,367`; `CBUtil.java:60`; `Flusher.java:163-206`; `Config.java:179,526-532,873-874,910-911`; `OutboundConnection.java:330-332`; `ReadCommandVerbHandler.java:95`; `StorageProxy.java:2211`

Full agent output: stage-5 autonomous draft of order 173 (stage 4/5 run of 2026-11-29).

## OC-683

**Case file:** `MAX_ARRAY_SIZE-checkedArraySizeCast-size--autonomous` (order 173) · **Agent:** autonomous · **Patterns:** —

**Summary:** DataOutputBuffer.scratchBuffer (thread-local, direct by default) used for every SSTable row body in UnfilteredSerializer.serialize

Row bodies for SSTables are serialized into the per-thread direct scratch DOB (UnfilteredSerializer.java:193-204; DIRECT default, DataOutputBuffer.java:55,84-89). It grows to MAX_ARRAY_SIZE with old and new direct buffers both live during each copy (:163-169,178-188) and is trimmed only on close (:71-81). A row can exceed max_mutation_size (16 MiB per write) by accumulating writes, because collection_size and partition_size are null by default (Config.java:910-918), and compaction writes it as one body. Per compaction/flush thread that is up to ~2.15e9+1.43e9 B direct at the cap. With concurrent_compactors>=2 (DatabaseDescriptor.java:777-778) plus flush writers, ~7 GB exceeds the default direct limit of 1/4 RAM (4 GiB on a 16 GiB node, cassandra-env.sh:66): OutOfMemoryError: Direct buffer memory. Code-only; not exercised by stage 4.

**Row text (agent output):**

**The thread-local direct scratch buffer used for every SSTable row can grow to 2 GiB per writer thread, and nothing bounds the total across threads.** For SSTable output, each row body is serialized into `DataOutputBuffer.scratchBuffer` (`UnfilteredSerializer.java:193-204`). That buffer is **direct** by default (`DataOutputBuffer.java:55,84-89`). It grows by the same doubling/1.5× policy up to `MAX_ARRAY_SIZE`, and old and new direct buffers are both live during each copy (`:178-188`; the old one is freed only in `setBuffer`). It is trimmed back to 128 B only on `close()` and only when larger than 1 MiB (`:71-81`). A single write is capped at `max_mutation_size` (16 MiB), but no default limit stops a row from growing across writes: a non-frozen collection or many columns, with `collection_size_*` and `partition_size_*` null (`Config.java:910-918`). Compaction then writes that row as one body. Each compaction or flush thread therefore holds up to row size in direct memory, plus ≈ 0.67× more during the last growth: up to ≈ 2.15e9 + 1.43e9 B per thread at the cap. With `concurrent_compactors` ≥ 2 (`DatabaseDescriptor.java:777-778`) plus flush writers, 2 threads × ≈ 3.6 GB ≈ 7.2 GB exceeds the default direct-memory limit, which is ¼ RAM (4 GiB on a 16 GiB node, `cassandra-env.sh:66`). The result is `OutOfMemoryError: Direct buffer memory`. Smaller rows (~1 GB) on 2–3 threads approach the limit.

**Where:** `UnfilteredSerializer.java:193-204`; `DataOutputBuffer.java:55,63-92,163-169,178-188`; `Config.java:910-918`; `DatabaseDescriptor.java:777-778`; `cassandra-env.sh:58-66`

Full agent output: stage-5 autonomous draft of order 173 (stage 4/5 run of 2026-11-29).

## OC-684

**Case file:** `MAX_ARRAY_SIZE-checkedArraySizeCast-size--autonomous` (order 173) · **Agent:** guided · **Patterns:** CP-12, CP-7, CP-1, CP-6, CP-8

**Summary:** ReadResponse.LocalDataResponse.build heap DataOutputBuffer holding a whole unpaged read result (local read on the coordinator-replica), one per concurrent read

Whole result serialized into one new DataOutputBuffer (ReadResponse.java:197-203) via StorageProxy.java:2211, no size check on the local path; only stop is MAX_ARRAY_SIZE per buffer (DataOutputBuffer.java:124,153). Per read ~ final capacity (<=1.5xS, <=2.15e9) + old buffer during last growth (DataOutputBuffer.java:178-181) + encoded native body ~S direct (Message.java:367). Stage 4 measured a 3.98e9 B heap rise (1.85x the cap) for one failing read, and 4.41e9->11.25e9 used on a 12 GiB heap for one successful 1.89e9 read. concurrent_reads=32 (Config.java:179); read_thresholds_enabled=false, local/coordinator read-size fail null, page_size_fail_threshold -1, partition_size and collection_size fail null (Config.java:526-530,911,918). Default heap 8-15.5 GiB (cassandra-env.sh:51-66): 2 concurrent unpaged reads of a ~1.9 GB partition exceed 8 GiB; a >2 GiB result allocates ~3.9 GB before the BOE, repeated on each retry.

Full agent output: stage-5 guided draft of order 173 (stage 4/5 run of 2026-11-29).

## OC-685

**Case file:** `MAX_ARRAY_SIZE-checkedArraySizeCast-size--autonomous` (order 173) · **Agent:** guided · **Patterns:** CP-11, CP-6, CP-7

**Summary:** Replica-side read reply DataOutputBuffer built by ReadCommandVerbHandler before the 128 MiB internode_max_message_size check

ReadCommandVerbHandler.java:95 builds the whole reply (ReadResponse.java:197-203), then sends; internode_max_message_size (default 128 MiB, DatabaseDescriptor.java:990-996, Config.java:252,259) is checked only at enqueue (OutboundConnection.java:330-332). Replies of 128 MiB-2 GiB are doomed but cost up to 1.5xS + old copy (~3.9 GB at S~1.9 GB) per attempt; coordinator times out (5 s) and speculative/client retries repeat it on the next replica; up to 32 concurrent per replica.

Full agent output: stage-5 guided draft of order 173 (stage 4/5 run of 2026-11-29).

## OC-686

**Case file:** `MAX_ARRAY_SIZE-checkedArraySizeCast-size--autonomous` (order 173) · **Agent:** guided · **Patterns:** CP-11, CP-7, CP-12

**Summary:** Thread-local direct scratch DataOutputBuffer (DataOutputBuffer.scratchBuffer) holding one whole row body in UnfilteredSerializer on flush/compaction threads

UnfilteredSerializer.java:195-203 serializes each row body into the direct scratch DOB (DataOutputBuffer.java:55,84-89) for sstable writes; the 1 MiB recycle cap is applied only at close() (DataOutputBuffer.java:71-81), so in use it grows to the row size, up to 2.15e9 + old copy (~3.6-3.9 GB direct). A merged row (non-frozen collection or many columns written by many <=16 MiB mutations) is not bounded by max_mutation_size; collection_size_fail_threshold is off (Config.java:918). 2-8 compaction threads (DatabaseDescriptor.java:777-778) plus flush writers each own one; direct limit = heap by default, shared with other direct pools. Close to phase-2 S1's 'in-use scratch grows unchecked' shape (CP-11 example); may be covered.

Full agent output: stage-5 guided draft of order 173 (stage 4/5 run of 2026-11-29).

## OC-687

**Case file:** `highWaterMark-waitForSpace-flushing--autonomous` (order 180) · **Agent:** autonomous · **Patterns:** —

**Summary:** sender networking-pool/direct 8 KiB staging buffers carrying the serialized CassandraStreamHeader (CompressionInfo chunk list) via AsyncStreamingOutputPlus.doFlush

doFlush uses beginFlush(byteCount, 0, Integer.MAX_VALUE) (AsyncStreamingOutputPlus.java:79-94), so header bytes bypass highWaterMark and the rate limiter until out.flush() (CassandraOutgoingFile.java:157-161,170-171); the header carries 12 B per 16 KiB chunk of the transferred sections (CompressionInfo.java:176-180), also on the entire-SSTable path; a 200 GiB-uncompressed STCS SSTable gives ~150 MiB of direct memory in flight per file to a slow peer, up to availableProcessors() files node-wide (StreamingMultiplexedChannel.java:94-98), spilling past the 128 MiB networking pool to allocateDirect (BufferPool.java:233-239), bounded only by MaxDirectMemorySize (default RAM/4)

**Row text (agent output):**

**The serialized stream header (the SSTable's compression chunk list) goes out through the unthrottled staging-buffer path, so the watermark does not bound it.** Before a file's data is sent, the sender serializes `CassandraStreamHeader` into the `AsyncStreamingOutputPlus` and then calls `out.flush()`. The header includes `CompressionInfo`, which is 12 bytes (`long` offset + `int` length) for every compressed chunk in the transferred sections. Every time the 8 KiB staging buffer fills, `doFlush` calls `beginFlush(byteCount, 0, Integer.MAX_VALUE)`, which never parks, hands the buffer to Netty and takes a fresh 8 KiB buffer from the networking pool. No rate limiter applies either. The writer only waits at the `flush()` that follows, by which point the whole header is already in flight. This is a gap in the case's A3 step 6 ("at most one such buffer is outstanding … at most 8 KiB"), which holds before a chunk's check but not while the header is being written. The header is not small. The lazy `CompressionInfo` covers the file's sections, and the entire-SSTable path (the default, `stream_entire_sstables: true`) still builds and sends `CompressionInfo` over the whole file even though zero-copy does not need it. **Size at defaults** (16 KiB `chunk_length`): 12 B per 16 KiB of uncompressed data streamed from the file, about 0.07 %. A 200 GiB (uncompressed) SizeTiered SSTable, the default compaction, gives 13.1 M chunks and about 150 MiB of off-heap memory in flight for one file to a slow or stalled peer, against the 64 KiB bound the case verified. Up to `availableProcessors()` files can be sent at once node-wide (the static semaphore), so 10 large files give about 1.5 GiB. Past the 128 MiB `networking_cache_size` the pool falls back to unpooled `allocateDirect`, so the only stop is `MaxDirectMemorySize`, which defaults to RAM/4 (for example 4 GiB on a 16 GiB host), and the failure is a direct-buffer OOM.

**Where:** `db/streaming/CassandraOutgoingFile.java:79-81` (CompressionInfo always lazy-built when compressed), `:157-161` (entire-SSTable: header serialize, then `out.flush()`), `:170-171` (legacy path same); `db/streaming/CassandraStreamHeader.java:172`; `db/streaming/CompressionInfo.java:176-180` (12 B/chunk loop); `io/compress/CompressionMetadata.java:555-559`; `io/util/BufferedDataOutputStreamPlus.java:142-147` (`doFlush(1)` when full); `net/AsyncStreamingOutputPlus.java:72-76,79-94` (`beginFlush(byteCount, 0, Integer.MAX_VALUE)`, new 8 KiB pool buffer); `net/AsyncChannelOutputPlus.java:134-141,226-230` (no wait until `flush()`); `streaming/async/StreamingMultiplexedChannel.java:94-98`; `utils/memory/BufferPool.java:233-239`; `utils/memory/BufferPools.java:44`; `schema/CompressionParams.java:48`; `conf/cassandra-env.sh:58-67`

Full agent output: stage-5 autonomous draft of order 180 (stage 4/5 run of 2026-11-29).

## OC-688

**Case file:** `highWaterMark-waitForSpace-flushing--autonomous` (order 180) · **Agent:** autonomous · **Patterns:** —

**Summary:** on-heap CompressionMetadata.Chunk objects for a streamed SSTable: sender TreeSet + cached Chunk[] in lazy CompressionInfo, receiver deserialized Chunk[]

getChunksForSections builds a TreeSet of one Chunk per 16 KiB chunk then toArray (CompressionMetadata.java:314-338), cached for the file's life (CompressionInfo.java:128-146); the receiver allocates new Chunk[chunkCount] plus per-entry Chunk (CompressionInfo.java:185-198) and holds them through the receive (CompressedInputStream.java:86); no limit beyond SSTable size; ~65 B transient / ~28 B retained per chunk, so a 200 GiB-uncompressed SSTable is ~850 MiB transient + ~370 MiB retained on the sender and ~370 MiB on the receiver per file; up to availableProcessors() concurrent files per sender vs the default heap min(RAM/2, 31 GiB)

**Row text (agent output):**

**The same chunk list is built on-heap as objects on both the sender and the receiver, and no limit bounds it.** On the sender, `CompressionInfo.chunks()` calls `CompressionMetadata.getChunksForSections`. That method puts one `Chunk` object per chunk into a `TreeSet` and then copies them into a `Chunk[]`, which the lazy instance caches for the life of the outgoing file. On the receiver, `CompressionInfoSerializer.deserialize` allocates `new Chunk[chunkCount]` plus one `Chunk` per entry, and holds them for the whole receive (`CompressedInputStream` iterates the array). Nothing bounds the count except the SSTable's size and the transferred sections. The same applies on the entire-SSTable path, where the data itself needs no chunk list. **Size at defaults:** about 24 B (`Chunk`) + 4 B (array slot) retained, plus about 40 B per `TreeMap` entry while it is being built, so roughly 65 B transient and 28 B retained per chunk. A 200 GiB (uncompressed) SSTable is 13.1 M chunks: about 850 MiB of transient heap and about 370 MiB retained on the sender per file, and about 370 MiB on the receiver per incoming file. Up to `availableProcessors()` concurrent outgoing files per sender, and a receiver bootstrapping or rebuilding from several senders takes concurrent files from each, so a handful of large STCS SSTables reaches the default heap (`min(RAM/2, 31 GiB)`, for example 8 GiB on a 16 GiB host).

**Where:** `io/compress/CompressionMetadata.java:314-338` (TreeSet of `new Chunk`, `toArray`), `:504-512` (Chunk: long + int); `db/streaming/CompressionInfo.java:128-146` (lazy, cached `chunks`), `:185-198` (`new Chunk[chunkCount]` + per-entry `new Chunk`); `db/streaming/CompressedInputStream.java:86`; `db/streaming/CassandraOutgoingFile.java:79-81,157-160`; `streaming/async/StreamingMultiplexedChannel.java:94-98`; `conf/cassandra-env.sh:50-67`

Full agent output: stage-5 autonomous draft of order 180 (stage 4/5 run of 2026-11-29).

## OC-689

**Case file:** `highWaterMark-waitForSpace-flushing--autonomous` (order 180) · **Agent:** guided · **Patterns:** CP-10, CP-6, CP-5

**Summary:** Serialized CassandraStreamHeader (CompressionInfo chunk list, 12 B per 16 KiB chunk) in 8 KiB staging buffers flushed by AsyncStreamingOutputPlus.doFlush with beginFlush(n, 0, Integer.MAX_VALUE), held in Netty's outbound buffer (networking pool, then unpooled direct)

doFlush bypasses the water marks and the rate limiter (net/AsyncStreamingOutputPlus.java:89-93); the whole header is written before out.flush() (db/streaming/CassandraOutgoingFile.java:159-161,170-171) for every compressed SSTable incl. entire-SSTable streaming (CompressionInfo.java:176-180, CompressionMetadata.java:555-558, CompressionParams.java:48 = 16 KiB). ~768 KiB per GiB uncompressed: ~75 MiB for a 100 GiB-uncompressed SSTable vs the 64 KiB bound, x up to nproc concurrent transfers (StreamingMultiplexedChannel.java:98); past the 128 MiB pool it falls back to allocateDirect (BufferPool.java:442-450,923), bounded only by MaxDirectMemorySize; a stopped peer keeps it (no timeout). The case's A3 step 6 ('adds at most 8 KiB') misses this path.

Full agent output: stage-5 guided draft of order 180 (stage 4/5 run of 2026-11-29).

## OC-690

**Case file:** `highWaterMark-waitForSpace-flushing--autonomous` (order 180) · **Agent:** guided · **Patterns:** CP-9, CP-1, CP-8, CP-7

**Summary:** Kernel TCP send/receive queues of streaming sockets (counted as flushed by AsyncChannelOutputPlus)

flushed advances when the kernel accepts the bytes (net/AsyncChannelOutputPlus.java:99-104,184-187); internode_socket_send/receive_buffer_size ship 0B (config/Config.java:243,246; applied only if >0, OutboundConnectionInitiator.java:200-201, InboundConnectionInitiator.java:172-174), so Linux autotunes to 4 MiB send / ~5-6 MiB receive. Stage 4 K0 measured sender w4221632 B and receiver r4862216 B vs 65 809 B counted (~130x). Outside -Xmx and the direct limit, charged to the container memcg; sender <= nproc x 4 MiB (160 MiB at 40 cores), receiver uncapped: sum of peers' nproc x ~5-6 MiB (~0.8-1 GiB for a bootstrap from 10 peers x 16 transfers).

Full agent output: stage-5 guided draft of order 180 (stage 4/5 run of 2026-11-29).

## OC-691

**Case file:** `highWaterMark-waitForSpace-flushing--autonomous` (order 180) · **Agent:** guided · **Patterns:** CP-12, CP-7, CP-14

**Summary:** CompressionMetadata.Chunk objects of the stream header: sender TreeSet + cached Chunk[] in CassandraOutgoingFile.header; receiver Chunk[] from CompressionInfo deserialization

Sender builds a TreeSet of every 16 KiB chunk of the sections then an array (io/compress/CompressionMetadata.java:314-338), cached in the lazy CompressionInfo (CompressionInfo.java:137-145) and kept in StreamTransferTask.streams until the receiver's ack (StreamTransferTask.java:70,89); receiver allocates new Chunk[chunkCount] + one object per chunk (CompressionInfo.java:188-194, CassandraStreamHeader.java:212) even for entire-SSTable transfers. Per GiB uncompressed: sender ~4 MiB transient / ~1.75 MiB retained, receiver ~1.75 MiB; a 100 GiB-uncompressed SSTable ~420 MiB transient + 180 MiB retained on the sender, 180 MiB on the receiver; x concurrent transfers (sender <= nproc, receiver sum of peers' nproc).

Full agent output: stage-5 guided draft of order 180 (stage 4/5 run of 2026-11-29).

## OC-692

**Case file:** `highWaterMark-waitForSpace-flushing--autonomous` (order 180) · **Agent:** guided · **Patterns:** CP-13

**Summary:** Receiver-side header arrays sized by peer-supplied counts (new Chunk[chunkCount], new ArrayList<>(sections count))

chunkCount and the sections count are read from the stream and only negative values are rejected (db/streaming/CompressionInfo.java:188-192, db/streaming/CassandraStreamHeader.java:208-209); chunkCount = 2^31-1 asks for an ~8 GiB reference array at once. Needs a corrupt or hostile streaming peer (default AllowAllInternodeAuthenticator).

Full agent output: stage-5 guided draft of order 180 (stage 4/5 run of 2026-11-29).

## OC-693

**Case file:** `cdc_total_space-visitFile-size--autonomous` (order 202) · **Agent:** guided · **Patterns:** CP-2, CP-7, CP-11, CP-12, CP-10

**Summary:** CassandraStreamReceiver.sendThroughWritePath (CDC-on-repair): per stream receive task, a PartitionUpdate of up to 101 streamed rows built on heap before max_mutation_size and the CDC check

cdc_on_repair_enabled=true by default (Config.java:416) sends received sstables of cdc=true tables through the write path (CassandraStreamReceiver.java:195-198, 202-226). Batches are capped by row count only: mutation_repair_rows_per_batch=100 (CassandraRelevantProperties.java:410; ThrottledUnfilteredIterator.java:31-33, 232-258); each is materialized whole by PartitionUpdate.fromIterator (CassandraStreamReceiver.java:221) with per-cell object overhead; rows are not split and not bounded by max_mutation_size (they accumulate across writes). Mutation.validateSize (16 MiB at defaults, CommitLog.java:304) and the CDC FORBIDDEN check (CommitLogSegmentManagerCDC.java:174-175) run after the batch is built. One batch per (table x incoming session) task on StreamReceiveTask's Integer.MAX_VALUE-thread pool (StreamReceiveTask.java:43, 95): no cap on concurrent batches. Rough size: 101 x 1 MiB rows = ~100 MiB per batch; 5 CDC tables x 4 peers = ~20 batches = ~2 GiB vs a default heap <= 8 GiB; one 200 MiB accumulated row = >= 200 MiB per task.

Full agent output: stage-5 guided draft of order 202 (stage 4/5 run of 2026-11-29).

## OC-694

**Case file:** `partition_size_fail_threshold-guardPartitionThreshold-size--autonomous` (order 208) · **Agent:** autonomous · **Patterns:** —

**Summary:** one row's non-frozen collection (list/set/map), materialized whole on read and on list read-before-write: deserialized cells + local ReadResponse DataOutputBuffer + packed collection ByteBuffer + response body

query-time collection guardrails check only the appended fragment (Lists.java:527-540) and the sstable-write check only logs with a null state (SortedTableWriter.java:410-427, Guardrail.java:139-140; thresholds default off); appends of up to 16 MiB (max_mutation_size) grow the collection without limit; a row is the smallest read/paging unit (UnfilteredSerializer.java:682-688, ReadResponse.java:197-203, Selector.java:404, CollectionType.java:171-177, Message.java:338,367); list SET/DELETE by index and list removal read the whole list first (Lists.java:450-478,596-611,637-655, ModificationStatement.java:419-475; read_before_write_list_operations_enabled default true); read_thresholds_enabled default false (Config.java:526); about 4 GiB per read of a 1 GiB collection, so 2-3 concurrent reads exceed an 8 GiB default heap

**Row text (agent output):**

**One row's non-frozen collection is loaded into memory whole whenever it is read, and nothing limits how big it gets.** *Why nothing stops it:* the query-time `collection_size` / `items_per_collection` checks look only at the elements in the current statement, never at the collection already stored (`Lists.java:527-540`, the comment says so). So repeated `l = l + ?` appends grow it with no limit, each append up to `max_mutation_size` = ½ × `commitlog_segment_size` = 16 MiB. The one check that sees the whole collection runs at sstable write with a `null` state. It only logs (`SortedTableWriter.java:410-427`, `Guardrail.java:139-140`), and both thresholds are off by default (`cassandra.yaml:2158-2169`). Stage 4 measured this: an 8 MiB / 512-item list was written and read back in full with 1 MiB / 100 set. *What holds the memory:* a row is the smallest unit the read path and paging handle (page size counts rows, `SelectStatement.java:338`), so the whole collection is materialized at once. (a) Every cell is deserialized into an on-heap `byte[]` (`UnfilteredSerializer.java:682-688`). (b) The local replica copies the result again into a `DataOutputBuffer` (`ReadResponse.java:46-48,197-203`; direct memory by default, `DataOutputBuffer.java:55`, and it grows ×2 / ×1.5, `:158-171`). (c) The coordinator packs the collection into one more `ByteBuffer` (`Selector.java:404`, `CollectionType.java:171-177`). (d) The response body is allocated at full size (`Message.java:338,367`). The 16 MiB native frame limit applies only to inbound frames (`Envelope.java:197`, Decoder). The read-size thresholds are off (`read_thresholds_enabled = false`, `Config.java:526`). A second trigger needs no SELECT: list `SET l[i]`, `DELETE l[i]` and `l = l - ?` read the whole collection before they write (`Lists.java:450,478,596,611,637,655`). That read is materialized into a `FilteredPartition` (`ModificationStatement.java:419-475`), and the guardrail that would block it is on by default (`read_before_write_list_operations_enabled = true`, `Config.java:905`). *Rough size at defaults:* a 1 GiB list (e.g. 256 appends of 4 MiB) costs about 1 GiB (cells) + 1–2 GiB (response buffer, direct) + 1 GiB (packed value) + 1 GiB (frame), roughly 4 GiB per read. Default heap is ½ RAM, capped at 15.5 GiB (`cassandra-env.sh:51-67`), so 8 GiB on a 16 GiB host. Two or three concurrent reads or list-index writes of that row (`concurrent_reads` 32, `native_transport_max_threads` 128) exhaust it. The collection value can reach about 2 GiB (int length) before encoding breaks.

**Where:** `cql3/Lists.java:527-540`; `io/sstable/format/SortedTableWriter.java:410-427`; `db/guardrails/Guardrail.java:139-140`; `config/DatabaseDescriptor.java:898-899`; `conf/cassandra.yaml:660,2158-2169`; `db/rows/UnfilteredSerializer.java:682-688`; `db/ReadResponse.java:46-48,197-203`; `io/util/DataOutputBuffer.java:55,158-171`; `cql3/selection/Selector.java:404`; `db/marshal/CollectionType.java:171-177`; `transport/Message.java:338,367`; `transport/Envelope.java:197`; `config/Config.java:526,905`; `cql3/Lists.java:450,478,596,611,637,655`; `cql3/statements/ModificationStatement.java:419-475`

Full agent output: stage-5 autonomous draft of order 208 (stage 4/5 run of 2026-11-29).

## OC-695

**Case file:** `partition_size_fail_threshold-guardPartitionThreshold-size--autonomous` (order 208) · **Agent:** autonomous · **Patterns:** —

**Summary:** unpaged (pageSize <= 0) or row-counted page of a single-partition read: deserialized rows + local ReadResponse DataOutputBuffer + coordinator ResultSet + full-size response body

partition_size_fail_threshold is off by default and only logs after the partition is written (SortedTableWriter.java:240-244,380-390; stage 4: a 128 MiB partition was written and read back with 16 MiB set); SelectStatement.java:338 runs without a pager when pageSize <= 0, and pages count rows, not bytes; read_thresholds_enabled default false (Config.java:526); the 16 MiB frame limit applies to inbound frames only (Envelope.java:197); a 128 MiB partition costs about 400-500 MiB per unpaged read, so 32 concurrent reads (concurrent_reads 32) use about 13-16 GiB, more than an 8 GiB heap / 4 GiB direct

**Row text (agent output):**

**A single-partition read with no paging, or a page counted in rows, loads as many bytes of the partition as it holds, and nothing limits partition size.** *Why nothing stops it:* `partition_size_fail_threshold` is off by default, and when set it only logs at flush or compaction, after the bytes are written (`SortedTableWriter.java:240-244,380-390`, `Guardrail.java:139-140`). Stage 4 measured this: a 128 MiB partition was written and read back with 16 MiB set. No byte limit applies at read time either. With `pageSize <= 0`, which any client can send, `SelectStatement.java:338` runs the query without a pager, so the whole partition is read in one go. With paging on, the page is counted in rows, not bytes (`QueryOptions.getPageSize`, `SelectStatement.java:291,338`), and each row can be up to 16 MiB. The read-size thresholds that would stop this are off (`read_thresholds_enabled = false`, `Config.java:526`). *What holds the memory:* the same chain as #1 for the whole partition or page: deserialized rows, then the local `DataOutputBuffer` (`ReadResponse.java:197-203`, direct by default, grows ×1.5 above 64 MiB), then the coordinator's `ResultSet`, then a response body allocated at full size (`Message.java:338,367`). The 16 MiB frame limit does not apply to responses (`Envelope.java:197`, inbound only). *Rough size at defaults:* the stage-4 128 MiB partition read without paging costs about 3–4 copies, roughly 400–500 MiB per request. `concurrent_reads` is 32 (`cassandra.yaml:722`), so 32 concurrent requests use about 13–16 GiB, more than the 8 GiB heap / 4 GiB direct memory a 16 GiB host gets by default (`cassandra-env.sh:58-67`). Paging on does not help much: the driver-default 5000 rows × 64 KiB rows is already about 320 MiB per page.

**Where:** `io/sstable/format/SortedTableWriter.java:240-244,380-390`; `db/guardrails/Guardrail.java:139-140`; `cql3/statements/SelectStatement.java:291,338`; `config/Config.java:526`; `db/ReadResponse.java:46-48,197-203`; `io/util/DataOutputBuffer.java:55,158-171`; `transport/Message.java:338,367`; `transport/Envelope.java:197`; `conf/cassandra.yaml:722`; `conf/cassandra-env.sh:51-67`

Full agent output: stage-5 autonomous draft of order 208 (stage 4/5 run of 2026-11-29).

## OC-696

**Case file:** `partition_size_fail_threshold-guardPartitionThreshold-size--autonomous` (order 208) · **Agent:** guided · **Patterns:** CP-14, CP-15, CP-7

**Summary:** Guardrail's static NoSpamLogger lastMessage map (NoSpamLogger.java:212,275-285; Guardrail.java:47-48)

Every guardrail warn/fail log is keyed by its full message and never removed. sstable-write partition_size/partition_tombstones messages name the key and the sstable file (SortedTableWriter.java:384-389), so each flush and each compaction of an over-threshold partition adds a new entry; collection_size/items_per_collection messages name partition key + clustering (SortedTableWriter.java:422-427), one entry per row. Nothing throws (state == null), so producers never slow. ~350-450 B per entry with short keys, ~130 KB with keys near 64 KiB (hex literal). Off at shipped defaults; on once any warn/fail threshold is set (or a carried-over 4.x compaction_large_partition_warning_threshold / compaction_tombstone_warning_threshold via @Replaces). E.g. 1M large partitions -> ~0.4 GB per compaction pass, cumulative; 30k rows with 32 KiB keys and an over-threshold collection -> ~2 GB after one flush.

Full agent output: stage-5 guided draft of order 208 (stage 4/5 run of 2026-11-29).

## OC-697

**Case file:** `partition_size_fail_threshold-guardPartitionThreshold-size--autonomous` (order 208) · **Agent:** guided · **Patterns:** CP-12, CP-10, CP-6, CP-2

**Summary:** One non-frozen collection row materialized whole (memtable, flush/compaction, read response buffers, read-before-write list ops)

Query-time collection checks see only the appended fragment (Lists.java:527-540, Sets.java:399-416, Maps.java:480-494); the only whole-collection check at sstable write (SortedTableWriter.java:417-427) only logs (stage 4: 8.4 MB / 512-item list written past 1 MiB / 100). Appends up to max_mutation_size (16 MiB) each are accepted, so a list reaches GBs. Each read of the row: replica LocalDataResponse buffer (ReadResponse.java:197-201) + coordinator result set + encoded frame, ~3 copies; DELETE l[i] / l = l - ? / l[i] = ? read the whole list (Lists.java:596-626). Paging cannot split a row; read thresholds off (Config.java:526). 1 GiB list -> ~3 GiB transient heap per read; a few of 32 concurrent reads exceed a default heap.

Full agent output: stage-5 guided draft of order 208 (stage 4/5 run of 2026-11-29).

## OC-698

**Case file:** `partition_size_fail_threshold-guardPartitionThreshold-size--autonomous` (order 208) · **Agent:** guided · **Patterns:** CP-2, CP-12, CP-6, CP-8

**Summary:** Read page of a partition larger than partition_size_fail_threshold (replica LocalDataResponse DataOutputBuffer, coordinator result set and frame)

The partition is written whole regardless of the threshold (post-hoc, report-only; stage 4: 134,258,160 B partition past 16 MiB). Reads are paged in rows, not bytes (SelectStatement.java:338, default 10,000 rows server-side, 5,000 driver fetch size); unpaged when pageSize <= 0. The replica buffers the whole page (ReadResponse.java:197-201, doubling growth). 5,000 x 64 KiB rows ~ 312 MiB per page (up to ~512 MiB capacity) plus the coordinator copy; x 32 concurrent reads ~ 10-20 GiB > default heap; 1 MiB rows -> ~5 GiB per page. local/coordinator read-size thresholds ship off (Config.java:526-530).

Full agent output: stage-5 guided draft of order 208 (stage 4/5 run of 2026-11-29).

## OC-699

**Case file:** `newBlockingQueue_capacity-append-queue--autonomous` (order 181) · **Agent:** autonomous · **Patterns:** —

**Summary:** Per-file CompressionMetadata.Chunk[] (and the sender's transient TreeSet<Chunk>) for partial compressed sstable streaming

Receiver CompressionInfo.deserialize builds Chunk[chunkCount] for the whole streamed section at once (CompressionInfo.java:188-195, via CassandraStreamHeader.java:212) and keeps it for the file's whole read (CassandraCompressedStreamReader.java:48,74; CompressedInputStream.java:86). That is about 28 B per 16 KiB LZ4 chunk (CompressionParams.java:48,59-64), about 1.75 MiB of heap per GiB of uncompressed section. The sender's getChunksForSections first builds a TreeSet of every chunk (CompressionMetadata.java:314-338, about 64 B per chunk, about 4 GiB per TiB transient), then caches the array in the lazy CompressionInfo (CompressionInfo.java:129-147). No limit on section size (STCS default, CompactionParams.java:96). Concurrency is nproc files per sender (StreamingMultiplexedChannel.java:94-98) and one per inbound connection on the receiver. Example: 48 concurrent 100 GiB sections take about 8.4 GiB of receiver heap; one 1 TiB section takes about 6 GiB at the sender's peak. The default heap is half of RAM, capped (cassandra-env.sh:51-67). The partial path is used whenever the sstable is not wholly inside the ranges (CassandraOutgoingFile.java:181-190).

Full agent output: stage-5 autonomous draft of order 181 (stage 4/5 run of 2026-11-29, filed 2026-12-02).

## OC-700

**Case file:** `newBlockingQueue_capacity-append-queue--autonomous` (order 181) · **Agent:** autonomous · **Patterns:** —

**Summary:** Inbound streaming connections: one Stream-Deserializer platform thread plus one AsyncStreamingInputPlus per connection, unbounded count, no idle timeout

Every inbound STREAMING handshake starts a new thread and builds a new AsyncStreamingInputPlus (InboundConnectionInitiator.java:447-453; NettyStreamingChannel.java:81-86; ExecutorFactory.java:294-301), and the handshake timeout is cancelled (InboundConnectionInitiator.java:433). An idle connection then blocks forever in queue.take() (AsyncStreamingInputPlus.java:96-108; StreamDeserializingTask.java:58). There is no idle or read-timeout handler, SO_KEEPALIVE is on (InboundConnectionInitiator.java:109), there is no connection limit, and the default AllowAllInternodeAuthenticator (DatabaseDescriptor.java:179) runs with no TLS. The handshake needs only magic, flags, a from address and a CRC (HandshakeProtocol.java:141-181). Each connection costs a 256 KiB reserved stack (jvm-server.options:123), a few KiB of heap, and up to 64 KiB of direct memory. At about 32k connections (a typical nproc limit) the result is OutOfMemoryError: unable to create native thread on the event loop, with about 8 GiB reserved and about 1-3 GiB committed native memory.

Full agent output: stage-5 autonomous draft of order 181 (stage 4/5 run of 2026-11-29, filed 2026-12-02).

## OC-701

**Case file:** `newBlockingQueue_capacity-append-queue--autonomous` (order 181) · **Agent:** guided · **Patterns:** ['CP-13', 'CP-6']

**Summary:** Receive-side stream decompression/chunk buffers sized by peer-supplied lengths (StreamCompressionSerializer.deserialize new byte[compressedLength] + directBuffer(uncompressedLength); CompressionInfo Chunk[chunkCount]; CompressedInputStream direct chunk buffers)

StreamCompressionSerializer.java:78-79,101,106; CompressionInfo.java:188-192; CompressedInputStream.java:78,87,142,150; legit <=64 KiB (CassandraStreamWriter.java:50); one malformed/hostile header asks for up to 2 GiB heap + 2 GiB direct per stream; only stop is the JVM OOM, rethrown via StreamDeserializingTask.java:80 / JVMStabilityInspector.java:108-131 to OnOutOfMemoryError=kill -9 (cassandra-env.sh:209); reachable from any storage-port host with the default allow-all internode authenticator, or a corrupt sender; needs malformed input

Full agent output: stage-5 guided draft of order 181 (stage 4/5 run of 2026-11-29, filed 2026-12-02).

## OC-702

**Case file:** `newBlockingQueue_capacity-append-queue--autonomous` (order 181) · **Agent:** guided · **Patterns:** ['CP-12', 'CP-7']

**Summary:** Whole CompressionMetadata.Chunk[] of a compressed sstable section deserialized into each inbound stream header and held for the transfer

CompressionInfo.java:188-193; ~28 B heap per 16 KiB chunk (CompressionParams.java:48) = ~0.17% of section size, ~175 MiB per 100 GiB section; one per concurrent inbound file, capped only per sender (static semaphore = processors, StreamingMultiplexedChannel.java:94-98), no receiver cap; e.g. 3 senders x 16 cores ~48 arrays ~8 GiB; non-entire-sstable streaming of large partly-in-range compressed sstables

Full agent output: stage-5 guided draft of order 181 (stage 4/5 run of 2026-11-29, filed 2026-12-02).

## OC-703

**Case file:** `newBlockingQueue_capacity-append-queue--autonomous` (order 181) · **Agent:** guided · **Patterns:** ['CP-7', 'CP-4', 'CP-9']

**Summary:** Per inbound streaming connection: Stream-Deserializer platform thread + AsyncStreamingInputPlus, no connection cap, no idle timeout

InboundConnectionInitiator.java:433 (handshake timeout cancelled), :449-452 (new input + startThread per connection); AsyncStreamingInputPlus.java:108 take() without timeout; -Xss256k native stack (jvm-server.options:123) + <=64-128 KiB direct per connection (stage 4: 65,536-131,072 B); legit bootstrap 100 peers x 33 ~3,300 threads ~0.8 GiB stack + 0.2-0.4 GiB direct; silent connections after handshake accumulate to 'unable to create native thread' OOM, 10k ~2.5 GiB stack + ~1.25 GiB direct

Full agent output: stage-5 guided draft of order 181 (stage 4/5 run of 2026-11-29, filed 2026-12-02).

## OC-704

**Case file:** `vector_dimensions-VectorType-dimensions--autonomous` (order 219) · **Agent:** autonomous · **Patterns:** —

**Summary:** DefaultMaskingFunction.execute -> db.marshal.VectorType.getMaskedValue / serializeRaw: a fresh 4*D-byte heap ByteBuffer per call (per row for a vector column, once per query for a type-hinted null), held in the page ResultSet

mask_default is a native function, always registered (dynamic_data_masking_enabled=false does not gate it), skips the EXECUTE permission check and is called on null input; it ignores its argument and allocates size*dimension bytes (VectorType.java:371-375, 463-476). D is checked only for D>0 (max 536,870,911 -> ~2 GiB). The vector_dimensions guardrail is -1 by default and is never consulted for a selector type hint (Selectable.java:1335-1342). Shape (a): table with vector<float,D> column, N key-only rows, SELECT mask_default(v) -> N x 4*D live in one page (16 x 2 GiB = 32 GiB > 31 GiB max default heap; 4 rows on an 8 GiB heap). Shape (b): SELECT mask_default((vector<float,536870911>) null) FROM system.local -> 2 GiB per execution, up to 128 native-transport threads concurrently. Request size is a few hundred bytes, so the frame and in-flight byte limits do not apply.

Full agent output: stage-5 autonomous draft of order 219 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-705

**Case file:** `vector_dimensions-VectorType-dimensions--autonomous` (order 219) · **Agent:** autonomous · **Patterns:** —

**Summary:** UDF return codec VectorCodec.FixedLength.serialize: ByteBuffer.allocate(4*D) per call on the UserDefinedFunctions pool (availableProcessors threads), plus D boxed elements per vector argument

Requires user_defined_functions_enabled=true (default false). CREATE FUNCTION prepares argument and return types without validate (CreateFunctionStatement.java:110-114), so the vector_dimensions guardrail (off by default) never applies. D can go up to 536,870,911. serialize allocates 4*D before reading the list (VectorCodec.java:106), so an empty return still allocates up to 2 GiB (stage 4 measured exactly 4*D+16 B per call at D=1M/50M/100M under fail=16/1000/-1). The only UDF limit is CPU time (1500 ms). With nproc concurrent calls, e.g. 8 x 2 GiB = 16 GiB > an 8 GiB heap. Full-success results stay live per row in the page ResultSet. Argument deserialize builds about 8x the input as boxed elements (stage 4: 32.6 MB for 4 MB at D=1M).

Full agent output: stage-5 autonomous draft of order 219 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-706

**Case file:** `vector_dimensions-VectorType-dimensions--autonomous` (order 219) · **Agent:** guided · **Patterns:** ['CP-10', 'CP-13', 'CP-6', 'CP-1', 'CP-12', 'CP-7', 'CP-8', 'CP-11']

**Summary:** UDF codec buffers per call: VectorCodec.FixedLength.serialize ByteBuffer.allocate(4*D) and deserialize's ImmutableList of D boxed Floats, with D from an unchecked UDF signature vector<float,D> (CREATE FUNCTION skips the vector_dimensions guardrail)

VectorCodec.java:90,:106 (allocate before reading the list), :133-144 (D boxed elements, ~20-24 B per 4-B float); CreateFunctionStatement.java:110-114 (no validate); nested f(g())/UDA-state arguments escape the 16 MiB native message limit (DatabaseDescriptor.java:3237-3244); concurrency = one UDF executor thread per core (UDFExecutorService.java:41); only the per-call CPU timeout (1500 ms) and JVM heap stop it. Stage 4 measured 400,000,016 B per call at D=100M independent of the threshold. ~2 GiB per call at D=536,870,911; 8 cores x D=50M ~10 GB vs a 4-8 GB default heap. Needs user_defined_functions_enabled=true (default false) and CREATE permission.

Full agent output: stage-5 guided draft of order 219 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-707

**Case file:** `vector_dimensions-VectorType-dimensions--autonomous` (order 219) · **Agent:** guided · **Patterns:** ['CP-2', 'CP-12', 'CP-1', 'CP-6', 'CP-10', 'CP-7', 'CP-8']

**Summary:** Coordinator result page of a SELECT whose UDF returns vector<float,D>: ResultSet rows (heap) plus the encoded response (pooled direct ByteBuf)

Each row holds a 4*D-byte UDF result (ResultSetBuilder.java:135/:162 -> ResultSet.java:72-75); page bounded in rows only (driver 5000 or unpaged, SelectStatement.java:338; page_size guardrail off); whole page copied by Message.java:338,:367 into CBUtil.allocator (direct, CBUtil.java:60); no outbound size limit; in-flight limit charges only the ~100 B request (DatabaseDescriptor.java:649-651). D=1M x 5000 rows = 20 GB heap (+20 GB direct); D=10M x 200 rows = 8 GB from one query. Same UDF precondition.

Full agent output: stage-5 guided draft of order 219 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-708

**Case file:** `sai_string_term_size_fail_threshold+sai_frozen_term_size_fail_threshold+sai_vector_term_size_fail_threshold-validateTermSize-term_remaining--autonomous` (order 205) · **Agent:** autonomous · **Patterns:** —

**Summary:** CompactionVectorValues.values (raw vector ByteBuffers) + OnHeapGraph in SAI VectorSegmentBuilder during compaction / index build

CompactionVectorValues.add (CompactionVectorValues.java:62-69, 97-100) reports one reference + CHM estimate per vector, not the D*4-byte vector it retains (ConcurrentVectorValues counts D*4, :71-74); SEGMENT_BUILD_MEMORY_LIMITER (segment_write_buffer_size 1024MiB default, V1OnDiskFormat.java:126-129; SSTableIndexWriter.java:225, 245-260) therefore flushes only after ~0.7-1.5M vectors; vectors up to the 32KiB default sai_vector_term_size_fail_threshold admitted at SSTableIndexWriter.java:207. ~4-9 GiB live heap at 1536 dims, ~30 GiB per 1M vectors at 8192 dims, vs default heap 1/2 RAM (<=15.5 GiB); reachable by compaction (STCS) or initial/rebuild_index build of a vector SAI index on ~1M-row SSTables.

Full agent output: stage-5 autonomous draft of order 205 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-709

**Case file:** `sai_string_term_size_fail_threshold+sai_frozen_term_size_fail_threshold+sai_vector_term_size_fail_threshold-validateTermSize-term_remaining--autonomous` (order 205) · **Agent:** autonomous · **Patterns:** —

**Summary:** PQ training set (List<float[]>) and encoded codes in OnHeapGraph.writePQ at compaction/build segment flush

OnHeapGraph.java:370-397 runs ProductQuantization.compute(M=D/2) for segments >= 1024 vectors (MIN_PQ_ROWS, :72); on the compaction path CompactionVectorValues.vectorValue (:56-59) decodes a fresh float[D] per call, so the training sample is a full second copy (min(N, jvector sample cap ~128k) x D x 4 B) plus N x D/2 B codes, none counted by the segment limiter (released only after flush, SSTableIndexWriter.java:263-296); one PQ at a time (synchronized). ~0.8 GiB at 1536 dims, ~4 GiB at 8192 dims (32KiB default cap), on top of candidate 1's holdings.

Full agent output: stage-5 autonomous draft of order 205 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-710

**Case file:** `sai_string_term_size_fail_threshold+sai_frozen_term_size_fail_threshold+sai_vector_term_size_fail_threshold-validateTermSize-term_remaining--autonomous` (order 205) · **Agent:** guided · **Patterns:** ['CP-1', 'CP-6', 'CP-12']

**Summary:** SAI VectorSegmentBuilder / CompactionVectorValues on compaction, index build and rebuild_index (SSTableIndexWriter path)

CompactionVectorValues.add (CompactionVectorValues.java:62-69,97-100) charges CHM(1)+one reference per vector to SEGMENT_BUILD_MEMORY_LIMITER (1 GiB) but holds the whole 4*d-byte term ByteBuffer; the memtable twin ConcurrentVectorValues charges d*4. Counted ~0.75 KB vs held 4d+0.75 KB per vector (9x at d=1536, 45x at d=8192, the largest vector the default 32 KiB threshold admits), so the early segment flush (SSTableIndexWriter.java:245-261) never fires and one segment holds every vector of the output SSTable plus its HNSW graph until complete(); writePQ (OnHeapGraph.java:371-395) adds an uncounted float[] training copy of <=128k vectors and byte[N][d/2] codes at flush. 1M x 1536-d vectors: ~6.9 GB held vs ~0.75 GB counted, +~1.6 GB at flush, against a default 8 GiB heap (16 GB host); x concurrent compactors.

Full agent output: stage-5 guided draft of order 205 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-711

**Case file:** `sai_string_term_size_fail_threshold+sai_frozen_term_size_fail_threshold+sai_vector_term_size_fail_threshold-validateTermSize-term_remaining--autonomous` (order 205) · **Agent:** guided · **Patterns:** ['CP-1', 'CP-6']

**Summary:** SAI SegmentTrieBuffer (string/frozen compaction and index-build segment) under memtable_allocation_type offheap_buffers/offheap_objects

SegmentTrieBuffer.java:48 builds its InMemoryTrie with the memtable buffer type, but memoryUsed/add (57-78) count only trie.sizeOnHeap() + postings; off-heap, sizeOnHeap excludes allocatedPos (InMemoryTrie.java:969-981), so the direct-memory trie cells (~1.15-2x term length, doubling allocateDirect chunks) are uncounted. With terms near the default 8 KiB fail threshold, counted ~0.25 KB vs held ~9.4-16 KB per term (~36x), so the 1 GiB limiter never flushes early and the whole output SSTable's index sits in direct memory: 200k x 8 KiB distinct terms ~1.9-3.7 GiB per index per compaction vs MaxDirectMemorySize = RAM/4 (4 GiB on 16 GB host) shared with the 512 MiB chunk cache. Also, the memtable SAI trie's direct bytes are charged to the on-heap pool (TrieMemoryIndex.java:81,122-125). Needs the non-default (documented) off-heap allocation type.

Full agent output: stage-5 guided draft of order 205 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-712

**Case file:** `sai_string_term_size_fail_threshold+sai_frozen_term_size_fail_threshold+sai_vector_term_size_fail_threshold-validateTermSize-term_remaining--autonomous` (order 205) · **Agent:** guided · **Patterns:** ['CP-8', 'CP-16', 'CP-11']

**Summary:** sai_options.segment_write_buffer_size (SEGMENT_BUILD_MEMORY_LIMITER), the only total bound on SAI string/frozen segment-builder heap

Fixed 1024 MiB default (StorageAttachedIndexOptions.java:26,35), validated only <= 32768 MiB (41), not scaled to the heap; soft: the limiter is a counter (NamedMemoryLimiter.java:53-62), and only the builder that is adding flushes, once global > limit and that builder >= limit/active (SegmentBuilder.java:149,211-214); held can reach ~2x counted (trie chunk doubling). With default heap = RAM/2 and memtable_heap_space = heap/4: 4 GB host, 1 GiB (to ~2 GiB held) SAI + 0.5 GiB memtables of a 2 GiB heap; 8 GB host, 1-2 GiB + 1 GiB of 4 GiB. Trigger: an index build or compaction whose index exceeds 1 GiB (~1M rows of 1 KiB distinct terms) under write load.

Full agent output: stage-5 guided draft of order 205 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-713

**Case file:** `sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value--autonomous` (order 207) · **Agent:** autonomous · **Patterns:** —

**Summary:** SAI memtable InMemoryTrie buffers (per memtable, per SAI index)

TrieMemoryIndex.add charges the memtable only the delta of InMemoryTrie.sizeOnHeap(), which counts used bytes (allocatedPos), while allocateBlock allocates doubling chunks (256 B << leadBit, up to 1 GiB); the uncharged tail of the last chunk is up to the used size, outside memtable_heap_space (default heap/4); the SAI trie never checks reachedAllocatedSizeThreshold; per-term cap only, each analyzer token indexed. Rough size: up to ~2 GiB uncharged with an 8 GiB heap and 2 GiB memtable budget (memtables ~heap/2); stage 4: 186.7 MiB extra heap vs 71.5 MiB charged for 1000 x 64 KiB terms. TrieMemoryIndex.java:94-128,218-240; InMemoryTrie.java:140-158,969-981; StorageAttachedIndex.java:1002-1007; DatabaseDescriptor.java:586-587

Full agent output: stage-5 autonomous draft of order 207 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-714

**Case file:** `sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value--autonomous` (order 207) · **Agent:** autonomous · **Patterns:** —

**Summary:** SAI per-query search iterators over referenced SSTable indexes/segments (QueryController.getIndexQueryResults)

sai_sstable_indexes_per_query_fail_threshold defaults to -1 (off; warn 32 only warns); one IndexSearchResultIterator sub-iterator per referenced SSTable index and per segment (posting readers, IndexInputs, per-SSTable primary key map; numeric range: PriorityQueue sized numLeaves plus PostingsReader per hit node), all built before iteration and held until close; SSTable count unbounded; guardrail uses max over expressions, not sum. Rough size: stage 4 measured ~24-35 KB per referenced index per query; concurrent_reads 32 x 2,000 SSTables x 35 KB ~ 2.2 GB, ~7,500 SSTables reach an 8 GiB heap. QueryController.java:253-346; IndexSearchResultIterator.java:71-110; V1SSTableIndex.java:161-171; IndexSegmentSearcher.java:106-117; BlockBalancedTreeReader.java:137-148,300-341; Config.java:939-940

Full agent output: stage-5 autonomous draft of order 207 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-715

**Case file:** `sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value--autonomous` (order 207) · **Agent:** guided · **Patterns:** ['CP-14', 'CP-12', 'CP-6']

**Summary:** NoSpamLogger statement map (NoSpamLogger.lastMessage, static) filled by SAI TERM_OVERSIZE_MESSAGE

StorageAttachedIndex.java:823-829 pre-formats the oversize-term warning with the partition key in hex, so every oversize row on a new key adds a NoSpamLogStatement + String that is never removed (NoSpamLogger.java:212,275-285). Reached at defaults (8KiB fail, AllowAllAuthenticator skips the client guard) on memtable insert, compaction and SAI index build. Stage 4 saw 1000 log lines for 1000 rows. ~250-300 B + 2 B per key byte per row: 10M oversize rows ~2.5-3 GB; 64 KiB keys ~128 KiB per row. Same map also gets one entry per distinct (column, size) from the client-path guardrail message (Guardrail.java:110,130).

Full agent output: stage-5 guided draft of order 207 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-716

**Case file:** `sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value--autonomous` (order 207) · **Agent:** guided · **Patterns:** ['CP-1', 'CP-8', 'CP-7']

**Summary:** SAI memtable index InMemoryTrie buffers (TrieMemoryIndex per memtable x per index)

Memtable pool charged allocatedPos (InMemoryTrie.java:975-980 via StorageAttachedIndex.java:1002-1007), but buffers grow by doubling chunks 256<<k (InMemoryTrie.java:144-158), so up to ~2x held, plus G1 humongous rounding. Measured 186.7 MiB retained vs 71.5 MiB counted. SAI-heavy memtables can hold ~1/2 heap or more inside a 1/4-heap memtable_heap_space. Off-heap allocation types: direct buffers charged to the on-heap pool.

Full agent output: stage-5 guided draft of order 207 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-717

**Case file:** `sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value--autonomous` (order 207) · **Agent:** guided · **Patterns:** ['CP-7', 'CP-2', 'CP-8']

**Summary:** Per-query SAI search iterators over all referenced SSTable indexes (QueryController.getIndexQueryResults)

One iterator per SSTable index per expression, all held until the query ends (QueryController.java:253-312, IndexSearchResultIterator.java:71-110). sai_sstable_indexes_per_query_fail_threshold is -1 (off), and when set it caps the max, not the sum, over expressions. Measured 7.07 MB allocated per query at 200 indexes (~35 KB/index). At 2000 indexes ~70 MB/query x 32 concurrent_reads ~2.2 GB in flight; the live share is not measured.

Full agent output: stage-5 guided draft of order 207 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-718

**Case file:** `sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value--autonomous` (order 207) · **Agent:** guided · **Patterns:** ['CP-9', 'CP-7', 'CP-15']

**Summary:** SAI mmapped FileHandles per SSTable (primary-key map components + 2 per indexed column)

4 (skinny) / 7 (wide) per-SSTable plus 2 per index, mmapped for the SSTable's life (SkinnyPrimaryKeyMap.java:79-82, WidePrimaryKeyMap.java:74-76, PerColumnIndexFiles.java:46-53, IndexDescriptor.java:274,296). No SSTable-count cap, and StartupChecks only warns on vm.max_map_count < 1048575. With the Linux default 65530 and a wide table with 5 SAI indexes, ~3000 SSTables exhaust the map count, after which mmap and native thread creation fail with OOM. Weaker: needs the OS default and a high SSTable count.

Full agent output: stage-5 guided draft of order 207 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-719

**Case file:** `scaling_parameters-getBuckets-maxOverlap-2--autonomous` (order 239) · **Agent:** autonomous · **Patterns:** —

**Summary:** UCS compaction task: one 256 KiB direct read-ahead buffer (plus 16 KiB chunk buffer) per input sstable scanner; pick size not capped (max_sstables_to_compact default unlimited, pick up to f^k <= maxOverlap, levelled ~all)

Overlap grows past t under compaction lag with no back-pressure; constructPick/selectPickSize (UnifiedCompactionStrategy.java:759-826) take 256-1024+ inputs; Controller.java:202-205 maps default 0 to Integer.MAX_VALUE; getScanners (AbstractCompactionStrategy.java:257-263) opens all, each SSTableScanner (SSTableScanner.java:78) -> CompressedChunkReader.Standard.forScan (CompressedChunkReader.java:230-246) -> ThreadLocalReadAheadBuffer.getBlock allocateDirect 256 KiB per file (ThreadLocalReadAheadBuffer.java:79-92; Config.java:341). ~68 MiB per 256-input compaction, ~272 MiB per 1024-input, x up to 8 concurrent_compactors (~2.2 GiB) vs MaxDirectMemorySize = 1/4 RAM (cassandra-env.sh:58-66) -> OutOfMemoryError: Direct buffer memory

Full agent output: stage-5 autonomous draft of order 239 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-720

**Case file:** `scaling_parameters-getBuckets-maxOverlap-2--autonomous` (order 239) · **Agent:** autonomous · **Patterns:** —

**Summary:** Range read (PartitionRangeReadCommand): one SSTableScanner with a 256 KiB direct read-ahead buffer per intersecting live sstable, all opened at once; sstable count is the overlap that t does not bound

queryStorage loops view.sstables and calls partitionIterator for each (PartitionRangeReadCommand.java:312-341; BigTableReader.java:147-149); SSTableScanner ctor openDataReaderForScan allocates 256 KiB direct read-ahead + 16 KiB pooled chunk buffer (SSTableScanner.java:78; CompressedChunkReader.java:230-246; ThreadLocalReadAheadBuffer.java:79-92; BufferManagingRebufferer.java:45). N overlapping sstables x 272 KiB x 32 concurrent_reads (cassandra.yaml:722): N=100 ~850 MiB, N=500 ~4.2 GiB = whole direct budget of a 16 GiB node (cassandra-env.sh:58-66); overlap grows past t when writes outpace compaction (stage 4: 25 at t=16, no back-pressure)

Full agent output: stage-5 autonomous draft of order 239 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-721

**Case file:** `scaling_parameters-getBuckets-maxOverlap-2--autonomous` (order 239) · **Agent:** guided · **Patterns:** ['CP-5', 'CP-7', 'CP-9', 'CP-15', 'CP-11', 'CP-14']

**Summary:** per-sstable native memory (bloom filter OffHeapBitSet via Native.malloc, plus BIG index summary) multiplied by the number of overlapping L0 sstables

UCS threshold t (scaling_parameters, default T4) is only a compaction trigger (UnifiedCompactionStrategy.java:671); flushes and writes are never refused, compaction is throttled (64 MiB/s) and skipped while busy (CompactionManager.java:244-250) or off when autocompaction is disabled (:232-236). Each sstable's bloom filter is malloc'd outside -Xmx and MaxDirectMemorySize (FilterFactory.java:70-74, OffHeapBitSet.java:48, MemoryUtil.java:81-84), ~1.2 B/key at fp 0.01; on overwrite workloads every overlapping sstable repeats the keys. Stage 4 measured overlap 25 at t=16 and 15 at t=4 with 0 refusals, and 9 copies retained below t. A few million keys per flush gives ~5-10 MiB per sstable; hundreds of piled sstables give GiBs of native memory.

Full agent output: stage-5 guided draft of order 239 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-722

**Case file:** `scaling_parameters-getBuckets-maxOverlap-2--autonomous` (order 239) · **Agent:** guided · **Patterns:** ['CP-2', 'CP-6', 'CP-7']

**Summary:** sstable reader buffers (chunk-cache BufferPool, direct) multiplied by the overlap count in reads and in an uncapped compaction pick

Each open sstable reader takes a 16-64 KiB buffer from the chunk-cache buffer pool (BufferManagingRebufferer.java:45; pool min(512 MiB, heap/4), DatabaseDescriptor.java:576-577) and falls back to allocateDirect when exhausted (BufferPool.java:904-923). The reader count equals the overlap, which t does not bound: a read of an overwritten key opens every overlapping sstable, and the compaction pick is uncapped (max_sstables_to_compact default 0 -> Integer.MAX_VALUE, Controller.java:202-203,414; constructPick UnifiedCompactionStrategy.java:767-800). concurrent_reads 32 x 200 overlapping x 64 KiB ~ 400 MiB direct, plus N x 64 KiB per compaction.

Full agent output: stage-5 guided draft of order 239 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-723

**Case file:** `scaling_parameters-Level-threshold--autonomous` (order 237) · **Agent:** autonomous · **Patterns:** —

**Summary:** UCS compaction scanners' direct read-ahead buffers (256 KiB compressed_read_ahead_buffer_size + 16 KiB chunk buffer per input sstable), with compaction input count unbounded at default (max_sstables_to_compact "0" -> Integer.MAX_VALUE)

CompactionTask.java:200-202 opens all input scanners at once; each scan reader allocates a 256 KiB ByteBuffer.allocateDirect read-ahead buffer (CompressedChunkReader.java:236-238, 202-205; ThreadLocalReadAheadBuffer; Config.java:341; LZ4 OFF_HEAP) under the default mmap_index_only (Config.java:122). Controller.java:414 + 202-203 make max_sstables_to_compact unlimited (Javadoc :121-124 says 32). When compaction lags, overlap grows past t (stage 4: 31 at T16) and constructPick/selectPickSize (UnifiedCompactionStrategy.java:759-825) picks fanout^k <= maxOverlap inputs (T4: 1024 for overlap 1024-4095, 4096 above that; levelled: nearly all), and getMaximalTask (:150-165) takes whole non-overlapping groups. ~272 KiB per input: 1,024 inputs ~272 MiB, 4,096 ~1.06 GiB per compaction, times concurrent_compactors 2-8; a major compaction over n sstables ~n x 272 KiB (15k ~3.9 GiB). Default MaxDirectMemorySize = RAM/4 capped at heap_limit/2 (cassandra-env.sh:62,66), shared with the 512 MiB file cache -> OutOfMemoryError: Direct buffer memory.

Full agent output: stage-5 autonomous draft of order 237 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-724

**Case file:** `scaling_parameters-Level-threshold--autonomous` (order 237) · **Agent:** autonomous · **Patterns:** —

**Summary:** Off-heap bloom filters of live sstables (OffHeapBitSet via Memory.allocate), growing with the number of overlapping sstables that t does not bound

t only gates compaction offers (UnifiedCompactionStrategy.java:671-672); writes and flushes are not held back by overlap (stage 4: 12-31 live sstables against t-1 = 1-15, no errors). Each live sstable keeps a native bloom filter (FilterFactory.java:73 -> OffHeapBitSet.java:48 -> Memory.java:80), outside heap and MaxDirectMemorySize and with no capacity cap (index summaries have index_summary_capacity, Config.java:539-540; filters do not). With overwrites each overlapping copy repeats the keys: ~10 bits/key/copy at fp 0.01, so a 1 M-partition flush ~1.2 MB and a 1,000-5,000-sstable backlog ~1.2-6 GB native, on top of default heap RAM/2 and direct RAM/4 (cassandra-env.sh:62-66) -> native OOM / OOM killer.

Full agent output: stage-5 autonomous draft of order 237 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-725

**Case file:** `scaling_parameters-Level-threshold--autonomous` (order 237) · **Agent:** guided · **Patterns:** ['CP-7', 'CP-11', 'CP-5', 'CP-6']

**Summary:** Per-scanner direct read-ahead (256 KiB) + chunk buffer (16 KiB) opened for every intersecting sstable by partition-range reads

SSTableScanner.java:78 -> createReaderForScan -> CompressedChunkReader.java:95/:241-247 -> ThreadLocalReadAheadBuffer.java:79-84 allocateDirect (Config.java:341 compressed_read_ahead_buffer_size=256KiB); PartitionRangeReadCommand.java:331-341 opens one scanner per intersecting sstable, no cap; overlap bounded only by background compaction (UCS t check :671 only offers a compaction; stage 4: 12-31 live overlapping vs t-1 = 1-15). ~272 KiB x intersecting sstables x 32 concurrent reads: 200 sstables -> ~1.7 GiB, 1000 -> ~8.5 GiB vs MaxDirectMemorySize = 1/4 RAM or half heap cap (cassandra-env.sh:62,66); only the JVM direct-memory error stops it

Full agent output: stage-5 guided draft of order 237 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-726

**Case file:** `scaling_parameters-Level-threshold--autonomous` (order 237) · **Agent:** guided · **Patterns:** ['CP-8', 'CP-7', 'CP-10', 'CP-6']

**Summary:** Scanner direct buffers of all inputs of one late or major UCS compaction (max_sstables_to_compact shipped unlimited)

Controller.java:414 default "0" -> Integer.MAX_VALUE (:202-203) while Javadoc :121-126 says 32; selectPickSize (UnifiedCompactionStrategy.java:803-826) picks the largest power of f <= maxOverlap (T4: 1000 -> 256, 4096 -> 4096; L4: up to all); getMaximalTask (:150-165) puts all transitively overlapping sstables in one task. ~272 KiB direct per input: 1024 inputs ~272 MiB per compaction, x2 compactors (DatabaseDescriptor.java:778) ~0.5 GiB; major compaction of 4000 overlapping ~1.1 GiB; no refusal before the direct-memory error

Full agent output: stage-5 guided draft of order 237 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-727

**Case file:** `scaling_parameters-Level-threshold--autonomous` (order 237) · **Agent:** guided · **Patterns:** ['CP-9', 'CP-15', 'CP-11', 'CP-5']

**Summary:** Native (malloc) bloom filters, compression offsets and index summaries of every live overlapping sstable copy

FilterFactory.java:73 -> OffHeapBitSet.java:48 -> Memory.java:65 -> MemoryUtil.java:81-83 Native.malloc; CompressionMetadata.java:202 offsets; outside -Xmx and MaxDirectMemorySize. Copies of updated partitions bounded only by compaction catching up (stage 4: live bytes 12-30x unique while lagging), at quiescence by t-1 per level with no upper bound on t (:132-137 checks f>=2 only); no sstable-count cap or guardrail. ~1.25 B per partition per copy at fp 0.01: 1e9 updated partitions x 10 lagging copies ~12.5 GB native -> container/memcg kill

Full agent output: stage-5 guided draft of order 237 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-728

**Case file:** `scaling_parameters-Level-maxSize--autonomous` (order 238) · **Agent:** autonomous · **Patterns:** —

**Summary:** UCS compaction task inputs: one scanner per input SSTable, each with a 256 KiB direct read-ahead buffer (ThreadLocalReadAheadBuffer) plus a 16 KiB chunk buffer, ~272 KiB per input held for the whole task

max_sstables_to_compact defaults to 0 = Integer.MAX_VALUE (Controller.java:202-203); late picks take F^k <= maxOverlap SSTables (UnifiedCompactionStrategy.java:799, 803-816), and happy-path/second-branch picks return the whole TRANSITIVE bucket with no cap at all (:776, :783; Overlaps.java:135-159, 187-200); CompactionTask.java:200-202 opens every scanner, CompressedChunkReader.java:201-205/240-246 allocates the 256 KiB read-ahead (Config.java:341) off-heap (LZ4Compressor.java:240-243). ~272 MiB per 1,024-input pick, ~1.06 GiB per 4,096-input pick, up to concurrent_compactors (2-8) tasks at once vs default MaxDirectMemorySize = RAM/4 (cassandra-env.sh:58-67); reachable after an L0 backlog (bulk load with autocompaction off, streaming/import, writes above the 64 MiB/s compaction throughput). OOM -> kill -9 (cassandra-env.sh:209).

Full agent output: stage-5 autonomous draft of order 238 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-729

**Case file:** `scaling_parameters-Level-maxSize--autonomous` (order 238) · **Agent:** autonomous · **Patterns:** —

**Summary:** UCS Level SSTable list, pre-sized new ArrayList<>(threshold) on every compaction pick (UnifiedCompactionStrategy.java:562)

threshold = 2+W (:111-114) with no upper bound on scaling_parameters (parseScalingParameter only checks F >= 2, :116-138; Controller.validateOptions only parses, Controller.java:466-470). Needs a non-default value: 'T2147483647' -> Object[Integer.MAX_VALUE] ('Requested array size exceeds VM limit'); 'T1000000000' -> ~4 GB per Level per pick; 'T100000000' -> ~400 MB. Allocated in formLevels (:469, :487) on every background compaction check (:220-227, :325-333), so one accepted ALTER TABLE makes every replica OOM (JVMStabilityInspector.java:108-131 -> kill -9) and the OOM repeats after a restart. At the default T4 it is 4 slots.

Full agent output: stage-5 autonomous draft of order 238 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-730

**Case file:** `scaling_parameters-Level-maxSize--autonomous` (order 238) · **Agent:** guided · **Patterns:** ['CP-16', 'CP-7', 'CP-6']

**Summary:** UnifiedCompactionStrategy.Level.sstables = new ArrayList<>(threshold) (UnifiedCompactionStrategy.java:562), built for L0 on every formLevels call (:468)

threshold = 2+W from scaling_parameters (:111-114); W parsed with Integer.parseInt, only f>=2 checked (:116-136), Controller.validateOptions accepts it (Controller.java:468-470); ALTER takes effect immediately; Object[threshold] allocated eagerly on every background compaction check (getNextBackgroundTask :220 -> :325 -> :375), even for an empty table; nothing refuses before OutOfMemoryError. Default T4: 32 B. T100000000: 400 MB; T600000000: 2.4 GB; T2000000000: 8 GB per Level per check; multiplied by UCS strategy instances checked concurrently on compaction threads. Same field as sibling case scaling_parameters-Level-threshold--autonomous.

Full agent output: stage-5 guided draft of order 238 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-731

**Case file:** `scaling_parameters-Level-maxSize--autonomous` (order 238) · **Agent:** guided · **Patterns:** ['CP-16', 'CP-6']

**Summary:** formLevels' levels list and the Level objects appended by the while(true) loop (UnifiedCompactionStrategy.java:464, :482-497)

Loop ends only when density < max, max = floor(min*F*o) (Controller.java:668-671); o = -Dunified_compaction.survival_factor (default 1, parsed with no range check, Controller.java:113-118, CassandraRelevantProperties.java:614, :831-837). With F*o <= 1 (o=0.5 with N/T2, o<=0.25 with default T4, o=0/negative/NaN) max never grows; the first SSTable above L0 max (~0.55 x flush size) makes the loop append empty Levels (~120 B each at T4, incl. Object[threshold]) without end inside synchronized getNextBackgroundTask (:220); MAX_LEVELS=32 (:70) is only an initial capacity. 2 GiB heap fills after ~17 M steps, 8 GiB after ~70 M. At the shipped default o=1 the loop always ends.

Full agent output: stage-5 guided draft of order 238 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-732

**Case file:** `scaling_parameters-getBuckets-maxOverlap--autonomous` (order 236) · **Agent:** autonomous · **Patterns:** —

**Summary:** UCS compaction inputs: one 256 KiB unpooled direct read-ahead buffer (+16 KiB pool chunk) per input SSTableSimpleScanner, all open for the whole task

max_sstables_to_compact defaults to 0 -> Integer.MAX_VALUE (javadoc says 32); constructPick returns the whole bucket, or f^k per overlap section bounded only by maxOverlap; t is a trigger, so overlap grows without bound under compaction lag (stage 4 arm L: overlap 12 > t=4, 39 SSTables) or after disableautocompaction; at T4, overlap 4096 -> 4096-input pick ~1.1 GiB direct per compaction, 2-4 concurrent exceed the default 1/4-RAM MaxDirectMemorySize (4 GiB on 16 GiB). Controller.java:202-203,414; UnifiedCompactionStrategy.java:759-826; CompactionTask.java:200-202; SSTableSimpleScanner.java:76; CompressedChunkReader.java:236-247; ThreadLocalReadAheadBuffer.java:79-88; Config.java:341

Full agent output: stage-5 autonomous draft of order 236 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-733

**Case file:** `scaling_parameters-getBuckets-maxOverlap--autonomous` (order 236) · **Agent:** autonomous · **Patterns:** —

**Summary:** Range reads: one 256 KiB unpooled direct read-ahead buffer (+16 KiB) per intersecting SSTable, all opened before the merge

PartitionRangeReadCommand opens a BigTableScanner (openDataReaderForScan) on every intersecting SSTable; SSTables per read follow overlap, which t does not cap under compaction lag; 500 lagging SSTables x 32 concurrent_reads ~ 4.3 GiB direct, more than the 1/4-RAM default on a 16 GiB node; one full-range read over 4096 SSTables ~ 1.1 GiB. PartitionRangeReadCommand.java:331-341; BigTableReader.java:147-149; SSTableScanner.java:78; CompressedChunkReader.java:236-247; ThreadLocalReadAheadBuffer.java:79-88

Full agent output: stage-5 autonomous draft of order 236 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-734

**Case file:** `scaling_parameters-getBuckets-maxOverlap--autonomous` (order 236) · **Agent:** autonomous · **Patterns:** —

**Summary:** ThreadLocalReadAheadBuffer per-thread HashMap<path, Block>: entries added by every scan, never removed on the scanning thread

clear(true) frees the buffer but keeps the entry; the only remove is close(), which runs on the ScheduledExecutors.nonPeriodicTasks tidier thread and touches that thread's map; SEP read workers never exit and SSTable names are never reused, so entries grow with uptime: ~60-70 B per (thread, file) + ~150-200 B path per file; ~100 workers range-scanning ~10k new SSTables/day ~ 70 MB/day of heap, GBs after months. ThreadLocalReadAheadBuffer.java:41-48,90-93,132-156; CompressedChunkReader.java:241-254,311-316; FileHandle.java:237-256; SSTableReader.java:1540; SEPWorker.java:96-118

Full agent output: stage-5 autonomous draft of order 236 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-735

**Case file:** `scaling_parameters-getBuckets-maxOverlap--autonomous` (order 236) · **Agent:** guided · **Patterns:** ['CP-2', 'CP-6', 'CP-7', 'CP-8']

**Summary:** UCS compaction task: per-input direct LZ4 read-ahead buffers (256 KiB each) of a pick whose width is unbounded because max_sstables_to_compact ships off (0 -> Integer.MAX_VALUE)

Controller.java:414, :201-202 (javadoc :120-127 says 32); UnifiedCompactionStrategy.java:803-824 layout pick = largest 4^k <= overlap at T4, all for levelled; CompactionTask.java:201 -> AbstractCompactionStrategy.java:257-269 opens all scanners up front; CompressedChunkReader.java:241-245 -> ThreadLocalReadAheadBuffer.java:78-91 allocateDirect 256 KiB (Config.java:341). ~0.3 MiB/input: 256 inputs ~80 MiB, 4,096 inputs (backlog after disabled autocompaction / long lag) ~1.2 GiB per compaction x concurrent_compactors 2-8 vs MaxDirectMemorySize = 1/4 RAM. Stage 4 arm L compacted a 39-SSTable backlog as one bucket. Only stop: JVM direct-memory OOM.

Full agent output: stage-5 guided draft of order 236 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-736

**Case file:** `scaling_parameters-getBuckets-maxOverlap--autonomous` (order 236) · **Agent:** guided · **Patterns:** ['CP-11', 'CP-7', 'CP-6', 'CP-8']

**Summary:** Partition-range reads over an L0 SSTable backlog: one 256 KiB direct read-ahead buffer per intersecting SSTable per read thread; t is only a compaction trigger, so the SSTable count is uncapped under compaction lag

UnifiedCompactionStrategy.java:671 (trigger only, no writer back-pressure; stage 4 arm L overlap 12 vs t=4, 39 SSTables); PartitionRangeReadCommand.java:331-347 opens every intersecting SSTable at once; SSTableScanner.java:78 -> CompressedChunkReader.java:95, :241-245 -> ThreadLocalReadAheadBuffer.java:78-91. N=1,000 SSTables x ~0.27 MiB x concurrent_reads 32 ~ 8.5 GiB direct vs 1/4-RAM limit.

Full agent output: stage-5 guided draft of order 236 (stage 4/5 run of 2026-12-02, filed 2026-12-02).

## OC-737

**Case file:** `scaling_parameters-getBuckets-maxOverlap--autonomous` (order 236) · **Agent:** guided · **Patterns:** ['CP-9', 'CP-8']

**Summary:** Bloom filters (Native.malloc, outside -Xmx and MaxDirectMemorySize, no node-wide cap), multiplied by the superseded copies t keeps under overwrites

OffHeapBitSet.java:48 -> Memory.java:65 -> MemoryUtil.java:81-84; stage 4 arm C: 10.0 copies and BF x10.0 at T16 vs T2; 1.25 B per partition copy at fp 0.01; 1e9 partitions -> 1.25 GB per copy, x up to ~t copies, on top of 1/2-RAM heap + 1/4-RAM direct -> kernel/container kill. Weaker: needs ~1e9 partitions and an overwrite-heavy table.

Full agent output: stage-5 guided draft of order 236 (stage 4/5 run of 2026-12-02, filed 2026-12-02).
