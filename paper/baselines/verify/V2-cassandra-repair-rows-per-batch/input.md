# V2 input — BL1 claim(s) to verify (cassandra)

Constraint (summary): cassandra.repair.mutation_repair_rows_per_batch (rows; CDC table with cdc_on_repair_enabled default)

## Claim C008 (cassandra-r1-05, replica 1)

- constraint: (see text)
- location: config/CassandraRelevantProperties.java:410; db/streaming/CassandraStreamReceiver.java:63

Claim text, as the one-instruction agent wrote it:

> **`-Dcassandra.repair.mutation_repair_rows_per_batch`**. Default is 100. Streamed partitions that go through the write path (CDC, MVs) are split into batches of this many rows "to avoid OOMing". | Defined at `config/CassandraRelevantProperties.java:410` and `db/streaming/CassandraStreamReceiver.java:63`. Used at `:210-212`

Adjudicator a1 ruled P (plausible, matches no verified case) with this path:

> cassandra.repair.mutation_repair_rows_per_batch (CassandraRelevantProperties.java:410, CassandraStreamReceiver.java:63) counts rows, not bytes: for a cdc=true table (allowed with cdc_enabled false; cdc_on_repair_enabled defaults true, Config.java:416, CassandraStreamReceiver.java:182,195-197) each batch of 100 rows is materialized by PartitionUpdate.fromIterator (:212,:221), so arbitrarily large rows make one batch exceed what 100 rows implies.

Adjudicator a3 ruled P (plausible, matches no verified case) with this path:

> The system property counts unfiltereds, not bytes (CassandraStreamReceiver.java:63 -> ThrottledUnfilteredIterator.java:146-148). At defaults (cdc_on_repair_enabled true, Config.java:416, plus any cdc=true table), repair streaming goes CassandraStreamReceiver.finished():243-245 -> sendThroughWritePath:212 throttle(scanner,100) -> :221 PartitionUpdate.fromIterator. This builds up to 100 legal rows of up to ~16 MiB each (about 1.6 GiB) on the heap per receiving session before CommitLog.add:304 validateSize rejects the mutation.
