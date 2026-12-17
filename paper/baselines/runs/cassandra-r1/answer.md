This is the Apache Cassandra source tree. Below are the settings where the code or its comments tie the value to OOM or heap pressure, with each one's use site. Paths are relative to `src/java/org/apache/cassandra/`.

### Settings the code explicitly ties to OOM or heap pressure

| # | Setting and constraint | Where it's used |
|---|---|---|
| 1 | **`repair_session_space`** (`cassandra.yaml`). Default is heap ÷ 16. It must be at least 1 MiB. Above heap ÷ 4, Cassandra logs a warning that it "is likely to cause heap pressure". It caps the memory for Merkle trees, split as `space / RF` per validation. `MerkleTree.java:1497-1500` says the cap exists so oversized trees don't "OOM the JVM". | Checked at `config/DatabaseDescriptor.java:609-615` (and again at `:4094-4098` when set at runtime through JMX). Used at `repair/ValidationManager.java:62` and `:74` → `utils/MerkleTree.java:1520` |
| 2 | **`repair_session_max_tree_depth`** (deprecated). Must be at least 10. Above 20, Cassandra warns it "could lead to excessive memory usage". If unset it's 20, which also caps the tree depth derived from `repair_session_space`. | Checked at `config/DatabaseDescriptor.java:596-607`. Used at `repair/ValidationManager.java:76` |
| 3 | **`tombstone_failure_threshold`**. Default is 100000. When a read scans more tombstones than this, the query is aborted. SAI vector top-k relies on this abort "to prevent OOM", because it keeps every tombstone in memory. | Checked at `db/ReadCommand.java:529` and `:591`. The dependency is commented at `index/sai/plan/VectorTopKProcessor.java:108-112` and `:197-200` |
| 4 | **`-Dcassandra.sai.vector_search.max_top_k`**. Default is 1000. Vector queries with a LIMIT above this are rejected "to avoid OOM when filtering top-k". | Defined at `config/CassandraRelevantProperties.java:479` and `index/sai/disk/v1/IndexWriterConfig.java:57`. Enforced at `index/sai/StorageAttachedIndex.java:502-504` |
| 5 | **`-Dcassandra.repair.mutation_repair_rows_per_batch`**. Default is 100. Streamed partitions that go through the write path (CDC, MVs) are split into batches of this many rows "to avoid OOMing". | Defined at `config/CassandraRelevantProperties.java:410` and `db/streaming/CassandraStreamReceiver.java:63`. Used at `:210-212` |
| 6 | **`CQLSSTableWriter` buffer / max SSTable size** (`withMaxSSTableSizeInMiB`, `withBufferSizeInMiB`). The docs say the 128 MiB default suits a 1 GiB heap: "If you experience OOM … lower this value." | Documented at `io/sstable/CQLSSTableWriter.java:556-557` and `:576-577`. Enforced at `io/sstable/SSTableSimpleUnsortedWriter.java:74` and `:110` (the size is estimated loosely, see the comment at `:98-102`) |
| 7 | **Internal paging page size** for GROUP BY and aggregate queries. Uses `DEFAULT_PAGE_SIZE` when the client gives no page size, so these queries are "always paged internally to avoid OOM". | `cql3/statements/SelectStatement.java:899-902` |

### Heap-derived memory budgets
These are sized from `Runtime.maxMemory()` by default. Setting them by hand without accounting for heap size can exhaust heap or direct memory.

| Setting | Default and check | Where it's used |
|---|---|---|
| `memtable_heap_space` / `memtable_offheap_space` | heap ÷ 4 each. Heap space must be greater than 0 (`config/DatabaseDescriptor.java:583-594`) | `db/memtable/AbstractAllocatorMemtable.java:81-82` |
| `file_cache_size` | min(512 MiB, heap ÷ 4) (`config/DatabaseDescriptor.java:576-577`) | `cache/ChunkCache.java:50`, `utils/memory/BufferPools.java:38` |
| `networking_cache_size` | min(128 MiB, heap ÷ 16) (`config/DatabaseDescriptor.java:573-574`) | `utils/memory/BufferPools.java:44` |
| `native_transport_max_request_data_in_flight` / `_per_ip` | heap ÷ 10 and heap ÷ 40 (`config/DatabaseDescriptor.java:649-657`) | `transport/ClientResourceLimits.java:64`, `:81`, `:86` |

### Related setting
`StartupChecks.checkOutOfMemoryHandling` (`service/StartupChecks.java:372-386`) logs a warning if the JVM has no `-XX:+ExitOnOutOfMemoryError`, `-XX:+CrashOnOutOfMemoryError` or `-XX:OnOutOfMemoryError=` option. This doesn't cause OOM, but it decides what happens when one occurs. That handling is in `utils/JVMStabilityInspector.java:108-131`.

I only covered settings that the code links to memory use. Other size settings, like `max_value_size` and `native_transport_max_frame_size`, also limit allocation sizes, but the code doesn't connect them to OOM in the same way.