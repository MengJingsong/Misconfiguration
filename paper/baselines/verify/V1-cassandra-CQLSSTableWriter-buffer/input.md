# V1 input — BL1 claim(s) to verify (cassandra)

Constraint (summary): CQLSSTableWriter buffer (withMaxSSTableSizeInMiB / withBufferSizeInMiB; 128 MiB default)

## Claim C001 (cassandra-r3-05, replica 3)

- constraint: (see text)
- location: src/java/org/apache/cassandra/io/sstable/CQLSSTableWriter.java:556-557; CQLSSTableWriter.java:545; CQLSSTableWriter.java:739-740; SSTableSimpleUnsortedWriter.java:101

Claim text, as the one-instruction agent wrote it:

> ### 5. `CQLSSTableWriter` buffer / max SSTable size (`withMaxSSTableSizeInMiB` and the deprecated `withBufferSizeInMiB`/`withBufferSizeInMB`) This sets how much data the offline SSTable writer holds in memory before writing an SSTable. The Javadoc says: "If you experience OOM while using the writer, you should lower this value" (the default of 128 MiB assumes a 1 GiB heap). - Documented at `src/java/org/apache/cassandra/io/sstable/CQLSSTableWriter.java:556-557` and `:576-577` - Set at `CQLSSTableWriter.java:545`, defaulted at `:679` - **Used at** `CQLSSTableWriter.java:739-740`, where it is passed to `SSTableSimpleWriter` / `SSTableSimpleUnsortedWriter`. `SSTableSimpleUnsortedWriter.java:101` notes that the buffer size exists mainly to avoid OOM.

Adjudicator a1 ruled P (plausible, matches no verified case) with this path:

> CQLSSTableWriter.java:679 defaults the unsorted writer buffer to 128 MiB; SSTableSimpleUnsortedWriter.java:96-102 counts only serialized row size (comment: heap use is 'a lot more'), :110 syncs past it and :158-159 hands the full buffer to the DiskWriter (:216-223, which rebuilds each PartitionUpdate) while a new buffer fills, so heap exceeds 128 MiB at the default.

Adjudicator a2 ruled P (plausible, matches no verified case) with this path:

> Builder default 128 MiB (CQLSSTableWriter.java:395, :679) caps serialized bytes only: SSTableSimpleUnsortedWriter.java:98-103 counts serialized row size (comment: in-memory size is much larger), :110 syncs only past it, and :152-161/:214-223 hand the full buffer to DiskWriter while a new one fills, so two buffers of on-heap PartitionUpdate.Builder objects (several times the counted bytes) are live at once in the writer's (offline tool) JVM.

## Claim C007 (cassandra-r2-08, replica 2)

- constraint: (see text)
- location: src/java/org/apache/cassandra/io/sstable/CQLSSTableWriter.java:556-557; src/java/org/apache/cassandra/io/sstable/SSTableSimpleUnsortedWriter.java:74

Claim text, as the one-instruction agent wrote it:

> **8. `CQLSSTableWriter.Builder.withMaxSSTableSizeInMiB` / `withBufferSizeInMiB`**: default 128 MiB. The docs say: "If you experience OOM while using the writer, you should lower this value." - Documented: `src/java/org/apache/cassandra/io/sstable/CQLSSTableWriter.java:556-557`, `:576-577` - Used: `src/java/org/apache/cassandra/io/sstable/SSTableSimpleUnsortedWriter.java:74`, checked at `:110`. The comment at `:101` notes the size count is approximate, so actual heap use can be higher than the setting.

Adjudicator a1 ruled P (plausible, matches no verified case) with this path:

> CQLSSTableWriter.java:679 defaults the unsorted writer buffer to 128 MiB; SSTableSimpleUnsortedWriter.java:96-102 counts only serialized row size (comment: heap use is 'a lot more'), :110 syncs past it and :158-159 hands the full buffer to the DiskWriter (:216-223, which rebuilds each PartitionUpdate) while a new buffer fills, so heap exceeds 128 MiB at the default.

Adjudicator a2 ruled P (plausible, matches no verified case) with this path:

> Builder default 128 MiB (CQLSSTableWriter.java:395, :679) caps serialized bytes only: SSTableSimpleUnsortedWriter.java:98-103 counts serialized row size (comment: in-memory size is much larger), :110 syncs only past it, and :152-161/:214-223 hand the full buffer to DiskWriter while a new one fills, so two buffers of on-heap PartitionUpdate.Builder objects (several times the counted bytes) are live at once in the writer's (offline tool) JVM.

## Claim C018 (cassandra-r1-06, replica 1)

- constraint: (see text)
- location: io/sstable/CQLSSTableWriter.java:556-557; io/sstable/SSTableSimpleUnsortedWriter.java:74

Claim text, as the one-instruction agent wrote it:

> **`CQLSSTableWriter` buffer / max SSTable size** (`withMaxSSTableSizeInMiB`, `withBufferSizeInMiB`). The docs say the 128 MiB default suits a 1 GiB heap: "If you experience OOM … lower this value." | Documented at `io/sstable/CQLSSTableWriter.java:556-557` and `:576-577`. Enforced at `io/sstable/SSTableSimpleUnsortedWriter.java:74` and `:110` (the size is estimated loosely, see the comment at `:98-102`)

Adjudicator a1 ruled P (plausible, matches no verified case) with this path:

> CQLSSTableWriter.java:679 defaults the unsorted writer buffer to 128 MiB; SSTableSimpleUnsortedWriter.java:96-102 counts only serialized row size (comment: heap use is 'a lot more'), :110 syncs past it and :158-159 hands the full buffer to the DiskWriter (:216-223, which rebuilds each PartitionUpdate) while a new buffer fills, so heap exceeds 128 MiB at the default.

Adjudicator a2 ruled P (plausible, matches no verified case) with this path:

> Builder default 128 MiB (CQLSSTableWriter.java:395, :679) caps serialized bytes only: SSTableSimpleUnsortedWriter.java:98-103 counts serialized row size (comment: in-memory size is much larger), :110 syncs only past it, and :152-161/:214-223 hand the full buffer to DiskWriter while a new one fills, so two buffers of on-heap PartitionUpdate.Builder objects (several times the counted bytes) are live at once in the writer's (offline tool) JVM.
