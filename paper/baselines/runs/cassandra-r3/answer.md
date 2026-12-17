I found five configuration constraints that the code or config files explicitly link to running out of memory (OOM). This is the Apache Cassandra tree. To find them I searched for comments and docs that mention OOM or heap pressure, then traced each setting to where the code uses it.

### 1. `repair_session_space` (cassandra.yaml, in MiB)
This caps how much memory the Merkle trees built during a repair can use. It defaults to 1/16 of the heap, must be at least 1 MiB, and logs a warning if set above 1/4 of the heap ("likely to cause heap pressure").
- Declared at `src/java/org/apache/cassandra/config/Config.java:208`
- Checked at `src/java/org/apache/cassandra/config/DatabaseDescriptor.java:609-615` and `:4086-4100`
- **Used at** `src/java/org/apache/cassandra/repair/ValidationManager.java:62`. The budget is divided by the replication factor. `MerkleTree.estimatedMaxDepthForBytes` (`MerkleTree.java:1520`) then picks a tree depth that fits it (line 74), with the stated goal of not allocating trees "that could OOM the JVM".

### 2. `concurrent_merkle_tree_requests` (cassandra.yaml, default `0` = no limit)
The yaml says that with no limit, repairs covering several tables or virtual nodes "can produce OOM", because each request can use up to the full `repair_session_space`. Setting it to `1` is recommended.
- Documented at `conf/cassandra.yaml:842-861`
- Declared at `Config.java:210`
- **Used at** `src/java/org/apache/cassandra/repair/RepairCoordinator.java:127` (`Scheduler.build(DatabaseDescriptor.getConcurrentMerkleTreeRequests())`)

### 3. `tombstone_failure_threshold` (cassandra.yaml, default `100000`)
Tombstones that a scan reads are kept in memory, and the yaml warns this "can ... even exhaust the server heap". When the threshold is passed, the query is aborted with `TombstoneOverwhelmingException`. The SAI vector top-k code relies on this check to prevent OOM, as its comments at `VectorTopKProcessor.java:108-109` and `:197-198` say.
- Documented at `conf/cassandra.yaml:1805-1815`
- **Read at** `src/java/org/apache/cassandra/db/ReadCommand.java:529` and **enforced at** `ReadCommand.java:591-601`

### 4. `cassandra.sai.vector_search.max_top_k` (JVM system property, default `1000`)
This limits the LIMIT value allowed on vector (ANN) queries, "to avoid overflow of the vector graph internal data structure and avoid OOM when filtering top-k".
- Defined at `src/java/org/apache/cassandra/config/CassandraRelevantProperties.java:479`
- Loaded into `MAX_TOP_K` at `src/java/org/apache/cassandra/index/sai/disk/v1/IndexWriterConfig.java:57`
- **Enforced at** `src/java/org/apache/cassandra/index/sai/StorageAttachedIndex.java:503`

### 5. `CQLSSTableWriter` buffer / max SSTable size (`withMaxSSTableSizeInMiB` and the deprecated `withBufferSizeInMiB`/`withBufferSizeInMB`)
This sets how much data the offline SSTable writer holds in memory before writing an SSTable. The Javadoc says: "If you experience OOM while using the writer, you should lower this value" (the default of 128 MiB assumes a 1 GiB heap).
- Documented at `src/java/org/apache/cassandra/io/sstable/CQLSSTableWriter.java:556-557` and `:576-577`
- Set at `CQLSSTableWriter.java:545`, defaulted at `:679`
- **Used at** `CQLSSTableWriter.java:739-740`, where it is passed to `SSTableSimpleWriter` / `SSTableSimpleUnsortedWriter`. `SSTableSimpleUnsortedWriter.java:101` notes that the buffer size exists mainly to avoid OOM.

### Scope
These are only the settings the source itself ties to OOM, so the list is not complete. Other settings that size memory use could also cause OOM if set too high, such as memtable heap/off-heap space, key/row cache sizes, `file_cache_size`, and native transport frame and in-flight byte limits. I didn't trace those; I can if you want broader coverage. The JVM options for what happens on an OOM (`-XX:OnOutOfMemoryError`, `HeapDumpOnOutOfMemoryError` in `conf/cassandra-env.sh:202-212` and `conf/jvm-server.options:120`) are left out because they handle an OOM rather than cause one.