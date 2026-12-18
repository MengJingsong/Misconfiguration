I found ten OOM-related code paths in this Cassandra tree. Only one actually causes an OOM on purpose. The rest either throw or catch an OOM, or are places where memory piles up and the code puts a limit on it. I searched for OOM-related code and comments and read each hit. I did not audit all ~6,700 files for every collection that could grow without limit, so treat this as the known hotspots, not a complete list.

### 1. Deliberate heap exhaustion (this one really does cause an OOM)
- **Path:** any thrown error → `JVMStabilityInspector.inspectThrowable` → `forceHeapSpaceOomMaybe`
- **Held at:** `src/java/org/apache/cassandra/utils/JVMStabilityInspector.java:204`, where `ignored.add(new long[Integer.MAX_VALUE / 2])` runs in a `while(true)` loop (list created at `:199`).
- When the OOM is not a heap OOM (for example direct memory or metaspace), it fills the Java heap until a heap OOM happens. That makes the JVM's `-XX:OnOutOfMemoryError` and heap-dump-on-OOM options fire (CASSANDRA-15214/17128). It is called from `:127`. Heap and GC-overhead OOMs are skipped (`:184`, `:195`).

### 2. Off-heap allocation failure (throws an OOM)
- **Path:** `Memory.allocate` / `SafeMemory` / `RefCountedMemory` → `MemoryUtil.allocate`
- **Held at:** `src/java/org/apache/cassandra/io/util/Memory.java:65` (native `peer`). It throws `OutOfMemoryError` at `:69` if malloc returns 0.
- Callers of this path:
  - **Bloom filters:** `utils/obs/OffHeapBitSet.java:48`. The OOM is turned into a `RuntimeException` at `:52`. Size is capped at 16 GB at `:44`. A very low `bloom_filter_fp_chance` on a large table pushes this toward native OOM.
  - **Serializing row cache:** `cache/SerializingCache.java:100`. The OOM is swallowed at `:102–104` and the value just isn't cached.

### 3. Direct buffer pool
- **Path:** `BufferPool` allocating a macro chunk
- **Held at:** `src/java/org/apache/cassandra/utils/memory/BufferPool.java:460` (`allocateDirectAligned(MACRO_CHUNK_SIZE)`), with chunks kept in `macroChunks` at `:472`.
- The pool has a size cap (`:443`). A direct-memory OOM is caught at `:462` and the pool falls back to on-heap buffers. Under sustained pressure that moves the load onto the Java heap.

### 4. Collection deserialization (CASSANDRA-12618)
- **Path:** CQL value of a list, set or map → `*Serializer.deserialize`
- **Held at:** `serializers/ListSerializer.java:112` (`new ArrayList<>(Math.min(n, 256))`), and the same pattern in `MapSerializer.java:~131` and `SetSerializer.java:~116`.
- The length prefix `n` comes from the incoming data. Starting capacity is capped at 256, so a corrupt or malicious `n` no longer triggers a huge allocation up front. Elements are still added one by one, each limited by the bytes actually present.

### 5. Repair Merkle trees
- **Path:** validation compaction → `ValidationManager.createMerkleTrees` → `MerkleTrees.addMerkleTree`
- **Held at:** `src/java/org/apache/cassandra/repair/ValidationManager.java:80`. Tree depth is capped by `MerkleTree.estimatedMaxDepthForBytes` (`utils/MerkleTree.java:1520`) using `repair_session_space` divided by RF (`:62–63`).
- The coordinator holds RF trees at once. Setting `repair_session_space` above heap/4 only logs a warning (`config/DatabaseDescriptor.java:614–615`, `:4097`). Nothing stops it.
- **A bug I noticed:** `ValidationManager.java:62` multiplies `int * 1048576` in 32-bit arithmetic, so any `repair_session_space` of 2048 MiB or more overflows. The result clamps to 1 byte at `:71`, so trees come out tiny. That makes repair coarse but does not cause an OOM.

### 6. Hints piling up on the coordinator
- **Path:** `StorageProxy` write → hint for a down or slow replica
- **Held at:** hints in flight, tracked by `StorageMetrics.totalHintsInProgress`. The guard is at `src/java/org/apache/cassandra/service/StorageProxy.java:1592`, which throws `OverloadedException` once `maxHintsInProgress` is exceeded.

### 7. SAI vector (ANN) top-k
- **Path:** ANN query → `VectorTopKProcessor`
- **Held at:** `index/sai/plan/VectorTopKProcessor.java:91` (`topK` priority queue) and `:93`/`:112` (`unfilteredByPartition`). Tombstones are added at `:112–113` and `:205` with no count limit. Those rely on `TombstoneOverwhelmingException` from `ReadCommand#withMetricsRecording`.
- The query limit is checked against `MAX_TOP_K` at `index/sai/StorageAttachedIndex.java:503`.

### 8. Offline SSTable writer buffer (CQLSSTableWriter)
- **Path:** `CQLSSTableWriter` → `SSTableSimpleUnsortedWriter.getUpdateFor`
- **Held at:** `io/sstable/SSTableSimpleUnsortedWriter.java:91` (`buffer.put(key, …)`). It flushes when `currentSize > maxSStableSizeInBytes` (`:110`).
- The size count is based on serialized size (`:101–103`), which is less than the real heap usage. A large buffer size can OOM the process using the writer, and `CQLSSTableWriter.java:557/577` says to lower the buffer size if that happens.

### 9. GROUP BY and aggregation queries
- **Path:** `SelectStatement` aggregate or GROUP BY → `AggregationQueryPager`
- **Mitigation:** these queries are always paged internally (`cql3/statements/SelectStatement.java:899`, `service/pager/AggregationQueryPager.java:37`, `db/filter/DataLimits.java:639`), so a whole partition is never held in memory at once.

### 10. Streaming receive
- **Mitigation:** `db/streaming/CassandraStreamReceiver.java:210` applies streamed rows in batches of `MAX_ROWS_PER_BATCH` so it doesn't build one huge mutation in memory.

**Summary:** only #1 forces an OOM. #2 and #3 are where native or direct memory actually runs out. #5 and #8 are the ones most likely to OOM because of configuration, since their limits are only warnings or rough estimates. #4, #6, #7, #9 and #10 are known OOM sources that are already limited. If you want a deeper sweep (for example memtable sizing, native transport frame limits, or other unbounded queues and maps), I can continue.