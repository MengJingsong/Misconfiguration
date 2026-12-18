I found 10 places where an attacker-controlled length decides how much memory gets allocated, plus one decompression bomb. All of them are in `hadoop-common`, which is the shared library under most of the stack. This is not a full OOM audit of the tree: I searched for one pattern (a length read from the input, then a buffer of that size allocated) in `hadoop-common` only.

**What makes these dangerous:** the buffer is allocated *before* any data is read. A 4-byte length field of `0x7FFFFFFF` makes the JVM try to reserve about 2 GB at once, even if the stream ends right after. For `String[]`/`Object[]` arrays, the reference array alone is 8–16 GB.

### No size limit

| # | Path (how input arrives) | Where memory is held |
|---|---|---|
| 1 | **RPC client, SASL-wrapped connections.** `SaslRpcClient` input stream → `read()` → `readNextRpcPacket()`. The length comes straight off the socket with no cap; this is the only network-facing one. | `hadoop-common/.../security/SaslRpcClient.java:600` (`new byte[rpcLen]`) |
| 2 | Any `CompressedWritable` subclass → `readFields()` | `hadoop-common/.../io/CompressedWritable.java:50` |
| 3 | `WritableUtils.readCompressedByteArray()` / `readCompressedString()`. The input buffer has no limit (line 39) **and** the gzip output grows without limit, so a small payload can expand to any size (decompression bomb). | `hadoop-common/.../io/WritableUtils.java:39`, `:42`, growth at `:46` (`bos.write`), copied again at `:48` |
| 4 | `WritableUtils.readString()`, used by `Configuration`, RPC exception decoding (`Client.java:1929-1930`), etc. | `hadoop-common/.../io/WritableUtils.java:125` |
| 5 | `WritableUtils.readStringArray()` (the array itself, then #4 for each entry) | `hadoop-common/.../io/WritableUtils.java:168` |
| 6 | `WritableUtils.readCompressedStringArray()` (the array, then #3 for each entry) | `hadoop-common/.../io/WritableUtils.java:184` |
| 7 | `Text.readFields(DataInput)`, the overload without a max length. Text is the most common key/value type in SequenceFiles and MapReduce. | `hadoop-common/.../io/Text.java:348` → `ensureCapacity` at `Text.java:384` |
| 8 | `ObjectWritable.readObject()` with an array type: an array of any component type, sized by the stream | `hadoop-common/.../io/ObjectWritable.java:298` |
| 9 | Bloom filter `Key.readFields()` | `hadoop-common/.../util/bloom/Key.java:166` |
| 10 | `JavaKeyStoreProvider` key metadata `readObject()` (Java deserialization of the keystore) | `hadoop-common/.../crypto/key/JavaKeyStoreProvider.java:702` |
| 11 | `Credentials.readFields()`: the secret-key count (`:425`) and the length of each value, neither capped. This is used when reading token files and delegation tokens. | `hadoop-common/.../security/Credentials.java:439` (held in `secretKeysMap`, `:441`) |

### Limited by default config

- **RPC server, `Server.Connection.readAndProcess()`:** `Server.java:2544` allocates `dataLength` bytes, but `checkDataLength()` (`:2446-2458`) checks it first against `ipc.maximum.data.length` (default 128 MB, `CommonConfigurationKeys.java:85`). Many open connections each holding up to 128 MB can still exhaust the heap.
- **RPC client, `Client.IpcStreams.readResponse()`:** `Client.java:1941` is checked against `ipc.maximum.response.length` (default 128 MB). The check only runs when the value is > 0, so setting it to 0 removes the limit.

### What's most exposed
- **#1** is the only one reached directly from the network. It runs after SASL negotiation, so it takes a malicious or compromised server, but the length check that exists for unwrapped responses (`Client.java:1937`) is missing here.
- **#3, #4, #7 and #11** run on files and tokens that users supply (SequenceFiles, credential files, job configs), so a crafted file can OOM a NameNode, ResourceManager or task JVM that reads it.

### Not covered
- Other OOM causes, such as unbounded queues, caches without eviction, listing whole directories into memory, or large `ByteBuffer.allocateDirect`. A grep can't find these reliably.
- HDFS, YARN, MapReduce, the cloud connectors (`hadoop-cos`, `hadoop-huaweicloud` and others), and native/C++ code.
- I haven't run anything to confirm these; the findings come from reading the code.

The usual fix is to check the length against a limit before allocating, as `RawPathHandle.java:107` (`len > MAX_SIZE`) and `Text.readFields(in, maxLength)` already do. For #3, also cap the decompressed size inside the loop. I can extend the search to HDFS/YARN or to the queue and cache patterns next.