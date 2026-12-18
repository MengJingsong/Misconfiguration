I found 14 places where a length or count read from a stream or file is used to size memory without an upper bound. A corrupted or malicious input can claim a length of up to about 2 GB, or an array count in the billions, and the process tries to allocate that and runs out of memory.

**How far this goes:** this is the Hadoop tree, which has over 15,000 files. I only searched for that one pattern, mostly in `hadoop-common`. I did not audit unbounded caches, queues, collections that grow over time, or off-heap and native allocation. So this list is not a complete inventory.

### Unchecked length → allocation (hadoop-common)

| # | Path (how input reaches it) | Where the memory is held |
|---|---|---|
| 1 | `WritableUtils.readCompressedByteArray` / `readCompressedString`. It reads an int length, allocates two buffers of that size, then gunzips into a `ByteArrayOutputStream` with no size limit, so a small "gzip bomb" input can inflate without limit. | `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/io/WritableUtils.java:39`, `:42`, decompressed data grows at `:46`, copied again at `:48` |
| 2 | `WritableUtils.readString` (int length, only `-1` is special-cased) | `.../io/WritableUtils.java:125` |
| 3 | `WritableUtils.readStringArray` / `readCompressedStringArray` (int count → array; each element then goes through #2 or #1) | `.../io/WritableUtils.java:168`, `:184` |
| 4 | `Text.readFields(DataInput)`. The one-argument version has no maximum, unlike the `readFields(in, maxLength)` overload at `:352`. | grows at `.../io/Text.java:384` (`ensureCapacity`), filled at `:385` |
| 5 | `BytesWritable.readFields` (int size → `setSize`, which grows by 1.5x up to `MAX_ARRAY_SIZE`) | `.../io/BytesWritable.java:187` → `Arrays.copyOf` at `:158` |
| 6 | `CompressedWritable.readFields` (raw int size) | `.../io/CompressedWritable.java:50`. Inflating it later at `:61` has no output cap. |
| 7 | `ObjectWritable.readObject`, array branch (int count; each element is read recursively) | `.../io/ObjectWritable.java:298` |
| 8 | `WritableRpcEngine.Invocation.readFields`. This is reachable from the network on the Writable RPC path. It reads an int parameter count, allocates two arrays, then calls #7 for each parameter. | `.../ipc/WritableRpcEngine.java:156`, `:157` |
| 9 | `ArrayWritable.readFields` | `.../io/ArrayWritable.java:95` |
| 10 | `TwoDArrayWritable.readFields` (both dimensions come from the stream) | `.../io/TwoDArrayWritable.java:63`, `:65` |
| 11 | `SequenceFile.Reader.readBuffer` (block-compressed files; VInt length → `DataOutputBuffer`) | `.../io/SequenceFile.java:2281` |
| 12 | TFile `Utils.readString` (VInt length) | `.../io/file/tfile/Utils.java:279` |
| 13 | Bloom filter `Key.readFields` | `.../util/bloom/Key.java:166` |
| 14 | `JavaKeyStoreProvider.KeyMetadata.readObject` (Java deserialization of keystore contents) | `.../crypto/key/JavaKeyStoreProvider.java:702` |

All `.../` paths are under `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/`.

The search also flagged three spots elsewhere, which I haven't opened:
- `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSImageSerialization.java:463`: a short length, so at most 32 KB. Low risk.
- `hadoop-tools/hadoop-archives/src/main/java/org/apache/hadoop/tools/HadoopArchives.java:201`: an int count → `String[]`.
- `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/io/MapWritable.java:175` and `.../io/SortedMapWritable.java:163`: an int entry count drives a read loop that inserts into a map. This only fails if the stream really contains that many entries, so it's weaker than the others.

### Paths that already have a guard (for comparison)
- **IPC server frame length:** checked against `ipc.maximum.data.length` (`.../ipc/Server.java:2452`). Large responses are logged and the buffer is shrunk (`:3557`, `:3576`). Note that a Writable-RPC body that passes this frame check is still parsed by #7 and #8 above.
- **HDFS data packets:** `PacketReceiver` checks against `MAX_PACKET_SIZE` (`hadoop-hdfs-project/hadoop-hdfs-client/.../protocol/datatransfer/PacketReceiver.java:166`).
- **Edit log ops:** checked against `maxOpSize` (`hadoop-hdfs-project/hadoop-hdfs/.../server/namenode/FSEditLogOp.java:5248`).
- **QJM logger queue:** pending bytes are capped (`.../hdfs/qjournal/client/IPCLoggerChannel.java:134`).
- **OIV FileDistributionCalculator:** interval count capped at `MAX_INTERVALS` (`.../tools/offlineImageViewer/FileDistributionCalculator.java:90`).
- **DataXceiverServer:** catches `OutOfMemoryError` when there are too many transfers, backs off and keeps running (`.../server/datanode/DataXceiverServer.java:266`). This handles the symptom; it doesn't prevent the memory growth.

The usual fix for #1–#14 is the one Text already offers: an overload that takes a maximum length (`Text.readFields(in, maxLength)`, `WritableUtils.readStringSafely`). Callers that read untrusted input, such as RPC, user-supplied files and keystores, should use the bounded version. The compressed readers (#1 and #6) also need a cap on decompressed size.

If it would help, I can extend the search to YARN, MapReduce shuffle or the cloud connectors, or look specifically for unbounded caches and queues.