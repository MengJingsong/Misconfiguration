I found five code paths in this HBase tree where memory can grow until the process runs out, plus two more that are capped. This was a targeted search, not a full audit of all ~6,000 files: I checked the in-memory sort reducers, the RPC length handling on both client and server, and places the code itself flags as OOM risks. I didn't reproduce any of these.

## Paths with no limit

**1. Bulk-load sort reducer keeps a whole row in memory (MapReduce reducer task)**
- **Path:** `Import` with `-Dimport.bulk.output=...` (and without `import.bulk.hasLargeResult=true`) → `job.setReducerClass(CellSortReducer.class)` at `hbase-mapreduce/.../mapreduce/Import.java:860` → `CellSortReducer.reduce()`. `HFileOutputFormat2.configureIncrementalLoad` also selects this reducer for jobs whose map output is `Cell`.
- **Memory held:** `hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/CellSortReducer.java:44`. Every cell in the row is deep-cloned into the `TreeSet` created at line 41, with no size check, before anything is written out. A very wide row means OOM.
- `Import.java:891-893` warns about exactly this and offers `-Dimport.bulk.hasLargeResult=true`, which switches to `CellReducer` (`Import.java:838`) and lets the framework do the sort instead.

**2. `KeyValueSortReducer` (deprecated): same pattern**
- **Path:** any job that still uses `KeyValueSortReducer` as its reducer.
- **Memory held:** `hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/KeyValueSortReducer.java:43` (`map.add(kv.clone())` into the `TreeSet` from line 40). There is no limit.

**3. `AsyncTable.scanAll()` stores the whole scan result on the client**
- **Path:** `AsyncTableImpl.scanAll` (`hbase-client/.../client/AsyncTableImpl.java:234`) → `RawAsyncTableImpl.scanAll`.
- **Memory held:** `hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncTableImpl.java:681`. Every `Result` is appended to the `ArrayList` created at line 676. The javadoc (`AsyncTable.java:480-481`) says a large result set "is likely to cause OOM".
- Internal caller: `RawAsyncHBaseAdmin.java:1448` loads all `hbase:meta` region rows for a table this way, so a table with a very large number of regions could make the admin client use a lot of memory.

**4. Client accepts RPC response frames of any size (Netty client)**
- **Path:** `NettyRpcConnection` sets up its pipeline with `new LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4)` at `hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcConnection.java:170`. The same setting is at `PreambleCallHandler.java:91`.
- **Memory held:** Netty's frame decoder buffers the whole frame before passing it to `NettyRpcDuplexHandler`. A huge response, or a bad server or man-in-the-middle sending a 4-byte length near 2 GB, can make the client buffer up to about 2 GB. The buffer itself lives in the shaded Netty library; line 170 is where HBase sets the limit.

**5. Client allocates an array from a length sent by the server (blocking client)**
- **Path:** connection header handling in `BlockingRpcConnection` → `int len = this.in.readInt();` (line 678).
- **Memory held:** `hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/BlockingRpcConnection.java:679` (`new byte[len]`). The length isn't checked, so a hostile or broken server can trigger an allocation of up to about 2 GB. A negative length throws `NegativeArraySizeException`.

## Paths that are capped (but the caps are large)

- **`PutSortReducer`**: `hbase-mapreduce/.../mapreduce/PutSortReducer.java:117` adds to the `TreeSet` (line 72), but it stops at `putsortreducer.row.threshold`, which defaults to 1 GiB (lines 68-69, 76). A reducer heap smaller than about 1 GiB plus overhead can still run out.
- **`TextSortReducer`** (ImportTsv bulk output): `hbase-mapreduce/.../mapreduce/TextSortReducer.java:176` adds to the set from line 137, capped by `reducer.row.threshold`, also 1 GiB by default (lines 134, 140). Same caveat.
- **Server-side RPC requests**: both servers check frame length against `hbase.ipc.max.request.size`, which defaults to 256 MB (`RpcServer.java:196`, `:294`). The checks are at `SimpleServerRpcConnection.java:300` and `NettyRpcFrameDecoder.java:82`. Many concurrent large requests are still bounded only by the call-queue size.

## Not examined
These are all plausible but I didn't trace them:
- Region server memstore and block cache sizing (`RegionServerAccounting`, `BucketCache`; `BucketCache.java:1437-1448` mentions an OOME risk in reference cleanup).
- Replication source buffering (`HConstants.java:1024`).
- Lengths read from HFile and WAL blocks.
- REST and Thrift request handling.

I can follow any of these next.