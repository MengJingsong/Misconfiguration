# S08-hbase input — BL1 claim to screen (hbase; DESIGN §9 Amendment 12 (b): stage 1 only)

Kit B (BL1-b, the code-paths prompt; ruled with the holder rule).

## Claim B010 (hbase-b3-01)

- constraint: (none named)
- location: hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java:378; RpcServer.java:196; ServerRpcConnection.java:578-584

Claim text, as the analysis wrote it:

> **Path:** client connects → sends the preamble → sends a 4-byte length → `SimpleServerRpcConnection.readAndProcess()` → `initByteBuffToReadInto(dataLength)` - **Memory held:** `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java:378` (`bbAllocator.allocate(length)`, called from `:359`) - The only limit is `dataLength <= maxRequestSize` (`:300`), which defaults to **256 MB** (`RpcServer.java:196`). The full buffer is allocated as soon as the length arrives, before any payload, and this happens even before authentication. - One client can open many connections, send a length near 256 MB on each, then trickle the payload in slowly. Each connection keeps its buffer, so the heap or direct memory runs out. - The call-queue limit doesn't help. The code itself says the check comes "a bit late… we have already read in the total request" (`ServerRpcConnection.java:578-584`).

Adjudicator a1 ruled P with this evidence:

> With hbase.rpc.server.impl=SimpleRpcServer (non-default; default NettyRpcServer, RpcServerFactory.java:56) SimpleServerRpcConnection.readAndProcess allocates the full declared length up to 256 MiB (:300) before payload (:359 -> :378); trickling clients keep connections alive (idle scan only above 4000 conns, SimpleRpcServer.java:552-555), so N connections hold N x 256 MiB.

Adjudicator a2 ruled N with this evidence:

> SimpleServerRpcConnection runs only when hbase.rpc.server.impl selects SimpleRpcServer; the shipped default is NettyRpcServer (RpcServerFactory.java:56), so the path is not reached with shipped settings.

Adjudicator a3 ruled P with this evidence:

> On SimpleRpcServer (deprecated, chosen with hbase.rpc.server.impl): SimpleServerRpcConnection.java:288 -> :300 (only check: <= 256 MiB, RpcServer.java:196) -> :359/:378 the whole buffer is allocated before any payload, then :364 incRpcCount keeps the connection out of closeIdle (:117, SimpleRpcServer.java:635). Connections are uncapped, and the 1 GiB call-queue check runs only after the full read (ServerRpcConnection.java:578-584), so many trickling connections hold N x 256 MiB.
