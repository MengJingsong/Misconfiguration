# E1 desk check — HBase B3 (`CellBlockBuilder.decompress` × client-named compressor)

S = `~/hbase-2.6.7/hbase-server/.../ipc/`; CF = the case .md.

## 1. Knobs a reviewer would retune
| Knob | Default | Range / doc | Charges | Where checked vs. the OOM allocation |
|---|---|---|---|---|
| `hbase.ipc.max.request.size` | 268,435,456 (S/RpcServer.java:181,196,294) | Java-only; no `hbase-default.xml` entry, no validation (`conf.getInt`) | **wire frame length (compressed)** | `NettyRpcFrameDecoder.java:78`, before the frame is emitted; decompression happens later on the same event loop |
| `hbase.ipc.server.max.callqueue.size` | 1,073,741,824 (RpcServer.java:153,285-286) | Java-only, no validation | **compressed `buf.limit()`** + current queue bytes | compared at `ServerRpcConnection.java:537,581-591`, **before** `decompress` (:618-624); charged only at `CallRunner.java:69`, after dispatch — never for a bomb (it fails before dispatch) |
| `hbase.server.keyvalue.maxsize` | 10,485,760 (`hbase-default.xml:591`) | doc: "≤0 disables" | per-cell serialized size of a Mutation | `RSRpcServices.java:967-974`, on the handler; `GetServerInfo` never reaches it; for mutations it runs after decompression anyway |
| `…decompression.buffersize.multiplier` | 3 (`hbase-client/.../CellBlockBuilder.java:73-74`) | undocumented | sizes the first buffer only | `:281`; lowering to 1 makes the last step c10+MAX ≈ 3.99 GiB (worse) |

The only bound on the holder is `MAX_ARRAY_SIZE` per buffer (`ByteBufferOutputStream.java:39,96-98`); decompression has no output limit (`CellBlockBuilder.java:296-301`). Not a capacity limit but retunable: `hbase.netty.worker.count` (0 → 2×CPUs = 80 loops; `NettyEventLoopGroupConfig.java:41-42,64-69`, undocumented) bounds concurrent inflations.

## 2. Tightened values
`hbase.ipc.max.request.size` = 26,843,545 (25.6 MiB); `hbase.ipc.server.max.callqueue.size` = 107,374,182 (102.4 MiB). No documented minimum exists. Set both explicitly (the request default is a constant, not derived from the configured queue size). Ordinary clients still work: `hbase.client.write.buffer` = 2 MiB (`hbase-default.xml:497-498`) and cells ≤ 10 MiB fit under 25.6 MiB. Normal-workload control = the existing C-def arm (32×4 compressed 2.09 MB valid-KeyValue calls) plus VictimProbe; expect `OK`, possibly a few `CallQueueTooBigException` "Call queue is full" in the burst (128 × 2.09 MB = 267 MB > 102 MiB if many queue at once; C-def already saw 0–3 length rejections per run, CF:648).

## 3. Prediction (default heap 30.0 GiB, 32×4 bombs, unchanged trigger)
Frame 2,088,311 B < 26.8 MB → passes `:78`. Queue check: 2,088,311 + queueSize (≤ 612 B measured, CF:645-647) < 107 MB → passes. Then the identical code runs: per loop up to c8+MAX = 3.49 GiB; 32 loops ≫ 28.4 GiB old gen (measured 32 buffers = 28.4 GiB, 99.8 % of heap, CF:645). K charged: 0 (bomb never dispatched). **OOM expected 3/3, same trigger, no change.** It even holds at 1/100 (2.68 MB). Only a cap < 2.09 MB stops this frame, and that rejects ordinary 2 MiB write-buffer flushes and 10 MiB cells the server itself allows; the attacker would then use more, smaller frames (U scales ≈ 1,029× C; 80 loops available). Honest caveat: lowering `hbase.netty.worker.count` to ≤ 4 would plausibly prevent the default-heap OOM (S2-k4 survived with 4 concurrent inflations, CF:650), at a throughput cost; it does not help heaps ≤ 5 GiB, where one request kills (CF:641-643).

## 4. Harness reuse
Reusable; `run.sh` has no hook for site properties. Add two properties to the hbase-site edit in `harness/run.sh:30-36` (a `SITE=` spec variable); `run.sh:76` already records both keys in `conf-resolved.txt`. Arms: T-def-tight ×3, C-def-tight ×3. Confirmed default-heap runs: pc82 (40 CPUs, 125 GiB, JDK 1.8.0_514, CMS), 2026-12-09; T-def-1/2/3 took 9.8 / 4.9 / 3.0 min wall (exits +245 s incl. 82 s dump, +138 s, +26.7 s; `logs/batch.log:38-45`). Budget ≈ 6 runs × 5 min ≈ 30–40 min.

## 5. Risks
- Time-to-OOM varies 27–245 s (GC thrash, GCLocker); use the 600 s timeout.
- C-def-tight queue rejections could be read as "tightening hurts normal ops"; report counts, not a verdict.
- Reviewer may call the worker-count knob "the limit"; pre-empt with the k-boundary data (k=8 fails).

## 6. Verdict: **KEEP — strong (bypass exemplar)**
Both byte limits charge the compressed wire size and are compared before decompression, so no value that admits ordinary traffic stops a 2.09 MB frame that inflates to 3.5 GiB; the tightened run should OOM exactly as T-def does, while the decompressed-size intervention (I-def, 0/3) shows that charging the right quantity fixes it. It cleanly supports "retuning one limit does not help when it charges a quantity other than the memory held." Disclose that reducing event-loop concurrency (not a capacity limit) would likely avoid the default-heap kill.
