I found 9 code paths in this Apache Cassandra tree where a length or count taken straight from network or disk input sizes a memory allocation with no upper limit. This was a search for known OOM patterns plus a read of each hit, not a full audit of the ~6,600-file tree. I didn't build or run anything to reproduce these.

## 1. Unchecked allocations (most likely to cause OOM)

**A. Streaming decompression: a peer chooses both buffer sizes**
`StreamCompressionSerializer.deserialize` reads `compressedLength` and `uncompressedLength` as raw ints (`streaming/async/StreamCompressionSerializer.java:78-79`) and allocates both without checking them. Streaming traffic is not covered by the internode message-size limit.
- Path: stream session → `StreamCompressionSerializer.deserialize`
- Memory held at:
  - `src/java/org/apache/cassandra/streaming/async/StreamCompressionSerializer.java:93` — off-heap `directBuffer(compressedLength)`
  - `…StreamCompressionSerializer.java:101` — on-heap `new byte[compressedLength]`
  - `…StreamCompressionSerializer.java:106` — off-heap `directBuffer(uncompressedLength)`, up to about 2 GB per block

**B. Stream header section count**
- Path: stream init → `CassandraStreamHeader.deserialize`
- Memory held at: `src/java/org/apache/cassandra/db/streaming/CassandraStreamHeader.java:209` — `new ArrayList<>(count)` where `count = in.readInt()` (line 208)

**C. Batchlog replay and remote batches**
- Path: `Batch.serializer.deserialize` → `readEncodedMutations` / `decodeMutations`
- Memory held at:
  - `src/java/org/apache/cassandra/batchlog/Batch.java:155` and `:166` — `new ArrayList<>(count)` from an unchecked vint
  - each element read via `ByteBufferUtil.readWithVIntLength` (see F)

**D. Forwarded mutations (cross-DC write forwarding)**
- Path: `Message` param `FORWARD_TO` → `ForwardingInfo.serializer.deserialize`
- Memory held at: `src/java/org/apache/cassandra/net/ForwardingInfo.java:103` (`new long[count]`) and `:104` (`new ArrayList<>(count)`)

Internode messages are size-checked at `net/Message.java:817`, but that limit doesn't help C or D. The arrays are sized from `count` before any element is read, so a message of a few bytes can claim a count of about 2³¹ and force multi-GB allocations.

**E. Generic "read with length" helpers (they allocate whatever length the stream claims)**
- `src/java/org/apache/cassandra/utils/ByteBufferUtil.java:449` — `read(in, length)`: `new byte[length]`, reached from `readWithLength` (371) and `readWithVIntLength` (382)
- `src/java/org/apache/cassandra/utils/ByteBufferUtil.java:457` — `readBytes`, reached from `readBytesWithLength` (462)
- `src/java/org/apache/cassandra/utils/ByteArrayUtil.java:248` — `readWithLength`: `new byte[in.readInt()]`, with no negative-length check either
- `src/java/org/apache/cassandra/utils/ByteArrayUtil.java:266` — `readWithVIntLength`

**F. `AbstractType.readBuffer(DataInputPlus)` with no size limit**
- `src/java/org/apache/cassandra/db/marshal/AbstractType.java:569` calls `readBuffer(in, Integer.MAX_VALUE)`, which turns off the `max_value_size` check at line 594. The allocation itself happens in `accessor.read(in, l)` at line 599.
- Any caller using the one-argument overload, instead of passing `DatabaseDescriptor.getMaxValueSize()`, can be made to allocate about 2 GB per value by a corrupt SSTable or a malicious peer.

## 2. Bounded, but can still add up

- **`SEPExecutor` task queue is unbounded:** `src/java/org/apache/cassandra/concurrent/SEPExecutor.java:68` (`ConcurrentLinkedQueue`), appended at `:123`. Under sustained overload, queued tasks and their payloads build up on the heap. The only protection is upstream: inbound byte reservations (`net/InboundMessageHandlers`) and native-transport in-flight byte limits. Raising those limits, or code that submits tasks without going through them, can lead to OOM.
- **Compaction-family executors with an `Integer.MAX_VALUE` queue size:** `src/java/org/apache/cassandra/db/compaction/CompactionManager.java:2024, 2113, 2127, 2135, 2158`. Each queued task is small, but they can pile up indefinitely.
- **Failed-deletion retry queue:** `src/java/org/apache/cassandra/db/lifecycle/LogTransaction.java:128`. It grows without limit if deletions keep failing.
- **Hints:** `src/java/org/apache/cassandra/hints/HintsDescriptor.java:455` allocates `new byte[paramsLength]` from an int read off disk. A CRC is checked over the length first (line 453), so this only triggers on a crafted file or a CRC collision.

## 3. Checked and found safe

- **Native protocol (client) decoders are bounded.** Counts are unsigned shorts (≤65535): `transport/CBUtil.java:226, 588`, `transport/messages/BatchMessage.java:60`, `transport/DataType.java:116, 126`. Long values are checked against `readableBytes()` (`CBUtil.java:457, 666`), and the frame size caps the rest.
- **Commit log header** is bounded by a 16-bit length: `db/commitlog/CommitLogDescriptor.java:162-166`.
- **Existing OOM handling:** `utils/JVMStabilityInspector.java:108-131`, `cache/SerializingCache.java:102`, `utils/memory/BufferPool.java:462`, `utils/obs/OffHeapBitSet.java:50`, and the `-XX:OnOutOfMemoryError` startup warning in `service/StartupChecks.java:376`.

## What I didn't cover

I haven't checked these:
- Workload-driven heap growth: large partitions or wide rows built in memory during reads, read repair, SAI/SASI and vector index builds (`index/sai/memory/*`), memtable sizing, and Paxos state.
- Every caller of the helpers in E and F. Each caller is only as safe as its input, so the next step is to search for callers of the one-argument `readBuffer(` and of `ByteBufferUtil.readWithLength`/`readWithVIntLength`.

For a fix, the pattern already used at `AbstractType.java:594` works for every item in section 1: check the decoded length or count against a configured maximum, or against the bytes actually remaining, before allocating.