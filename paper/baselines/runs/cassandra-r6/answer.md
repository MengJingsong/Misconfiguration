This is the Apache Cassandra source tree. I searched `conf/cassandra.yaml` and `src/java` for settings that the code or docs tie to OOM or running out of heap, then traced each one to where the code reads it. I read the code at each location but didn't run anything.

### Settings explicitly linked to OOM or heap exhaustion

| # | Setting (cassandra.yaml) | Risk | Where the code uses it |
|---|---|---|---|
| 1 | **`concurrent_merkle_tree_requests`** (no limit by default) | Docs at `conf/cassandra.yaml:842-849`: with no limit, repairs covering several tables or vnodes "can produce OOM", because Merkle trees are built at the same time with no cap. | `src/java/org/apache/cassandra/repair/RepairCoordinator.java:127` (`Scheduler.build(DatabaseDescriptor.getConcurrentMerkleTreeRequests())`) |
| 2 | **`repair_session_space`** (default 1/16 of heap) | Memory allowed for Merkle trees per repair. `DatabaseDescriptor.java:4096-4098` warns that more than 1/4 of max heap "is likely to cause heap pressure". | `src/java/org/apache/cassandra/repair/ValidationManager.java:62` (memory budget split across replicas), then `ValidationManager.java:74` → `MerkleTree.estimatedMaxDepthForBytes`. The comment at `MerkleTree.java:1497-1500` says this avoids trees that "could OOM the JVM". |
| 3 | **`repair_session_max_tree_depth`** | `DatabaseDescriptor.java:4080-4081` warns that values above 20 "could lead to excessive memory usage" (tree size doubles with each level). | `src/java/org/apache/cassandra/repair/ValidationManager.java:76` |
| 4 | **`prepared_statements_cache_size`** | `conf/cassandra.yaml:494-495`: too large a value causes "long running GCs and possibly out-of-memory errors". | `src/java/org/apache/cassandra/cql3/QueryProcessor.java:107` (cache capacity) and `QueryProcessor.java:825` (per-statement size check) |
| 5 | **`tombstone_failure_threshold`** (default 100000) | `conf/cassandra.yaml:1805-1809`: tombstones read during a scan are kept in memory and can "exhaust the server heap". Raising or disabling this removes the limit. | `src/java/org/apache/cassandra/db/ReadCommand.java:529` |
| 6 | **`replica_filtering_protection.cached_rows_fail_threshold`** (default 32000) | `conf/cassandra.yaml:1817-1825`: replica results are held on-heap at the coordinator. This threshold limits how many rows one filtering or index query can hold. | `src/java/org/apache/cassandra/service/reads/DataResolver.java:258` |

### Related limits outside cassandra.yaml

- **`maxHintsInProgress`**: a JMX setting on `StorageProxyMBean`, not in cassandra.yaml. It defaults to `128 × cores` (`StorageProxy.java:202`). The check at `src/java/org/apache/cassandra/service/StorageProxy.java:1592` exists "to avoid OOMing due to excess hints" (comment at `StorageProxy.java:1587`). Setting it too high removes that protection.
- **`CQLSSTableWriter` buffer size**: set with `withMaxSSTableSizeInMiB` or the deprecated `withBufferSizeInMiB`, default 128 MiB. The docs at `src/java/org/apache/cassandra/io/sstable/CQLSSTableWriter.java:556-557` say to lower it "if you experience OOM". The buffering itself happens in `SSTableSimpleUnsortedWriter.java:101`. This applies to bulk-load clients, not the server.
- **`column_index_cache_size`**: per-sstable index entries up to this size are kept on heap (`conf/cassandra.yaml:1190-1193`). The docs don't say OOM directly, but raising it increases heap use. It's read at `src/java/org/apache/cassandra/io/sstable/format/big/RowIndexEntry.java:360` and `BigFormatPartitionWriter.java:73`.

The heap and off-heap pool sizes (`memtable_heap_space`, `memtable_offheap_space`, `file_cache_size`, key, row and counter caches) also use memory, but nothing in this tree ties them to OOM. I left them out for that reason. I can trace them too if you want a full memory-budget picture.

The default `conf/cassandra.yaml` leaves `concurrent_merkle_tree_requests` unlimited, so #1 is the only item here that can cause OOM without anyone changing a setting.