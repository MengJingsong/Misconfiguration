I found 9 places where memory can grow without a safe limit: 6 in the RPC layer and 3 in MapReduce. This is HBase, about 6,000 files, and I searched for specific patterns rather than reading everything. I looked at buffers sized from a length read off the network, frame decoders with no real limit, and in-memory sorts. Treat the list as a strong starting point, not a complete audit. I haven't run anything to confirm these.

## Server side: a remote client can trigger these

**1. Netty server, SASL handshake before login (most serious)**
- **Path:** client connects → sends the 6-byte preamble → `NettyRpcServerPreambleHandler.channelRead0` adds a frame decoder for the SASL token whose maximum is `Integer.MAX_VALUE` → `NettyHBaseSaslRpcServerHandler.channelRead0`.
- **Where memory is held:**
  - `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerPreambleHandler.java:84`: Netty's internal buffer keeps up to about 2 GB per connection while it waits for the frame to complete.
  - `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyHBaseSaslRpcServerHandler.java:58`: then copies it all again into `byte[] saslToken`.
- This happens before authentication, and `hbase.ipc.max.request.size` (default 256 MB) is never checked. The older non-Netty server does check it, in `SimpleServerRpcConnection.java:300`. A few connections each sending a large length header can exhaust the heap.

**2. Netty server, the "request too big" path**
- **Path:** `NettyRpcFrameDecoder.decode` sees a frame larger than the limit → `handleTooBigRequest` → reads `headerSize` as a number supplied by the client.
- **Where memory is held:** `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java:118-121`. If `in.readableBytes() < headerSize`, it resets and returns, so incoming bytes keep piling up in the buffer until `headerSize` bytes arrive (up to 2 GB). The code that's supposed to reject oversized requests can itself be used to fill memory.

**3. Netty server, encrypted traffic after login**
- **Path:** SASL finishes with an encryption setting other than plain `auth` → `NettyHBaseSaslRpcServerHandler` adds another `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, …)` → `SaslUnwrapHandler`.
- **Where memory is held:** `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyHBaseSaslRpcServerHandler.java:73`. The encrypted outer frame has no 256 MB limit. The limit only applies later, to the decrypted data. This needs an authenticated client.

**4. Non-Netty server, decrypted request length**
- **Path:** `SimpleServerRpcConnection.readAndProcess` → `saslReadAndProcess` (when encryption is on) → `processUnwrappedData`.
- **Where memory is held:** `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java:186`, `ByteBuffer.allocate(unwrappedDataLength)`. The length comes from the client (line 179) and is allocated before any data arrives, with no limit check and no check for negative values. This needs an authenticated client.

## Client side: a malicious or compromised server can trigger these

**5. Response frames:** `hbase-client/.../ipc/NettyRpcConnection.java:170` and `PreambleCallHandler.java:91` both use `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4)`, so Netty buffers up to 2 GB per response.

**6. Buffers sized from a length the server sends, with no limit:**
- `hbase-client/.../ipc/RpcConnection.java:388`: `new byte[cellBlockMeta.getLength()]`
- `hbase-client/.../ipc/BlockingRpcConnection.java:679`: connection header response, `new byte[in.readInt()]`
- `hbase-client/.../security/HBaseSaslRpcClient.java:117` and `:137`: SASL challenge in the non-Netty client. The Netty client limits this to 1 MB in `SaslChallengeDecoder.java:36`; this path has no limit.
- `hbase-client/.../security/HBaseSaslRpcClient.java:238`: AES-encrypted packet, `new byte[rpcLen]`
- `hbase-client/.../security/NettyHBaseRpcConnectionHeaderHandler.java:57`

## MapReduce jobs: large rows fill the reducer's memory

**7. `CellSortReducer`**
- **Path:** `Import` writing HFiles for bulk load (`Import.java:860`), or `HFileOutputFormat2.configureIncrementalLoad` → `CellSortReducer.reduce`.
- **Where memory is held:** `hbase-mapreduce/.../mapreduce/CellSortReducer.java:41-44`. Every cell in a row is copied into a `TreeSet` with no size limit, so a row with many cells or versions will run the reducer out of memory. `Import.java:891` admits this and suggests `-Dimport.bulk.hasLargeResult=true` as the workaround.

**8. `PutCombiner`**
- **Where memory is held:** `hbase-mapreduce/.../mapreduce/PutCombiner.java:50-72`. The default limit is 1 GB (`putcombiner.row.threshold`), which is larger than many task heaps. There's also an accounting bug: when a column family is new to the combined `Put`, its cells are added at line 72 without being counted in `curSize`. A row with many different families can therefore grow past the limit.

**9. `TextSortReducer`** (`hbase-mapreduce/.../mapreduce/TextSortReducer.java:140-177`) and **`PutSortReducer`** use the same in-memory sort. They do flush at a size limit, so they're only a risk if that limit is set close to the heap size.

## Not checked
The Thrift non-blocking servers in `hbase-thrift/.../ThriftServer.java:577-620` never set `maxReadBufferBytes`. Whether that matters depends on the Thrift library's default frame-size limit, and I didn't confirm which version is bundled.

## Suggested fixes, in priority order
1. Use `rpcServer.maxRequestSize` (or a small fixed limit for SASL tokens) instead of `Integer.MAX_VALUE` in the three Netty server decoders (items 1 and 3).
2. In `handleTooBigRequest`, reject a `headerSize` above a small limit (item 2).
3. Check `unwrappedDataLength` against `maxRequestSize` and reject negative values (item 4).