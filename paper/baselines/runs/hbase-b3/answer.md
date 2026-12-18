This tree is Apache HBase (about 6,000 files). I didn't audit every allocation. I targeted the usual OOM sources: allocations sized by a length read from the network or a file, unbounded in-memory buffering, and the code that already handles `OutOfMemoryError`. Every location below comes from code I read. I haven't reproduced any of them at runtime.

## 1. RPC server: memory reserved before the request arrives (highest risk, reachable from the network)

**Path:** client connects → sends the preamble → sends a 4-byte length → `SimpleServerRpcConnection.readAndProcess()` → `initByteBuffToReadInto(dataLength)`

- **Memory held:** `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java:378` (`bbAllocator.allocate(length)`, called from `:359`)
- The only limit is `dataLength <= maxRequestSize` (`:300`), which defaults to **256 MB** (`RpcServer.java:196`). The full buffer is allocated as soon as the length arrives, before any payload, and this happens even before authentication.
- One client can open many connections, send a length near 256 MB on each, then trickle the payload in slowly. Each connection keeps its buffer, so the heap or direct memory runs out.
- The call-queue limit doesn't help. The code itself says the check comes "a bit late… we have already read in the total request" (`ServerRpcConnection.java:578-584`).

**Netty variant:** `NettyRpcFrameDecoder.decode()` waits until the whole frame has arrived (`NettyRpcFrameDecoder.java:96-103`). That means Netty's accumulation buffer holds up to 256 MB per connection. Memory still grows with the number of connections, but only with bytes actually sent.

## 2. SASL client: allocation sized by an unchecked length from the server

**Path:** `HBaseSaslRpcClient.saslConnect()` reads an int from the server and allocates that many bytes. Nothing checks the size.

- `hbase-client/src/main/java/org/apache/hadoop/hbase/security/HBaseSaslRpcClient.java:117` (`new byte[len]`; `len` comes from `:108`)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/security/HBaseSaslRpcClient.java:137` (`new byte[inStream.readInt()]`)
- A malicious or spoofed server can make each connecting client allocate up to about 2 GB.

## 3. WAL and cell decoders: lengths read from the stream drive allocation

These run during WAL replay, region-server recovery and replication, and whenever a stream is decoded. A corrupt or crafted file or stream causes allocations of up to about 2 GB per cell.

| Location | Allocation | Notes |
|---|---|---|
| `hbase-server/.../regionserver/wal/WALCellCodec.java:301` | `new byte[keylength + vlength + tagsLength + …]` from three varints (`:291-293`) | `checkLength` at `:309` runs only **after** the allocation, and it checks the row length, not the total |
| `hbase-server/.../regionserver/wal/WALCellCodec.java:202` | `new byte[StreamUtils.readRawVarint32(in)]` | No limit |
| `hbase-server/.../regionserver/wal/SecureWALCellCodec.java:98` | `new byte[codedLength]` | Varint from the stream, no limit |
| `hbase-server/.../regionserver/wal/SecureWALCellCodec.java:118` | `new byte[length]` (key, value and tags lengths summed) | No limit |
| `hbase-common/.../codec/CellCodec.java:105` | `new byte[length]` from a 4-byte int (`readByteArray`) | No limit (the same pattern is in `CellCodecWithTags.java:109`) |
| `hbase-common/.../KeyValueUtil.java:718` | `new byte[length]` from `in.readInt()` (`:701`) | Rejects values ≤ 0 but has no upper limit |

Leads I found by search but didn't read in detail: `regionserver/wal/Compressor.java:111` and `io/TagCompressionContext.java:176`.

**Correctly bounded (for contrast):** `StoreFileListFile.java:113-117` checks against `MAX_FILE_SIZE`, and `RotateFile.java:76-80` checks against `maxFileSize` before allocating.

## 4. MapReduce reducers: whole row buffered in memory

**Path:** bulk load, Import or HFileOutputFormat job → a reducer collects every cell of one row key into a `TreeSet`. A single very wide row exhausts the reducer's memory.

- `hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/CellSortReducer.java:41-44` has **no limit**; it deep-clones every cell into the set.
- `hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/KeyValueSortReducer.java:40` has **no limit**.
- `PutSortReducer.java:72` and `TextSortReducer.java:137` are bounded by `putsortreducer.row.threshold` / `reducer.row.threshold`, but those default to **1 GB** (`:69`, `:134`). Reducers with a smaller heap can still run out of memory.

## 5. REST client: whole response body buffered

- `hbase-rest/src/main/java/org/apache/hadoop/hbase/rest/client/Client.java:710` allocates `new byte[contentLength]` for any value up to `Integer.MAX_VALUE`.
- `hbase-rest/src/main/java/org/apache/hadoop/hbase/rest/client/Client.java:714` calls `ByteStreams.toByteArray(instream)` with no limit when the content length is unknown (chunked responses).

## Already guarded
- Thrift's framed transport limits frames to 2 MB by default (`hbase-thrift/.../ThriftServer.java:484`, `Constants.java:45`).
- `ByteBufferOutputStream.java:76` limits growth to `MAX_ARRAY_SIZE`.
- `CallRunner.java:163`, `SimpleRpcServer.java:233` and `Chunk.java:113` catch `OutOfMemoryError`. That is recovery after the fact, not prevention.

**Suggested fixes, by priority:** (1) don't allocate the full RPC buffer before authentication, or use a much smaller limit before auth; (2) add upper bounds to the SASL token read and the WAL/codec length reads, and run `WALCellCodec`'s checks before allocating; (3) add a size threshold to `CellSortReducer` and `KeyValueSortReducer`.

I can dig further into areas I only skimmed if that would help: server-side scanner result buffering, the block cache and memstore sizing, or the replication queues.