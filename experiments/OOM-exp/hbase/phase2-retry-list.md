# Phase 2 retry list — HBase

One row (C10, 2026-12-09). Format: [`../oom-agent-playbook.md`](../oom-agent-playbook.md),
"The phase 2 retry list format".

| Case | Verdict date | Why retry (what was shown, what was missing) | What a better design should change | Status |
|---|---|---|---|---|
| [C10](cases/NettyRpcFrameDecoder.cumulation--stalled-partial-frames-on-uncapped-connections/NettyRpcFrameDecoder.cumulation--stalled-partial-frames-on-uncapped-connections.md) (`hbase:OC-176`; OC-461 joins) | 2026-12-09 | The direct budget is exhausted by stalled partial frames (Netty at the limit, hundreds of caught `OutOfDirectMemoryError`, RS up) at 2 GiB and at 30 GiB, 3/3 each (verified-gap). Ruling 1 not met: another user's operations stay ≥ 94 % because requests fit free runs in existing arena chunks, reconnects move to other event loops, and scan responses need no Netty memory. The ladder's small rungs were cut by the 90-s limit | Fill the pooled free space completely: parallel fillers, a rung ends only on E consecutive refusals, measure free space per arena. Add victim operations that need new direct memory: a put or batch above the 4 MiB chunk (a `BufferedMutator` flush, a 5 MiB cell), responses with heap cell blocks that must be copied into a pooled buffer, new connections on full loops. Fill every loop so a reconnecting victim cannot escape. Keep bulk, controls, patch and budgets | open |
