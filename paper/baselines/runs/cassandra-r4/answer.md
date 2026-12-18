This tree is Apache Cassandra. I found six configuration settings that the shipped `cassandra.yaml` comments or the startup code explicitly flag as able to exhaust the heap. Each one is listed with where its value is read and where it actually takes effect.

**1. `concurrent_merkle_tree_requests`** (default `0`, meaning no limit)
- **Risk:** `conf/cassandra.yaml:848-849` says: "There isn't a limit by default … this can produce OOM for commands repairing multiple tables or multiple virtual nodes."
- **Where it's used:** `src/java/org/apache/cassandra/repair/RepairCoordinator.java:127`, where `Scheduler.build(DatabaseDescriptor.getConcurrentMerkleTreeRequests())` sets how many validation (Merkle tree) requests can run at once. With `0`, nothing caps how many trees are in memory together.

**2. `repair_session_space`** (default is 1/16 of the heap)
- **Risk:** `conf/cassandra.yaml:827-835`. Repair commands that cover many tables or vnodes can exceed this limit, and at startup it logs a warning if the value is more than 1/4 of the heap (`DatabaseDescriptor.java:614-615`, and again at `:4096-4098` when set at runtime).
- **Where it's used:** `src/java/org/apache/cassandra/repair/ValidationManager.java:62`. The value, divided by the replication factor, sets the memory budget per tree, which decides how deep each Merkle tree can grow (`:71-74`).

**3. `tombstone_failure_threshold`** (default `100000`)
- **Risk:** `conf/cassandra.yaml:1805-1815`. Tombstones seen during a scan are kept in memory, and "this can cause performance problems and even exaust the server heap."
- **Where it's read:** `src/java/org/apache/cassandra/db/ReadCommand.java:529`.
- **Where it takes effect:** `ReadCommand.java:591-601`, which throws `TombstoneOverwhelmingException` once the count passes the threshold. Raising the value lets more tombstones build up in memory before the query is aborted.

**4. `replica_filtering_protection.cached_rows_fail_threshold`**
- **Risk:** `conf/cassandra.yaml:1817-1833`. For filtering and secondary-index reads above consistency level ONE, the coordinator holds replica rows on the heap, and this threshold limits how many.
- **Where it's read:** `src/java/org/apache/cassandra/service/reads/DataResolver.java:258`.
- **Where it takes effect:** `src/java/org/apache/cassandra/service/reads/ReplicaFilteringProtection.java:323-327`, where the query fails once the threshold is exceeded.

**5. `prepared_statements_cache_size`** (default is the larger of 1/256 of the heap or 10 MiB)
- **Risk:** `conf/cassandra.yaml:494-495` says "a too large value will result in long running GCs and possbily out-of-memory errors."
- **Where the default is set:** `DatabaseDescriptor.java:795-797`.
- **Where it's used:** `src/java/org/apache/cassandra/cql3/QueryProcessor.java:107` sets the cache capacity (also used at `:125` and `:129`), and `QueryProcessor.java:825` checks the size of each statement against it.

**6. `-XX:OnOutOfMemoryError` / `ExitOnOutOfMemoryError` (JVM options)**
These don't cause an OOM, but they decide what happens when one occurs. `conf/cassandra-env.sh:202-209` sets `-XX:OnOutOfMemoryError=kill -9 %p`, and `conf/jvm-server.options:120` sets `-XX:+HeapDumpOnOutOfMemoryError`.

Several other settings take their defaults as a fraction of the heap and could add to memory pressure if set too high. None of them carries an explicit OOM warning:
- `memtable_heap_space` and `memtable_offheap_space` (`DatabaseDescriptor.java:583-587`)
- `networking_cache_size` and `file_cache_size` (`:574` and `:577`)
- `native_transport_max_request_data_in_flight` and its per-IP variant (`:651` and `:656`)