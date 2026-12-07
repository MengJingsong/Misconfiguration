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
| [`hbase.client.max.submit.heapsize` (capacity-set `SimpleRequestController.java:323`; check `SubmittedSizeChecker.canTakeOperation`, `:328`)](cases/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous.md) | A | 11 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.max.submit.heapsize` (`SubmittedSizeChecker.canTakeOperation`, `SimpleRequestController.java:328`)](cases/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous.md) | A | 12 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.max.perrequest.heapsize` (capacity-set `SimpleRequestController.java:499`; check `RequestHeapSizeChecker.canTakeOperation`, `:514`)](cases/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous.md) | A | 13 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.client.write.queueSize` (capacity-set `BlockingRpcConnection.java:147`; check `CallSender.sendCall`, `:153`)](cases/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md) | A | 14 | A | negative | waiting (no HBase stage-4 environment) | — |
| [space-quota `sizeLimit` (capacity-set `SpaceQuotaSnapshot.java:134`; check `TableQuotaSnapshotStore.getTargetState`, `TableQuotaSnapshotStore.java:105`)](cases/sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md) | A | 15 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`SaslChallengeDecoder.MAX_CHALLENGE_SIZE` (capacity-set `SaslChallengeDecoder.java:36`; check `tryDecodeChallenge`, `:48`)](cases/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md) | A | 16 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`FSReplicationPeerStorage.MAX_FILE_SIZE` (capacity-set `RotateFile.java:66`; check `RotateFile.write`, `:163`)](cases/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.md) | A | 17 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`FSReplicationPeerStorage.MAX_FILE_SIZE` (`RotateFile.read`, `RotateFile.java:76`)](cases/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous.md) | A | 18 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`FSReplicationPeerStorage.MAX_FILE_SIZE` (`RotateFile.write`, `RotateFile.java:163`)](cases/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous.md) | A | 19 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.server.allocator.max.buffer.count` (capacity-set `ByteBuffAllocator.java:211`; check `ByteBuffAllocator.getBuffer`, `:386`)](cases/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous.md) | A | 20 | A | positive | waiting (no HBase stage-4 environment) | — |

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
| `hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous.md` | `34d9befd8ea4332714c2e8c36b2ee11ce6c984cd6e2044ea5c4c98b87d4e3a00` | 2026-12-07 |
| `hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous.md` | `5be817e5e0669390ffdd5d872f44680256c59e79de806ebaeec888291dddbdc4` | 2026-12-07 |
| `hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous.md` | `d6ed38e826ee1069bf20887344674f461f9a33d899a9a17f0b6c6898a82abaee` | 2026-12-07 |
| `hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md` | `3bbc2feec74bf06e0cb8277afc3fdb15b8e9afdee6dfcb8605e06edd25f5ddac` | 2026-12-07 |
| `sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md` | `ef8239ec71559cddf853dcd000e7ca2854574956fd77a649ab108f8e31e6e71a` | 2026-12-07 |
| `MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md` | `e1d45b243b809feae1d75dfa2eae9ce3eb9a3bdc83d2b04daa13decaf4749e53` | 2026-12-07 |
| `FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.md` | `731175c5d4297042bade83a09c04f2eff374af1d7c136a289bf00fd3137e715e` | 2026-12-07 |
| `FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous.md` | `da51ce0cc35b2c53a2d6659aa2005cd76ebfaf8b6d6631b2c5ba3c0d9f77269f` | 2026-12-07 |
| `FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous.md` | `46344d9be306404b17de9a5eb723f8a768f4ef96ec1bb4a3b3cd160b82641e42` | 2026-12-07 |
| `hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous.md` | `0abd9f4b522ad8b7fce99f9cf508fe3a8aeff6c75ea42ba2c98bd27e2f749e6a` | 2026-12-07 |
