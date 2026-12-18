I found eight settings that the yaml comments or code comments in this tree (Apache Cassandra) explicitly say can cause OOM or heap exhaustion. Each one below has the constraint and the line where it takes effect.

### 1. `concurrent_merkle_tree_requests` (default `0` = unlimited)
- **Constraint:** `0` puts no limit on how many Merkle tree validations a repair command runs at once. `cassandra.yaml:848-849` says this "can produce OOM for commands repairing multiple tables or multiple virtual nodes". Setting it to `1` is recommended.
- **Default:** `src/java/org/apache/cassandra/config/Config.java:210`
- **Used at:** `src/java/org/apache/cassandra/repair/RepairCoordinator.java:127`, where it sets the size of the validation scheduler.

### 2. `repair_session_space` (default 1/16 of heap, minimum 1 MiB)
- **Constraint:** This is the memory budget for Merkle trees per table and token range. Setting it above 1/4 of the heap only logs a warning ("likely to cause heap pressure"); nothing stops it.
- **Validated at:** `src/java/org/apache/cassandra/config/DatabaseDescriptor.java:609-615` at startup, and `DatabaseDescriptor.java:4091-4100` when changed at runtime over JMX.
- **Used at:** `src/java/org/apache/cassandra/repair/ValidationManager.java:62`. The budget is divided by RF and then by each range's share. The resulting depth estimate (`MerkleTree.java:1497-1500`) exists to keep trees from "OOM[ing] the JVM".

### 3. `repair_session_max_tree_depth` (deprecated, default 20, minimum 10)
- **Constraint:** A value above 20 only logs a warning: "could lead to excessive memory usage". Tree size grows as 2^depth.
- **Validated at:** `DatabaseDescriptor.java:596-606` and `DatabaseDescriptor.java:4080-4081`
- **Used at:** `src/java/org/apache/cassandra/repair/ValidationManager.java:76`

### 4. `prepared_statements_cache_size` (default max(10 MiB, heap/256))
- **Constraint:** `cassandra.yaml:494-495` warns that a value that is too large "will result in long running GCs and possibly out-of-memory errors". There is no upper bound; only `0` is rejected.
- **Computed at:** `DatabaseDescriptor.java:796-801`
- **Used at:** `src/java/org/apache/cassandra/cql3/QueryProcessor.java:107` and `:115` (the cache's maximum weight), and `QueryProcessor.java:825` (the size check for a single statement).

### 5. `tombstone_failure_threshold` (default 100000)
- **Constraint:** Scanned tombstones are kept in memory. `cassandra.yaml:1805-1809` says raising this threshold "can … exaust the server heap". It does not apply to local system keyspaces.
- **Used at:** `src/java/org/apache/cassandra/db/ReadCommand.java:529`, enforced at `ReadCommand.java:591`. SAI vector top-k also relies on this check to prevent OOM: `index/sai/plan/VectorTopKProcessor.java:108-109` and `:197-198`.

### 6. `replica_filtering_protection.cached_rows_fail_threshold`
- **Constraint:** This caps how many rows replica filtering protection can hold on-heap at the coordinator for a single query (`cassandra.yaml:1817-1828`).
- **Used at:** `src/java/org/apache/cassandra/service/reads/DataResolver.java:258`, enforced at `service/reads/ReplicaFilteringProtection.java:323`.

### 7. `cassandra.sai.vector_search.max_top_k` (JVM system property, default 1000)
- **Defined at:** `src/java/org/apache/cassandra/config/CassandraRelevantProperties.java:479`, read into `MAX_TOP_K` at `index/sai/disk/v1/IndexWriterConfig.java:57`.
- **Used at:** `src/java/org/apache/cassandra/index/sai/StorageAttachedIndex.java:503`. The comment there says the limit exists to "avoid OOM when filtering top-k".

### 8. `CQLSSTableWriter` buffer size (`withMaxSSTableSizeInMiB` / `withBufferSizeInMiB`, default 128 MiB for unsorted writes)
- **Constraint:** This applies to the offline bulk-writer tool, not the server. The Javadoc says to lower the value "if you experience OOM while using the writer" (`io/sstable/CQLSSTableWriter.java:556-557`).
- **Used at:** `CQLSSTableWriter.java:679` and `:740`, then `io/sstable/SSTableSimpleUnsortedWriter.java:74`.

### Related JVM settings
These don't cap memory, but they decide what happens when an OOM occurs:
- `conf/cassandra-env.sh:209`: `-XX:OnOutOfMemoryError=kill -9 %p`
- `conf/jvm-server.options:120`: `-XX:+HeapDumpOnOutOfMemoryError`
- `cassandra.printHeapHistogramOnOutOfMemoryError` (`CassandraRelevantProperties.java:404`), handled in `utils/JVMStabilityInspector.java`

**Scope:** I counted only settings that the source itself documents as an OOM or heap risk. Other memory-sizing settings can also exhaust memory if set too high: `memtable_heap_space`/`memtable_offheap_space`, `file_cache_size`, `networking_cache_size`, the key/row/counter cache sizes, and `index_summary_capacity`. I can trace where the code uses those too.