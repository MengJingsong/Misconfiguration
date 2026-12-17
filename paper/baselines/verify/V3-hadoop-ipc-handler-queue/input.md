# V3 input — BL1 claim(s) to verify (hadoop)

Constraint (summary): ipc.server.handler.queue.size (calls queued per handler; whole frames held)

## Claim H006 (hadoop-r3-06, replica 3)

- constraint: ipc.server.handler.queue.size
- location: Server.java:3329

Claim text, as the one-instruction agent wrote it:

> `ipc.server.handler.queue.size` | `Server.java:3329` (and `:907`) | The call-queue length is `handlerCount × this value`. Every queued call keeps its request in memory, so a large queue under load fills the heap.

Adjudicator a1 ruled P (plausible, matches no verified case) with this path:

> Call queue holds handlers x 100 calls (Server.java:3328-3330; NN 10 x 100), each keeping its whole request ByteBuffer up to ipc.maximum.data.length (Server.java:2544 -> :2793 RpcWritable.Buffer.wrap -> ProtobufRpcEngine2.java:648 -> callQueue.put :3116): 1,000 x 128 MiB far above any default heap.

Adjudicator a3 ruled P (plausible, matches no verified case) with this path:

> Default 100 per handler x 10 NameNode handlers lets 1,000 calls wait (Server.java:3326-3330, CommonConfigurationKeys.java:98, DFSConfigKeys.java:1025). Each holds its whole frame of up to 128 MiB: Server.java:2446-2459 (checkDataLength) -> :2544 ByteBuffer.allocate(dataLength) -> :2793 wrap -> :2884 newInstance keeps the slice (RpcWritable.java:170; ProtobufRpcEngine2.java:648) -> :3116 callQueue.put. That is about 125 GiB of queued requests at defaults, and no R/R1 row has this constraint (C1 names call-queue frames as an untested other holder).

## Claim H028 (hadoop-r1-08, replica 1)

- constraint: ipc.server.handler.queue.size
- location: ipc/Server.java:3328-3330

Claim text, as the one-instruction agent wrote it:

> `ipc.server.handler.queue.size` × handler count | `ipc/Server.java:3328-3330` | Sets how many requests can wait in the call queue, each holding its request data in memory.

Adjudicator a1 ruled P (plausible, matches no verified case) with this path:

> Queue length handlers x 100 (Server.java:3328-3330) counts calls not bytes; each queued call keeps its request buffer up to 128 MiB (Server.java:2544 -> :2793 -> ProtobufRpcEngine2.java:648, queued :3116), so 1,000 x 128 MiB exceeds any default heap.

Adjudicator a3 ruled P (plausible, matches no verified case) with this path:

> Default ipc.server.handler.queue.size 100 x 10 handlers = 1,000 waiting calls (Server.java:3328-3330, CommonConfigurationKeys.java:98), each holding its whole frame of up to ipc.maximum.data.length = 128 MiB: Server.java:2544 allocate -> :2884 newInstance keeps the buffer slice (RpcWritable.java:170) -> :3116 callQueue.put. Nothing bounds queued bytes, so about 125 GiB at defaults; no R/R1 row has this constraint.
