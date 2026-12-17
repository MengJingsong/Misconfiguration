I found eight settings in this Cassandra source tree that the code or the shipped `cassandra.yaml` ties to running out of memory. I took them from the places that mention OOM or heap pressure and then followed each setting to where the code reads it. I haven't reproduced any OOM; this is from reading the code.

### Repair (Merkle trees)

**1. `repair_session_space`**: the memory budget for Merkle trees during repair. Default is 1/16 of the heap, minimum 1 MiB, and it warns if set above 1/4 of the heap.
- Default and checks: `src/java/org/apache/cassandra/config/DatabaseDescriptor.java:609-615` (also the runtime setter at `:4094-4097`)
- Used: `src/java/org/apache/cassandra/repair/ValidationManager.java:62` turns it into a byte budget (divided by the replication factor). `:74` uses that to cap tree depth through `MerkleTree.estimatedMaxDepthForBytes`, which exists to keep trees from "OOM the JVM" (`src/java/org/apache/cassandra/utils/MerkleTree.java:1500`).

**2. `concurrent_merkle_tree_requests`**: defaults to `0`, which means no limit.
- Default: `src/java/org/apache/cassandra/config/Config.java:210`
- Used: `src/java/org/apache/cassandra/repair/RepairCoordinator.java:127` (`Scheduler.build(...)`)
- `conf/cassandra.yaml:848-849` says this "can produce OOM for commands repairing multiple tables or multiple virtual nodes." The budget in item 1 applies to each validation, not to the whole repair command, so with no limit the total memory grows with the number of tables × ranges.

**3. `repair_session_max_tree_depth`** (deprecated): an extra cap on tree depth.
- Used: `src/java/org/apache/cassandra/repair/ValidationManager.java:76`

### Reads

**4. `tombstone_failure_threshold`**: default 100000.
- Default: `src/java/org/apache/cassandra/config/Config.java:535`
- Used: `src/java/org/apache/cassandra/db/ReadCommand.java:529`, enforced at `:591` / `:601` (throws `TombstoneOverwhelmingException`)
- SAI vector top-k processing keeps every tombstone in memory and relies on this check "to prevent OOM" (`src/java/org/apache/cassandra/index/sai/plan/VectorTopKProcessor.java:109`, `:198`). Raising the threshold a lot removes that protection.

**5. `cassandra.sai.vector_search.max_top_k`** (JVM system property, default 1000): the largest LIMIT allowed on vector (ANN) queries.
- Defined: `src/java/org/apache/cassandra/config/CassandraRelevantProperties.java:479` → `src/java/org/apache/cassandra/index/sai/disk/v1/IndexWriterConfig.java:57`
- Used: `src/java/org/apache/cassandra/index/sai/StorageAttachedIndex.java:502-504`, which says it is there to "avoid OOM when filtering top-k."

### Writes and hints

**6. `maxHintsInProgress`**: not a yaml setting. Defaults to 128 × CPU count and can be changed at runtime through JMX (`setMaxHintsInProgress`).
- Default: `src/java/org/apache/cassandra/service/StorageProxy.java:202`; setter at `:2750`
- Used: `src/java/org/apache/cassandra/service/StorageProxy.java:1587-1595`, which rejects writes ("avoid OOMing due to excess hints").

### Off-heap buffer pool

**7. `file_cache_size`** (default is the smaller of 1/4 of the heap and 512 MiB) **together with JVM `-XX:MaxDirectMemorySize`**
- Read: `src/java/org/apache/cassandra/utils/memory/BufferPools.java:38`, `src/java/org/apache/cassandra/cache/ChunkCache.java:50`
- Used: `src/java/org/apache/cassandra/utils/memory/BufferPool.java:443` checks the limit. `:462` catches the direct-memory `OutOfMemoryError` when `file_cache_size` is bigger than the direct memory the JVM allows, then falls back to on-heap allocation. `buffer_pool_use_heap_if_exhausted` (`conf/cassandra.yaml:755-759`) decides that same on-heap vs off-heap fallback.

### Offline SSTable writer (client tool)

**8. `CQLSSTableWriter.Builder.withMaxSSTableSizeInMiB` / `withBufferSizeInMiB`**: default 128 MiB. The docs say: "If you experience OOM while using the writer, you should lower this value."
- Documented: `src/java/org/apache/cassandra/io/sstable/CQLSSTableWriter.java:556-557`, `:576-577`
- Used: `src/java/org/apache/cassandra/io/sstable/SSTableSimpleUnsortedWriter.java:74`, checked at `:110`. The comment at `:101` notes the size count is approximate, so actual heap use can be higher than the setting.

**Not covered:** settings like `memtable_heap_space`, `native_transport_max_request_data_in_flight`, `native_transport_max_frame_size` and `column_index_cache_size` also limit memory use. I left them out because nothing in this tree describes them as OOM causes. I can trace those too if you want a broader list.