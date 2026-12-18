This is the Apache Cassandra tree. I'm listing the settings that the code or `conf/cassandra.yaml` explicitly links to OOM, heap exhaustion or heap pressure. For each one there's a pointer to where it's documented and the file:line where the code enforces or uses it.

### Repair / Merkle trees
| Constraint | Documented / validated | Where the code uses it |
|---|---|---|
| **`concurrent_merkle_tree_requests`**: unlimited by default. The yaml warns this "can produce OOM" when a repair covers several tables or vnodes. | `conf/cassandra.yaml:842-849` | `src/java/org/apache/cassandra/repair/RepairCoordinator.java:127` (`Scheduler.build(...)`) |
| **`repair_session_space`**: default is 1/16 of the heap. Startup warns about "heap pressure" if it's above 1/4 of the heap. | `src/java/org/apache/cassandra/config/DatabaseDescriptor.java:609-615`; also checked when set at runtime at `DatabaseDescriptor.java:4096-4098` | `src/java/org/apache/cassandra/repair/ValidationManager.java:62` (the per-validation byte budget, divided by RF) |
| **`repair_session_max_tree_depth`**: must be at least 10. Values above 20 log "excessive memory usage". | `DatabaseDescriptor.java:599-602`, `DatabaseDescriptor.java:4080-4081` | `ValidationManager.java:76`. It caps the depth from `MerkleTree.estimatedMaxDepthForBytes`, whose doc says it exists so trees don't "OOM the JVM" (`src/java/org/apache/cassandra/utils/MerkleTree.java:1497-1500`). |

### Read path
| Constraint | Documented | Where the code uses it |
|---|---|---|
| **`tombstone_failure_threshold`** (default 100000): tombstones are kept in memory during scans and "can… exhaust the server heap". | `conf/cassandra.yaml:1805-1815`, `src/java/org/apache/cassandra/config/Config.java:535` | `src/java/org/apache/cassandra/db/ReadCommand.java:529` (aborts the query at about line 594) |
| **`replica_filtering_protection.cached_rows_fail_threshold`** (default 32000): limits how many replica rows the coordinator holds on heap. | `conf/cassandra.yaml:1817-1835` | `src/java/org/apache/cassandra/service/reads/DataResolver.java:258` |
| **`cassandra.sai.vector_search.max_top_k`** (system property, default 1000): limits the ANN `LIMIT` "to avoid OOM when filtering top-k". | `src/java/org/apache/cassandra/config/CassandraRelevantProperties.java:479` → `src/java/org/apache/cassandra/index/sai/disk/v1/IndexWriterConfig.java:57` | `src/java/org/apache/cassandra/index/sai/StorageAttachedIndex.java:502-504` |

### Caches and write path
| Constraint | Documented | Where the code uses it |
|---|---|---|
| **`prepared_statements_cache_size`**: default is the larger of 1/256 of the heap and 10 MiB. The yaml says too large a value causes "possibly out-of-memory errors". | `conf/cassandra.yaml:490-508` | `src/java/org/apache/cassandra/cql3/QueryProcessor.java:107` and `:115` (`maximumWeight`), plus the per-statement check at `:825` |
| **`batch_size_fail_threshold`** (default 50 KiB). Raising it "can lead to node instability". | `conf/cassandra.yaml:1837-1844` | `src/java/org/apache/cassandra/cql3/statements/BatchStatement.java:349` |
| **`sai_options.segment_write_buffer_size`** (default 1024 MiB): total memory for building SAI segments. | `conf/cassandra.yaml:1790-1794` | `src/java/org/apache/cassandra/index/sai/disk/v1/V1OnDiskFormat.java:126` |

### Hints (runtime/JMX, not in the yaml)
- **`maxHintsInProgress`**: default is 128 × available processors and can be changed through `StorageProxyMBean.setMaxHintsInProgress`. The comment says it exists to "avoid OOMing due to excess hints". It's defined at `src/java/org/apache/cassandra/service/StorageProxy.java:202` and enforced at `StorageProxy.java:1592`.

### Offline tooling
- **`CQLSSTableWriter` buffer size** (`withMaxSSTableSizeInMiB`, default 128 MiB): "If you experience OOM while using the writer, you should lower this value" (`src/java/org/apache/cassandra/io/sstable/CQLSSTableWriter.java:556-557`). It's enforced in `src/java/org/apache/cassandra/io/sstable/SSTableSimpleUnsortedWriter.java:110`.

Many other settings also size memory pools, such as `memtable_heap_space`/`memtable_offheap_space`, the key/row/counter caches, `file_cache_size`, `networking_cache_size` and `index_summary_capacity`. Set too large, they could also exhaust heap or native memory, but the code and docs don't flag them as OOM risks, so I left them out. I can trace those as well if you want the wider list.