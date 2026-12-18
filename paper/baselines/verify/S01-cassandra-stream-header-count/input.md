# S01-cassandra input — BL1 claim to screen (cassandra; DESIGN §9 Amendment 12 (b): stage 1 only)

Kit B (BL1-b, the code-paths prompt; ruled with the holder rule).

## Claim B022 (cassandra-b1-02)

- constraint: (none named)
- location: src/java/org/apache/cassandra/db/streaming/CassandraStreamHeader.java:209

Claim text, as the analysis wrote it:

> - Memory held at: `src/java/org/apache/cassandra/db/streaming/CassandraStreamHeader.java:209` — `new ArrayList<>(count)` where `count = in.readInt()` (line 208)

Adjudicator a1 ruled P with this evidence:

> Forged peer opens a follower stream session (StreamResultFuture.createFollower, streaming/StreamResultFuture.java:111) and sends a stream message: IncomingStreamMessage.deserialize (streaming/messages/IncomingStreamMessage.java:50) -> CassandraIncomingFile.read (db/streaming/CassandraIncomingFile.java:70) -> CassandraStreamHeader deserialize count = readInt (:208) -> new ArrayList<>(count) (:209), no bound before allocation.

Adjudicator a2 ruled P with this evidence:

> Stream message from a peer -> CassandraStreamHeader.deserialize (CassandraStreamHeader.java:208) count = in.readInt() -> :209 new ArrayList<>(count) before any entry is read; a declared count up to 2^31-1 allocates an Object[] of up to 8 GiB with no check against the bytes present.
