I found 8 configuration constraints in this Cassandra tree that guard against OOM, or can cause it if set too loosely. I picked them because the code or `conf/cassandra.yaml` explicitly ties each one to OOM, heap exhaustion or heap pressure. I read every code location listed below; I did not run anything.

| # | Constraint (default) | What it bounds / OOM risk | Code that uses it |
|---|---|---|---|
| 1 | **`repair_session_space`** (default 1/16 of heap, minimum 1 MiB). A warning is logged if it is over 1/4 of heap (`cassandra.yaml:840`) | Total memory budget for Merkle trees during repair. If set too high, repair puts pressure on the heap. | Budget split per replica and range: `src/java/org/apache/cassandra/repair/ValidationManager.java:62`. Startup check: `DatabaseDescriptor.java:609-615`. Runtime (JMX) check: `DatabaseDescriptor.java:4096` |
| 2 | **`concurrent_merkle_tree_requests`** (default: no limit) | The yaml says no limit "can produce OOM for commands repairing multiple tables or multiple virtual nodes" (`cassandra.yaml:842-849`). Each concurrent tree can take the full `repair_session_space`. | `src/java/org/apache/cassandra/repair/RepairCoordinator.java:127` (`Scheduler.build(...)`) |
| 3 | **`repair_session_max_tree_depth`** (default 20, minimum 10). Above 20 logs "could lead to excessive memory usage" | Caps the depth of each Merkle tree. Size grows as 2^depth. | `src/java/org/apache/cassandra/repair/ValidationManager.java:76`. Validation: `DatabaseDescriptor.java:601-602`, `:4080` |
| 4 | **`tombstone_failure_threshold`** (default 100000, `cassandra.yaml:1815`) | Tombstones scanned during a read are kept in memory. The yaml warns this can "exhaust the server heap". When the limit is passed, a `TombstoneOverwhelmingException` is thrown. | Read at `src/java/org/apache/cassandra/db/ReadCommand.java:529`, checked at `ReadCommand.java:591`. SAI vector search depends on this check "to prevent OOM": `index/sai/plan/VectorTopKProcessor.java:109`, `:198` |
| 5 | **`replica_filtering_protection.cached_rows_fail_threshold`** (`cassandra.yaml:1822-1835`) | Caps how many replica rows the coordinator holds on heap for filtering and index queries above ONE/LOCAL_ONE. | `src/java/org/apache/cassandra/service/reads/DataResolver.java:258` |
| 6 | **`prepared_statements_cache_size`** (default max(1/256 of heap, 10 MiB)) | The yaml says "a too large value will result in long running GCs and possibly out-of-memory errors" (`cassandra.yaml:494-495`). | `src/java/org/apache/cassandra/cql3/QueryProcessor.java:107`, per-statement check at `:825`. Resolved at `DatabaseDescriptor.java:795-804` |
| 7 | **`max_hints_in_progress`** (default `128 * availableProcessors`, `StorageProxy.java:202`; can be changed via JMX `setMaxHintsInProgress`, `:2750`) | Limits hints in flight "to avoid OOMing due to excess hints". Writes beyond the limit are rejected with `OverloadedException`. | `src/java/org/apache/cassandra/service/StorageProxy.java:1592` (`checkHintOverload`) |
| 8 | **`cassandra.sai.vector_search.max_top_k`** system property (default 1000, `CassandraRelevantProperties.java:479`) | Caps the ANN query LIMIT to "avoid OOM when filtering top-k". | Loaded at `index/sai/disk/v1/IndexWriterConfig.java:57`, enforced at `src/java/org/apache/cassandra/index/sai/StorageAttachedIndex.java:503` |

**Related settings I left out of the table:**
- **`CQLSSTableWriter` buffer size** (`io/sstable/CQLSSTableWriter.java:557`, `:577`). This is a client-side builder option for bulk-loading tools, not server config. Its docs tell you to lower it if the writer runs out of memory.
- **Cache and pool sizes:**
  - `key_cache_size`, `row_cache_size` and `counter_cache_size`
  - `memtable_heap_space` and `memtable_offheap_space`
  - `networking_cache_size` and `file_cache_size`, plus `buffer_pool_use_heap_if_exhausted`

  All of these set how much memory is allocated. If they are too large for the heap or RAM they can cause OOM, but the source doesn't flag them as OOM guards the way it does the 8 above.

`conf/cassandra_latest.yaml` carries the same repair warnings at lines 844-860.