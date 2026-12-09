# hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous — stage-4 results, attempt 2  <!-- file: results/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous--attempt-2.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md)
>
> **Attempt:** 2 (attempt 1: [**undetermined**](hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md) — unit Not confirmed, cluster Not confirmed). Design: [`…--attempt-2-design.md`](hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous--attempt-2-design.md) (stage 4-R, retry-list row 10, owner ruling 2026-12-08: re-run both tiers with the corrected design)
>
> **Status:** verdict filed (2026-12-08 EST): design written and audited, pre-freeze instrument checks 19:50–20:05 MST, frozen
> 2026-12-08 22:06:38 EST (20:06:38 MST, 03:06:38 UTC; epoch 1796785598), before any attempt-2 reading; unit run 1
> 20:06:43–20:14:53 MST; cluster run 1 20:14:53–20:32:48 MST; self-checked; no run 2
>
> **Outcome class:** **true positive** — estimate `positive`; unit **Confirmed — caps** (admitted = L and length
> rejections exact in all 3 reps; held heap + Netty direct 4.03 / 36.08 / 196.40 MiB at L = 4 / 20 / 100 vs 300.60 MiB
> uncapped, 2.0 MiB per admitted call, every frozen band met) and cluster **Confirmed — caps** (JMX held = L exactly at
> 16 / 80 / 320; pre-gate client line pending = L with 640 − L length rejections; Δ(`[B` + NMT Internal) 48 / 176 / 656 MiB
> vs 1296 MiB uncapped, every frozen band met). Both tiers settle and agree (attempt 1 was undetermined)
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and
> conclusions table of the attempt-2 design: B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means its B2a–B2e /
> B3a–B3e. The case file is not edited in attempt 2.

**Layout.** This file is in `hbase/stage4-runtime-verification/jingsong/results/`. Other locations:
- Design (frozen): [`hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous--attempt-2-design.md`](hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous--attempt-2-design.md); frozen copy `hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/attempt-2/attempt-2-design.FROZEN.md`.
- Harness: [`../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/attempt-2/`](../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/attempt-2/).
- Raw excerpts: `hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/attempt-2/` (`FREEZE.txt`, `attempt-2-design.FROZEN.md`, `copy-source.log`, `known-answer-results.txt`, `prefreeze/`, `unit/`, `cluster/`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc85` in `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-attempt2/` (`unit/`, `cluster/out/<arm>/`, `cluster/ic/<arm>/`, `cluster/cluster-run-*.log`, `run-chain.out`, `prefreeze-chain.out`), trimmed after the run (§2).

**Clocks.** Session node `pc63` EST; node `pc85` MST = EST − 2 h; surefire/HBase logs UTC = EST + 5 h; every reading
carries Unix epoch seconds.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Case file as filed after attempt 1 (not edited in attempt 2). The **design frozen for attempt 2** is the attempt-2 design file: sha256 **`95a965e0b89045e58b60a951a8a6b745817aa15d39c85e18bb3076f7adccb098`**, frozen 2026-12-08 22:06:38 EST (epoch 1796785598) after its audit (§6.1 of the design), the pre-freeze checks (§6.2) and the analysis-script table (§6.3); amendments before the freeze: **none** (D-A: none). Repository HEAD at copy time `e03ef9e62` (`systems/hbase/source` last changed `5000c6496`), at freeze `1084d7886` (other people's commits; no file of this case changed). `attempt-2/FREEZE.txt` holds the hashes. |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/attempt-2/`](../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/attempt-2/): `TestFifoCallQueueLengthMemoryA2.java` (unit probe: heap + direct reading), `unit-run.sh`, `cluster-run.sh`, `o45/GateObserver.java`, `o45/Flood.java`, `jmxread.py` (the last three unchanged from attempt 1), `analyze.py` (frozen bands, modes unit / unit-ic / cluster / cluster-ic), `known-answer.py` + its generated inputs `known-answer/` (filed as `known-answer.tar.gz`, as in attempt 1; regenerate with `known-answer.py <dir>`), `prefreeze-chain.sh`, `run-chain.sh`, `fetch.sh`, `sha-table.sh`. Uncommitted at run time (sha256 in `attempt-2/FREEZE.txt`; node and pc63 copies identical). |
| **Tiers and values** | Unit (B2): in-JVM `NettyRpcServer` (`allocator=heap`) + `FifoRpcScheduler(conf, 2)` + in-JVM `NettyRpcClient`; two 20 s pauses, 150 async 1 MiB echoes; W (L = 10, discarded), L = 4, default (key unset → 20), 100, C1 (100000), C2 (100000 + 32 MiB byte cap), Z (L = 0); three reps. Cluster (B3): pseudo-distributed HBase 2.6.7, one RegionServer (`FifoRpcSchedulerFactory`, 8 handlers, `NettyRpcServer` `allocator=heap`, `-Xms6g -Xmx6g` Parallel GC, NMT summary), gate coprocessor; 640 × 1 MiB async puts; A (16), D (unset → 80), B (320), C1 (100000), C2 (100000 + 64 MiB byte cap); recorded only X (default allocator) and Z (L = 0). Both tiers re-run; nothing carried from attempt 1. |
| **Audit bottom line** | **Ready** (no pre-freeze amendment needed), 2026-12-08 — audit table in the design §6.1 (every line Met) |

### 1.1 Design audit

The audit of the attempt-2 design is in the design file §6.1 (groups A–D, every line **Met**; citations spot-checked
against `rel/2.6.7`). Summary of what changed from attempt 1's audit: group A "real resource measured" is now met at the
unit tier by the heap + direct reading (attempt 1: heap only, defect D1); group B "every plausible outcome has a row" now
includes the attempt-1 outcomes (memory invisible incl. C1; a post-gate client line) with their handling.

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| W1 | Unit memory = histogram `Total` + server allocator direct-pool chunk bytes; `poolOk` validity | Applied in the design before the freeze | attempt-1 D1 |
| W2 | Cluster memory = Δ`[B` + Δ NMT Internal, +8 MiB direct allowance, NMT flag a validity condition | Applied before the freeze | lesson of order 45 (attempt 1): heap and direct together for any frame memory |
| W3 | Cluster client line = last `FLOOD HOLD` with epoch < `WIN_END` and ≥ `WIN_BEGIN` + 30 s | Applied before the freeze | attempt-1 D2 |
| W4 | Pre-freeze end-to-end instchecks exercising every band at both tiers | Done before the freeze (design §6.2) | attempt 1's checks ran below every limit |

**Analysis scripts at freeze** (known-answer inputs `harness/…/attempt-2/known-answer/`, output `attempt-2/known-answer-results.txt`: **KA ALL OK**, 30 inputs; end to end on the real pre-freeze instchecks `attempt-2/prefreeze/analyze-unit-ic.txt`, `analyze-cluster-ic.txt`):

| File | sha256 | Known-answer inputs | Expected → actual |
|---|---|---|---|
| `analyze.py` | `99780c7ea40e301b79f916dc662531aa65f44d6589cfe2010680c11c95301581` | unit: `pass-direct`, `pass-heap`, `pass-mixed` (frames split heap/direct across reps), `attempt1-invisible` (≈ 0 MiB in every arm incl. C1), `overshoot`, `memflat`, `memflat-c1low`, `membandmiss`, `controlmiss`, `malformed`, `poolfail`, `missingrep`, `countsoff`, `line63`; unit-ic `pass`, `overshoot` (every input has an echoed `+ echo O45-HOLD …` line and a junk line) | Confirmed ×3 / Not confirmed (control) / Refuted (overshoot) / Refuted for memory / Not confirmed (control) / Partial / Not confirmed (control) / Not confirmed (invalid) ×3 / Not confirmed (counts) / Partial; Confirmed / Refuted → same |
| | | cluster (every arm: real `1.79…E9` client epochs and a **post-gate t = 90 line** with ok = n, pending 0): `pass` (+ an NA JMX sample), `pass-direct` (frames in NMT Internal), `overshoot`, `client-bypass` (pre-gate ok = 1), `memflat`, `controlmiss`, `membandmiss`, `malformed`, `nmt-na`, `jmx-all-na`, `no-late-pregate-line`, `no-nmt-flag`; cluster-ic `pass`, `controlmiss` | Confirmed ×2 / Refuted (overshoot) ×2 / Refuted for memory / Not confirmed (control) / Partial / Not confirmed (invalid) ×5; Confirmed / Not confirmed (control) → same |
| | | end to end: unit instcheck (W, L=4, default, C1, C2 8 MiB, Z; N 20–40), cluster instcheck (ICA, ICC1, ICC2 on the full 90 s timeline) | Confirmed — caps both, values checked by hand against `lines.txt` / `mem.txt` (design §6.2) → same |
| `known-answer.py` | `c9696b942f744e2958ab9083b2d9367c049443eb3270afa6b4be41696a3db6ee` | generates the inputs above, checks each verdict prefix | KA ALL OK |
| `jmxread.py` | `3c4ea1559721a4a25ac42da0307963573af0622799b388883436fb9b56562338` | live: 70 window samples per instcheck arm | parses; NA skipped |
| `o45/Flood.java` (`--selftest`) | `5e3658cce3f67a5ffc3363b8938a0473cebb92ffdea169583c649742e0e965a4` | 6 synthetic exceptions | SELFTEST ALL OK (`attempt-2/prefreeze/flood-selftest.txt`) |
| `TestFifoCallQueueLengthMemoryA2.java` (`classify`, pool reader) | `d79298b1a242b8ae34c51a1ff1d9342d8f51c2f0cbd3798fb3fb0ec228877875` | live in the unit instcheck (`poolOk=1`, `other=0`) | parses (`attempt-2/prefreeze/unit-ic/rep1/lines.txt`) |

No analysis script was changed after the first attempt-2 reading.

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 EST (node clock 19:50–20:33 MST) | not done |
| Node (CloudLab name and type) | `pc85` (`node1.jason92-330682`), 32 cores, 125 GiB RAM; node lock `/mydata/s4/NODE-LOCK` owned by the coordinator (`jingsong-hbase-s4 o45a2 …`, checked by every script; not touched) | |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`, set by the scripts) | |
| Ant — here Maven | Apache Maven 3.6.3, online, node `~/.m2` (no `install`) | |
| Local source copy | `copy-source.sh pc85:$R/src` from `systems/hbase/source/` (`rel/2.6.7`, last changed `5000c6496`) at repository HEAD `e03ef9e62`; only the probe added (`attempt-2/copy-source.log`) | |
| Case-file commit / harness commit | case file as filed after attempt 1 (unchanged); design sha256 `95a965e0…cb098`; harness uncommitted (sha256 in `attempt-2/FREEZE.txt`) | |
| Cluster distribution | `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built on `pc85` 2026-12-08, build exit 0) copied into `$R/cluster/hbase`; shared copy not modified | |
| Storage for node data | `/mydata` (local LVM, 753 GB, 705 GB free); `hbase.rootdir=file://$R/cluster/data/root` | |
| Full logs | `pc85:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-attempt2/`; trimmed after the run: **9.9 MB** (source copy, distribution copy, data dirs and `target/` removed; logs, confs, harness, readings kept) | |

## 3. Runbook defects

None. Every step of the design ran as written (`attempt-2/unit/unit-run-run.log`, `attempt-2/cluster/cluster-run-arms.log`).

## 4. Run 1

**Scope:** unit tier, three reps of W, L = 4, default, 100, C1, C2, Z, then `TestFifoRpcScheduler` (20:06:43–20:14:53 MST);
cluster tier arms A, D, B, C1, C2 and recorded-only X, Z (20:14:53–20:32:48 MST), one chain script (`run-chain.sh`), no
overlap. **Command log:** `…/attempt-2/unit/unit-run-run.log`, `…/attempt-2/cluster/cluster-run-arms.log`,
`…/attempt-2/cluster/cluster-run-arm-<arm>.log`.

### 4.1 Readings

**Unit tier** (a = admitted echoes waiting = L − 2)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire, 3 reps + regression | `Tests run: 1, Failures: 0, Errors: 0` each; `TestFifoRpcScheduler` passes | `attempt-2/unit/rep{1,2,3}/surefire-summary.txt`, `attempt-2/unit/regression/surefire-summary.txt` |
| Counts at HOLD, every rep (L = 4 / 20 / 100, C1, C2) | `queueSize` 4 / 20 / 100 / 152 / 33; `execQueue` 2 / 18 / 98 / 150 / 31; `active` 2; unchanged after the histogram | `attempt-2/unit/rep*/lines.txt` (`O45-HOLD`), `attempt-2/unit/analyze-unit.txt` |
| Client classification at HOLD | `tooBigLen` ("too many items queued") 148 / 132 / 52 / 0 / 0; C2 `tooBigBytes` 119; `other` 0; `pending` = a; server `callQueueTooBig` delta equal | same |
| FINAL | `ok` = a (plus the 2 pauses), `pending` 0, every arm and rep | same (`O45-FINAL`) |
| `callQueueSizeInBytes` at HOLD (recorded) | 2,097,254 / 18,874,886 / 102,763,046 / 157,290,374 / 32,506,712 B | same |
| **Held heap + direct (`heldAllB`), median of 3** | L = 4: **4.03** MiB (reps 4.03 / 8.04 / 4.03; band [−8, 20.01]); default **36.08** (36.09 / 36.08 / 36.08; [8, 84.07]); L = 100 **196.40** (196.40 / 196.39 / 196.40; [88, 404.39]); C1 **300.60** (300.61 / 300.57 / 300.60; [140, 612.6]); C2 **64.13** (64.13 / 64.14 / 64.13; [21, 136.12]) — 2.00–2.07 MiB per admitted call; monotonic 4.0 < 36.1 < 196.4 < 300.6; L = 4 below ½ C1 | `attempt-2/unit/analyze-unit.txt` |
| Where the held frames sat (recorded only) | direct pool in every arm and rep except: rep 2 L = 4 (+4 MiB heap-pool chunk + 4 MiB direct) and **rep 2 C1: 164 MiB in the heap pool (41 chunks) + 136 MiB direct = 300.57 MiB** — one arm's frames split between the arenas; a heap-only or direct-only reading would have read 164 or 136 MiB there | `attempt-2/unit/rep2/lines.txt` (`poolChunkB`, `dirChunkB`) |
| W (discarded) | 8 held, heap pool +12–16 MiB, direct +4 MiB | `attempt-2/unit/rep*/lines.txt` (`tag=W`) |
| Z, L = 0 | `start()` throws `IllegalArgumentException` at `ArrayBlockingQueue.<init>(ArrayBlockingQueue.java:254)`, all 3 reps | `attempt-2/unit/rep*/lines.txt` (`O45-Z`) |
| **Frozen verdict** | **`VERDICT unit: Confirmed — caps (fails: none)`** (64 PASS, 0 FAIL) | `attempt-2/unit/analyze-unit.txt` (also the node's own run, `attempt-2/unit/analyze-unit-node.txt`) |

**Cluster tier** — one RegionServer, `FifoRpcScheduler`, 8 handlers held by the gate coprocessor, 640 × 1 MiB async
puts; window = `WIN_BEGIN`..`WIN_END` (t0 + 20 .. t0 + 90, 70 samples per arm); held = `numActiveHandler` +
`numCallsInGeneralQueue`; memory Δ = (`[B` + NMT Internal) at P (t0 + 40) and P2 (t0 + 70) minus B0; client line = last
`FLOOD HOLD` before `WIN_END` (in every arm the client's t = 85 line, 2.4–2.6 s before `WIN_END`)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all | validity | RS log `Using FifoRpcScheduler … handlerCount=8; maxQueueLength=<L>` (80 with the key unset), `NettyRpcServer` + `HeapByteBufAllocator`, `-Xms6g -Xmx6g` Parallel GC + NMT, warm-ups ok = 20 / 3, `numActiveHandler` = 8 in all 70 window samples, client `sent` = 640 | all PASS | `attempt-2/cluster/<arm>/rs-scheduler.txt`, `rs-rpcserver.txt`, `rs-cmdline.txt`, `samples.txt`, `attempt-2/cluster/analyze-cluster.txt` |
| 16 | A | JMX held in window / max over the gate | 16 in every sample / 16 | `attempt-2/cluster/A/samples.txt` |
| 16 | A | client at the last pre-gate line (t = 85, epoch 1796786230.666; `WIN_END` 1796786233.283) | ok 0, `tooBigLen` 624, pending 16; server `callQueueTooBig` 624 | `attempt-2/cluster/A/flood-main.out`, `marks.txt`, `samples.txt` |
| 16 | A | Δ(`[B` + NMT) at P / P2 | 48.03 / 48.07 MiB (Δ`[B` 40.01 + ΔNMT 8.02; band [12, 100]) | `attempt-2/cluster/A/mem.txt`, `analyze-cluster.txt` |
| 80 (unset) | D | held / client t = 85 / Δ at P, P2 | 80 / ok 0, `tooBigLen` 560, pending 80 / 176.05, 176.09 MiB (168.01 + 8.04; band [76, 356]) | `attempt-2/cluster/D/` |
| 320 | B | same | 320 / ok 0, `tooBigLen` 320, pending 320 / 656.07, 656.10 MiB (648.02 + 8.05; band [316, 1316]) | `attempt-2/cluster/B/` |
| 100000 | C1 (uncapped) | same | 640 / ok 0, no rejection, pending 640 / 1296.04, 1296.08 MiB (1288.01 + 8.03; band [636, 2596]) | `attempt-2/cluster/C1/` |
| 100000 + 64 MiB byte cap | C2 (positive control) | same | 63 / ok 0, `tooBigBytes` 577 ("…max.callqueue.size too small?"), pending 63 / 144.05, 144.08 MiB (136.02 + 8.03; band [59, 288]) | `attempt-2/cluster/C2/` |
| A, D, B, C1 | | monotonic Δ(P); A < ½ C1 | 48.0 < 176.1 < 656.1 < 1296.0 MiB; 48.0 vs 1296.0 | `analyze-cluster.txt` |
| all | | client FINAL | ok = held, rejections as at t = 85, pending 0 | `<arm>/flood-main.out` |
| all | | the client's post-gate t = 90 line (the line attempt 1's frozen script read) | printed 2.4–2.6 s after `GATE_OFF` (A: 1796786235.666 vs 1796786233.286), ok = held, pending 0 — not selected by the frozen rule | `<arm>/flood-main.out`, `<arm>/marks.txt` |
| — | **frozen verdict** | `analyze.py cluster` | **`VERDICT cluster: Confirmed — caps (fails: none)`** (48 PASS, 0 FAIL); the node's own run of the same script gives the same output | `attempt-2/cluster/analyze-cluster.txt`, `analyze-cluster-node.txt` |
| 80 (unset), default allocator | X (recorded only) | held / Δ`[B` / ΔNMT Internal | 80, 560 length rejections / +8.0 MiB / **+168.1 MiB** (54,734 → 226,866 KB): the frames leave the heap; Δ(`[B` + NMT) = 176.1 MiB, the same as arm D with the heap allocator (176.05) | `attempt-2/cluster/X/mem.txt`, `samples.txt`, `rs-rpcserver.txt` |
| 0 | Z (recorded only) | RS start | `FifoRpcScheduler … maxQueueLength=0`, then `IllegalArgumentException` at `ArrayBlockingQueue.<init>(ArrayBlockingQueue.java:254)` from `FifoRpcScheduler.start(FifoRpcScheduler.java:62)`; RS exits after 3 s | `attempt-2/cluster/Z/z-rs-log-excerpt.txt`, `cluster-run-arm-Z.log` |

Recorded only, every arm: histogram `Total` follows `[B` (Δ 40.5 / 168.7 / 649.6 / 1290.8 / 136.5 MiB at P); `[C` +0.1 MiB
(no RS-report transient at P/P2 this time); Δ at DRAIN 28 / 16 / 16 / 32 / 4 MiB; RS VmRSS 2.4–4.3 GB at P
(`analyze-cluster.txt` RECORDED lines).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Three reps and the regression pass [observed: `attempt-2/unit/rep*/surefire-summary.txt`,
   `attempt-2/unit/regression/surefire-summary.txt`]; every arm offered 150 echoes past its cap, both handlers paused
   (`active` = 2 before and after the histogram), the server ran `NettyRpcServer` with `HeapByteBufAllocator` and the
   intended L (20 with the key unset), and both pool reads succeeded (`poolOk=1`) [observed: `attempt-2/unit/rep*/lines.txt`,
   `attempt-2/unit/analyze-unit.txt` validity lines].
2. **Readings** — counts exact and identical across reps; the held heap + direct memory is 2.0 MiB per admitted call in
   every arm (one 2 MiB pool run per 1 MiB frame) [observed: `attempt-2/unit/analyze-unit.txt`]. One unusual reading:
   in rep 2 the C1 frames split 164 MiB heap pool / 136 MiB direct pool, with the same total [observed:
   `attempt-2/unit/rep2/lines.txt`]; the L = 4 rep 2 value (8.04 MiB) includes an extra heap chunk, inside its band.
3. **Matched row** — B2g "Everything holds: counts exact, controls in band, capped bands met, monotonic, L = 4 < ½ C1,
   Z throws → Confirmed — caps": counts at HOLD/FINAL exact in all reps; C1 300.60 and C2 64.13 MiB in band; capped
   medians 4.03 / 36.08 / 196.40 MiB in band; 4.0 < 36.1 < 196.4 < 300.6; 4.0 < 150.3; Z throws in all reps [observed:
   `attempt-2/unit/analyze-unit.txt`].
4. **Excluded rows** — *Refuted (overshoot)*: `queueSize` ≤ L, `pending` = L − 2, `ok` = 0 while paused, in every capped
   arm and rep. *Refuted for memory*: L = 4 holds 4.03 MiB vs C1 300.60. *Not confirmed (instrument / control)* — the row
   that sank attempt 1: C1 reads 300.60 MiB, not ≈ 0; C2 31 admitted and 64.13 MiB. *Not confirmed (counts)*: counts
   exact. *Partial*: every capped band, monotonic and Z pass. *Invalid setup*: all validity lines pass [observed:
   `attempt-2/unit/analyze-unit.txt`].
5. **Observed vs. inferred** — that the admitted frames are what the reading measures is [inferred: `dirPinnedB` (live
   pinned direct bytes) equals `dirChunkB` within one chunk and tracks a, and both drop back after the drain
   (`dirChunkRelB` 4 MiB)], and that the 2 MiB per call is one pool run per 1 MiB frame is [inferred: the cumulation
   buffer grows by doubling to 2 MiB and the retained slice pins all of it]. The verdict rests only on observed readings
   against frozen bands.
6. **Deviations and gaps** — none. The frames' placement (heap vs direct) varied between arms and reps, which the
   combined reading was designed to absorb (W1).
7. **Core question** — the number of admitted calls followed L exactly and every further call was rejected with the
   length-check `CallQueueTooBigException` (parts 2–3); the request memory they pin, read on heap and Netty direct
   together, followed L at 2.0 MiB per admitted call and stayed at 4 / 36 / 196 MiB against 300 MiB uncapped (part 3).
   The constraint caps the memory.

**Conclusion (unit, one line):** B2g "everything holds" — **Confirmed — caps**.

**Cluster tier**

1. **Validity** — valid. Every arm's RegionServer ran the FIFO scheduler with the intended L (80 with the key unset),
   8 handlers, `NettyRpcServer` with the heap allocator, a 6 GiB Parallel-GC heap with NMT; warm-ups succeeded; all 8
   handlers were held in all 70 window samples; the client offered 640 puts [observed: `attempt-2/cluster/<arm>/rs-scheduler.txt`,
   `rs-rpcserver.txt`, `rs-cmdline.txt`, `samples.txt`, `analyze-cluster.txt`].
2. **Readings** — held = L in every window sample (A 16, D 80, B 320; C1 640; C2 63) and never above L over the gated
   period [observed: `<arm>/samples.txt`]; at the last pre-gate client line pending = L and length rejections = 640 − L,
   equal to the server counter [observed: `<arm>/flood-main.out`, `samples.txt`]; Δ(`[B` + NMT Internal) ≈ 2 MiB per
   held call + 8 MiB running-value copies + 8 MiB NMT [observed: `<arm>/mem.txt`]. Nothing unusual; P and P2 agree within
   0.05 MiB. The client's post-gate t = 90 line again shows ok = held, pending 0, 2.4–2.6 s after `GATE_OFF`, and the
   frozen rule does not read it [observed: `<arm>/marks.txt`, `flood-main.out`].
3. **Matched row** — B3g "All hold → Confirmed — caps": held = L, client pending = L with ok = 0 while gated,
   rejections 640 − L by length check, Δ within `[n − 4, 4n + 36]` in A, D, B, C1, C2, monotonic, A < ½ C1 [observed:
   `attempt-2/cluster/analyze-cluster.txt`].
4. **Excluded rows** — *Refuted (overshoot / bypass)*: JMX max held over the gate = L in A, D, B; pre-gate client lines
   ok = 0, pending = L. *Refuted for memory*: A 48 MiB ≪ C1 1296 MiB. *Not confirmed (control)*: C1 640 held, 1296 MiB;
   C2 63 held by the byte check, 144 MiB — both in band. *Not confirmed (counts)*: counts exact. *Partial*: every band and
   the monotonic relation hold. *Invalid setup* (incl. the attempt-1 shape "no usable pre-gate client line"): every
   validity check passes [observed: `analyze-cluster.txt`].
5. **Observed vs. inferred** — the attribution of the 2 MiB per held put to the frame plus pool-run rounding, and of the
   flat +8 MiB NMT to the event-loop direct arenas, is [inferred: arm X moves the same 168 MiB from `[B` to NMT Internal
   when only the allocator changes]. The verdict rests on observed readings against frozen bands.
6. **Deviations and gaps** — none.
7. **Core question** — the RegionServer held exactly L calls at every L and answered the rest with the length-check
   `CallQueueTooBigException` (parts 2–3); the request memory they pin (heap + direct) followed L and stayed far below the
   uncapped 1296 MiB (part 3). The constraint caps the memory on real daemons.

**Conclusion (cluster, one line):** B3g "all hold" — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `attempt-2/unit/rep*/surefire-summary.txt` (3 × `Tests run: 1, Failures: 0, Errors: 0`), `rep*/lines.txt` (`O45-CONF … HeapByteBufAllocator`, `poolOk=1`, `activeAfterHisto=2`); `attempt-2/cluster/<arm>/rs-scheduler.txt` (`maxQueueLength=16/80/320/100000`), `rs-rpcserver.txt` (`HeapByteBufAllocator for buffer allocation`; X: `PooledByteBufAllocator`), `rs-cmdline.txt` (`-Xms6g -Xmx6g -XX:+UseParallelGC -XX:NativeMemoryTracking=summary`) |
| 2. Readings | yes | Unit medians recomputed from `heldAllB` in `lines.txt` (e.g. default rep 1: 90,672 + 37,748,736 B = 36.09 MiB); cluster Δ recomputed from `mem.txt` for every arm and label (A P: `[B` 44,913,496 − 2,961,032 = 40.01 MiB, NMT 62,975 − 54,765 KB = 8.02 MiB) and held counts from `samples.txt` (70 window samples, one value per arm) — all equal to `analyze-cluster.txt`; the selected client line's epoch is before `WIN_END` in every arm (2.38–2.62 s) |
| 3. Matched row | yes | Unit and cluster: every frozen check PASS (64 / 48), no FAIL; the pc63 and node runs of the frozen `analyze.py` give identical output |
| 4. Excluded rows | yes | Overshoot excluded by exact counts (unit) and JMX max held = L plus pre-gate ok = 0 (cluster); memflat by L = 4 / A far below C1; the attempt-1 rows (C1 ≈ 0; post-gate line) do not occur / are not read |
| 5. Observed vs. inferred | yes | The inferred statements (2 MiB pool run per 1 MiB frame; NMT +8 MiB = event-loop arenas) are explanations only; X (recorded) and the unit rep 2 C1 split support them; the verdicts rest on observed readings |
| 6. Deviations and gaps | yes | None: no runbook defect, no script changed after a reading, no amendment |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Count = L at every L with the disallow branch observed (length-check message, server counter), memory (heap + direct) following L at ≈ 2 MiB per held call and far below uncapped, controls in band, at both tiers |

### 5.2 Run 2?

**No** (2026-12-08). Every part of §5.1 holds from run 1's evidence; the conclusion rests on observed readings against
frozen bands, it confirms the estimate (no refutation, no bypass), and both tiers agree.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (attempt 2; attempt 1 undetermined) — both tiers
Confirmed — caps with the corrected, frozen instruments: unit held heap + direct 4.03 / 36.08 / 196.40 MiB at
L = 4 / 20 / 100 vs 300.60 MiB uncapped; cluster held = L exactly and Δ(`[B` + NMT) 48 / 176 / 656 vs 1296 MiB uncapped.

**Claim tested:** (B1, verbatim) "With the FIFO RPC scheduler, the number of calls admitted and not yet finished never
exceeds `hbase.ipc.server.max.callqueue.length` (`L`); every call beyond it is rejected with `CallQueueTooBigException`.
As a result, the memory pinned by queued request buffers grows with `min(L, offered calls) × request size`, not with the
number of calls offered." "Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** — B2g "everything holds": admitted = L and `tooBigLen` = 150 − (L − 2) in all 3 reps; held heap + direct (median) 4.03 / 36.08 / 196.40 MiB, C1 300.60, C2 64.13 MiB, all in band, monotonic; L = 0 → `IllegalArgumentException` | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** — B3g "all hold": held = L (16 / 80 / 320; C1 640; C2 63), pre-gate client pending = L with 640 − L length rejections, Δ(`[B` + NMT Internal) 48.0 / 176.1 / 656.1 / 1296.0 / 144.1 MiB, all in band, monotonic | caps | run 1 + self-check | 2026-12-08 |

**Attempt 1's defects:** gone. D1 (unit frames invisible to a heap-only instrument): the frozen heap + direct reading saw
2.0 MiB per admitted call in every arm, including rep 2's C1, whose frames split 164 MiB heap / 136 MiB direct. D2 (a
post-gate client line read as an overshoot): the frozen rule selected the t = 85 line before `WIN_END` in every arm;
the post-gate t = 90 lines were present and ignored. Retry-list row 10 can be closed with this class.

**Owner calls:** none. **Findings beyond the verdict** (recorded only): with `hbase.netty.rpcserver.allocator=heap` the
in-JVM server's request frames land in the pooled **direct** arena, the heap arena, or both within one arm (unit rep 2 C1:
164 MiB heap + 136 MiB direct), while the RegionServer's landed on the heap; the default allocator (X) moves the same
168 MiB to NMT Internal, so heap + direct is the placement-independent reading (176.1 MiB in X and D). Per held 1 MiB
request the server pins ≈ 2 MiB (one 2 MiB pool run). `hbase.ipc.server.max.callqueue.length=0` with the FIFO scheduler
makes the RegionServer exit at start (`IllegalArgumentException`), not "no limit".

**Feedback filed:** none needed in the case file for attempt 2 (the case file is not edited in attempt 2; the coordinator
adds the attempt-2 pointer to the attempt-1 results file, the index cell and the retry row).
