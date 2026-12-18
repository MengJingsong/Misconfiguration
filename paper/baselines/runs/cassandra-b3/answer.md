I didn't do a full audit: the tree has about 6,700 files. I followed explicit OOM handling, allocations sized by a length read from input, and unbounded queues, and I read the code at each line listed below. Five paths can still hold memory without a hard limit. The rest are already guarded.

## Paths with remaining OOM risk

**1. Shared executor task queue (read/mutation stages), on-heap**
- **Path:** request arrives → stage executor → `SEPExecutor.addTask()` → unbounded `ConcurrentLinkedQueue`.
- **Held at:** `src/java/org/apache/cassandra/concurrent/SEPExecutor.java:123` (`tasks.add(task)`); the queue is declared at `:68`.
- The queue has no cap. Client and internode traffic is limited earlier by byte budgets (`Config.java:259-261`, `:296-302`). Work queued from inside the node isn't limited that way, so a slow stage can build up a backlog until the heap runs out.

**2. Native-transport response flush queue, on-heap**
- **Path:** request handled → response queued for its connection → `Flusher.enqueue()`.
- **Held at:** `src/java/org/apache/cassandra/transport/Flusher.java:130` (`queued.add(item)`); declared at `:109`.
- This queue is also unbounded. Responses build up when a client reads slowly, and only the in-flight request limits keep that in check. If those limits are disabled or set high, large result sets can pile up here.

**3. Allocation sized by a length read from input, on-heap**
- **Path:** `ByteBufferUtil.readWithLength` / `readWithVIntLength` → `ByteBufferUtil.read(in, length)`.
- **Held at:** `src/java/org/apache/cassandra/utils/ByteBufferUtil.java:449` (`new byte[length]`), and the same pattern at `:457`.
- The full buffer is allocated before `readFully` checks that the bytes actually exist. On network paths the frame limits cap the length. When the data comes from disk (a corrupt SSTable, commit log or hints file), a bad length of up to about 2 GiB is allocated first.
- `src/java/org/apache/cassandra/utils/ByteArrayUtil.java:248` has the same pattern with no negative-length check, but I found no callers, so it looks like dead code.

**4. Hints in flight, on-heap**
- **Path:** write to a down or overloaded replica → hint generated → `checkHintOverload()`.
- **Held at:** the guard is `src/java/org/apache/cassandra/service/StorageProxy.java:1592`. The hint mutations are held in memory while in progress, and the per-host offset queues are created at `hints/HintsBuffer.java:205`.
- The guard limits the *number* of hints (`maxHintsInProgress`), not their *size*. Many large mutations can therefore still use a lot of heap. The guard also only rejects a write when that particular destination already has hints in progress.

**5. Native (malloc) allocation, off-heap**
- **Path:** `Memory(long bytes)` → `MemoryUtil.allocate`.
- **Held at:** `src/java/org/apache/cassandra/io/util/Memory.java:65`; it throws OOM at `:69` when malloc returns 0.
- This one is used for index summaries, compression offsets and bloom filters, and nothing here limits its size. `JVMStabilityInspector` (`utils/JVMStabilityInspector.java:193`) deliberately turns a non-heap OOM into a heap OOM so the JVM's normal OOM handling still runs.

## Paths that are already guarded

| Area | Where | Guard |
|---|---|---|
| Collection deserialization | `serializers/ListSerializer.java:112` (also `MapSerializer:131`, `SetSerializer:116`) | Initial capacity capped at 256 (CASSANDRA-12618) |
| Internode large messages | `net/InboundMessageHandler.java:200` | Endpoint/global reserve capacity |
| Native protocol frames | `config/Config.java:285` | 16 MiB max frame |
| Row cache | `cache/SerializingCache.java:100-104` | Catches OOM and returns null |
| Buffer pool | `utils/memory/BufferPool.java:460-468` | Catches OOM, falls back to on-heap, memory threshold |
| Merkle trees | `utils/MerkleTree.java:1497+` | Depth estimated to fit a byte budget |
| GROUP BY / aggregates | `service/pager/AggregationQueryPager.java:37` | Paged internally |
| Streaming receive | `db/streaming/CassandraStreamReceiver.java:210` | Rows applied in batches |

## Not covered
- Memtable growth, compaction and SAI/vector index building: I only saw the comments (e.g. `index/sai/plan/VectorTopKProcessor.java:109`, `StorageAttachedIndex.java:502`) and didn't follow those paths.
- `CQLSSTableWriter` / `SSTableSimpleUnsortedWriter` buffer sizing: it is set by the user (`io/sstable/CQLSSTableWriter.java:557`).
- Python code (`pylib/cqlshlib`), tests and tools.

If you have a specific OOM (a heap dump or a stack trace), I can trace that path directly. That will be much more precise than this survey.