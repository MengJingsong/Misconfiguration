# Capacity-Enforcement Cases (HBase, Jingsong's share) — Master Index

Case files written from Jingsong's band A/B/C queue ([`queue.csv`](queue.csv)), one fresh autonomous agent per unit
([`../../PROCEDURE.md`](../../PROCEDURE.md)), with the HBase [`../playbook-autonomous.md`](../playbook-autonomous.md) and
[`../_TEMPLATE-autonomous.md`](../_TEMPLATE-autonomous.md). Format as the Hadoop index; outcome classes per
[`../../../stage4-runtime-verification/README.md`](../../../stage4-runtime-verification/README.md#outcome-class).

**Source:** apache/hbase @ tag `rel/2.6.7` (commit `a1fad67`)

## 1. Master Index

| Constraint (→ case file) | Agent | Queue order | Band | Estimate | Stage 4 | Outcome class |
|---|---|---|---|---|---|---|
| [`hbase.client.write.buffer` (capacity-set `AsyncBufferedMutatorImpl.java:90`; check `AsyncBufferedMutatorImpl.mutate`, `:207`)](cases/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.md) | A | 1 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.write.buffer` (`AsyncBufferedMutatorImpl.mutate`, `AsyncBufferedMutatorImpl.java:207`)](cases/hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md) | A | 2 | A | negative | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.scanner.max.result.size` (capacity-set `AsyncTableResultScanner.java:68`; check `onNext`, `:106`)](cases/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md) | A | 3 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.write.buffer` (capacity-set `BufferedMutatorImpl.java:114`; check `BufferedMutatorImpl.doFlush`, `:292`)](cases/hbase.client.write.buffer-doFlush-writeBufferSize--autonomous.md) | A | 4 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.write.buffer` (`BufferedMutatorImpl.doFlush`, `BufferedMutatorImpl.java:292`)](cases/hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous.md) | A | 5 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.scanner.max.result.size` (capacity-set `ClientAsyncPrefetchScanner.java:88`; check `prefetchCondition`, `:159`)](cases/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md) | A | 6 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`perRegionServerBufferQueueSize` (`HTableMultiplexer.put` → `LinkedBlockingQueue.offer`, `HTableMultiplexer.java:196`)](cases/perRegionServerBufferQueueSize-put-capacity--autonomous.md) | A | 7 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`perRegionServerBufferQueueSize` (capacity-set `HTableMultiplexer$FlushWorker`, `HTableMultiplexer.java:425`)](cases/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous.md) | A | 8 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`Scan.maxResultSize` (capacity-set `Scan.setMaxResultSize`, `Scan.java:708`; check `ScannerContext.checkSizeLimit`)](cases/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md) | A | 9 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.max.submit.heapsize` (verdict `RowChecker.canTakeOperation()`, `SimpleRequestController.java:173`; check `SubmittedSizeChecker.canTakeOperation`, `:328`)](cases/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous.md) | A | 10 | A | positive | waiting (no HBase stage-4 environment) | — |

## 2. Autonomous files — sha256 at filing

| File | sha256 | Filed |
|---|---|---|
| `hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md` | `d26e73e0e77dac8cb156b83f1156a75aa0b77fb540789570c2680eac2a4ee6d3` | 2026-12-07 |
| `hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.md` | `ca072d9ae910e643f59dac75563b9f2c4f4e9a6ef59e36514c307d82156a5232` | 2026-12-07 |
| `hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md` | `d3fdac6c17d5a9062017d84cbba98fcc19f7820f65afdda8ef83cddb7f02f872` | 2026-12-07 |
| `hbase.client.write.buffer-doFlush-writeBufferSize--autonomous.md` | `cfe93fcd6f3340620767bf760b8a19d0cd9c694434d1a2cb83d8040e469e787e` | 2026-12-07 |
| `hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous.md` | `5fb940aa812946a69dd72c9229a1f9ae31692bdba12f05ac7a71f836ddd6083c` | 2026-12-07 |
| `hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md` | `9fca999d2f8bb95d39c762deeea1753d6ebfc9de9c28141c8fe24ba9d778f642` | 2026-12-07 |
| `perRegionServerBufferQueueSize-put-capacity--autonomous.md` | `c8ed41999a13b9ea730cb7bc22dc6cefebda87b7dcc9621403722b752d6cca8f` | 2026-12-07 |
| `perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous.md` | `f84ece56a0e22bda9d2c855ae6106a3fa42bf77dbb9db73d0ccf5ccfbc25984d` | 2026-12-07 |
| `Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md` | `2fd7419bb8822efbf4412a5d0892d37cf8fa103b77b0d72c5dc2d1e2bb7c6791` | 2026-12-07 |
| `hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous.md` | `63de84e40881ef1ac07741eef6d8a1bbeb91531137acae3a4ee4a277b93add61` | 2026-12-07 |
