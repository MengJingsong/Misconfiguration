# hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.md) (queue order 55)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-08; run 2 not done)
>
> **Outcome class:** true positive — stage-3 estimate `positive`, both tiers Confirmed — caps: the byte check admitted exactly floor(L/S) calls at every L and rejected the rest with the byte-cap message, and the held RegionServer direct memory followed L (8 MiB per admitted call), while the no-cap controls held all 64 / 96 calls.
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means B2f and B2g (unit) and B3f and B3g
> (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback section is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: [`hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous/run1/`](hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous/run1/)
(written `run1/<file>` below). Harness: [`../harness/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous/`](../harness/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous/)
(written `harness/<file>` below).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository commit `d10b0fe5c` (HEAD at the start; HEAD `1084d7886` at the freeze, the case file unchanged), sha256 `1397a62f7bbb0cefe953474eb6e2d6daaf7a5958a9e67f9c3cf7cd7f37b10f10`. After the audit's amendments A1–A8 (2026-12-08, before any reading): **frozen sha256 `1d161489b49f040b2676e6dc435fac62b7b8bd2bb867d8df51195817b8abe604`** (`run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`: 2026-12-08 22:08:15 EST = 20:08:15 MST, epoch 1796785695) |
| **Harness** | `harness/`: `TestCallQueueSizeCap.java` (unit probe), `unit-run.sh`, `cp/HoldPutObserver.java`, `cp/CqLoad.java`, `cluster-run.sh`, `jmxread.py`, `run-all.sh` (run-1 chain), `analyze_unit.py`, `analyze_cluster.py`, `known_answer_unit.py`, `known_answer_cluster.py`, `known-answer/` (inputs), `fetch.sh`, `amend.py` (writes A1–A8). Not committed by this session (the coordinator files them) |
| **Tiers and values** | Unit (B2): `hbase.ipc.server.max.callqueue.size` = 32, 64, 128 MiB and 1 GiB (default, control); 64 × 4 MiB puts over one connection. Cluster (B3): 64, 128, 256 MiB, 2 GiB (control) and 2 GiB with `max.callqueue.length = 8` (known-cap control); 8 connections × 12 × 4 MiB puts |
| **Audit bottom line** | **Ready after amendments** (A1–A8), 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | B1/A2: bytes of admitted, unfinished calls; the resource is the request buffers they pin (Netty direct memory) |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b: 32/64/128 MiB + 1 GiB default; B3b: 64/128/256 MiB + 2 GiB (above the load, stands in for the default) |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → amended | B2d called the in-JVM direct memory "indicative only" and B3 used the chunk-granular `nettyDirectMemoryUsage`; A3 adds exact `pinnedDirectMemory()` (unit), A7 bands NMT `Internal` (cluster) |
| A. Core question | usage driven to the limit and past it | Met | B2c 8×/4×/2× L; B3c 6×/3×/1.5× L |
| B. Logic | each step says what it establishes | Met | B2g/B3g tables, B2h/B3h controls |
| B. Logic | prediction stated in numbers or a clear relation | Partly → amended | admitted/rejections exact; ΔD band "≥ 15·S, ≤ ~2.5·L + 64 MiB" loose and heap "no comparable step" unbanded: A3/A7 set exact bands from a source trace of every retained copy (8 MiB per held frame) and make heap recorded-only |
| B. Logic | every plausible outcome has a conclusions row | Partly → amended | no row for a missing reading or a missed side band: A4/A8 |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | plateau = floor(L/S)·S plus the client `CallQueueTooBigException` with "max.callqueue.size too small?" |
| B. Logic | alternative explanations and their controls | Met | U4/C4 (cap not binding), count cap lifted to 10000, C5 known count cap, message split byte vs count |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f/B3f |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → amended | `mvn install`/assembly from the case copy is not allowed here; jar-path coprocessor; A1, A6 |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → amended | "until unchanged 10 s (≤ 60 s)" replaced by a fixed schedule (A6); classification only on `e`/`e.getCause()` (A5) |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | listings in B2a/B3a; node pc89 has the setup build |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | unit: ≤ 512 MiB held in a 2 GB-direct JVM; cluster: ≤ 768 MiB held under 3 GiB direct, ≤ 400 MB written per arm |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RpcServer.java:285-286`, `ServerRpcConnection.java:581-590`, `CallRunner.java:63-70, 146-149, 156, 186-189, 231-234`, `NettyServerRpcConnection.java:86`, `NettyRpcFrameDecoder.java:103`, `NettyRpcServer.java:313-316`, `ProtobufUtil.java:710` checked in `~/hbase-2.6.7` |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Unit build/run without `mvn install`; exact surefire command; default argLine | A1 (2026-12-08, pre-freeze) | install from a case copy is forbidden; `-PrunMediumTests` not needed |
| 2 | Probe: warm-up before baselines; hold only measured rows; exact resource reading; message split; result line before asserts | A2 | orders 2/7 baseline lesson; real resource in the unit tier |
| 3 | Count every retained copy and band the resource exactly (8 MiB per held 4 MiB frame; heap recorded only) | A3 (unit), A7 (cluster) | the filed ΔD band was loose; heap holds a `toPut` copy per running call |
| 4 | Exhaustive readings rows (missing reading, Partial) applied by a frozen script | A4, A8 | analysis-script freeze rule |
| 5 | CqLoad classifier over the whole cause chain; row prefix; epochs | A5 | the sync `Table` wraps the rejection 3 levels deep |
| 6 | Runbook: per-case distribution copy, coprocessor class in `lib/`, one region, master handlers 30, fixed schedule, warm-up arm, wipe per arm | A6 | runnable as written on these nodes |
| 7 | B3 relation "heap shows no comparable step" | left for stage 3 (made recorded-only by A7) | a running put holds a heap copy of its value (16 MiB at 4 handlers, read in every arm) |
| 8 | Name the 2× factor in the claim (held direct memory ≈ 2 × L for 4 MiB frames) | left for stage 3 (reported in §8 findings) | the estimate says "the bytes held are capped"; the cap on memory is ≈ 2·L here |

**Analysis scripts at freeze** (sha256 from `run1/FREEZE.txt`; known-answer outputs `run1/known-answer-results.txt`, inputs `harness/known-answer/`):

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `harness/analyze_unit.py` | `67c120984d292161bdd45c65afaf68897d184a2fddc73cdc9585bfe94fdf511c` | `ka-unit/` pass → Confirmed / Confirmed; overshoot → Refuted / Refuted; malformed field → Not confirmed / Not confirmed; missing file → Not confirmed / Not confirmed; other>0 → Not confirmed / same; resource flat → Refuted / Refuted; control rejects → Not confirmed / same; drift → Refuted / Refuted; one band off → Partial / Partial (an echoed `CQINFO` line with `admitted=99` is ignored in every input). Real pre-freeze runs IC1 (16 MiB) + IC2 (1 GiB) → Confirmed / Confirmed |
| `harness/analyze_cluster.py` | `97fe98d7b5cddbf375d4051fa44e58afe18054fc31273fd9adfec6f243009111` | `ka-cluster/` pass, pass with one all-NA JMX sample in each plateau, pass with a race (+2) → Confirmed ×3 / Confirmed ×3; overshoot, no byte rejection → Refuted / Refuted; flat → Refuted / Refuted; missing CQLOAD, all-NA samples → Not confirmed / same; other>0, C5 not seen, warm-up failed, C4 ≤ C3 → Not confirmed / same; one band off → Partial / Partial (a `FIRST` line echoing `CQLOAD ok=99` is ignored). Real pre-freeze runs IC (48 MiB) + ICN (2 GiB) + ICC (length 8) → Confirmed / Confirmed; IC at 32 MiB (warm-up did not fit) → Not confirmed (invalid arm) / same |
| `harness/known_answer_unit.py`, `harness/known_answer_cluster.py` | `ad8effad…f6`, `8b30c26a…2f` | generators of the inputs above (`KA-UNIT ALL OK`, `KA-CLUSTER ALL OK`) |
| `harness/jmxread.py` (instrument) | `4cbc3414d3dba9f4a6250b53d6ac35f18424fa0fa31f01868bb003dea355cc74` | checked by hand on IC/ICN/ICC: `queueSize` = 11 × 4 194 443 = 46 138 873, admitted 7 + 4, NA lines skipped by the parser |

**Agreement criteria:** not filled (no run 2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 (node clock MST; pc63 EST; Java/HBase logs UTC) |
| Node | `pc89` (CloudLab `node2.jason92-330682`), 32 cores, 125 GiB RAM, under node lock `jingsong-hbase-s4 o55` |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Apache Maven 3.6.3 (online), `-Dhadoop.profile=3.0` (Ant not used) |
| Local source copy | `copy-source.sh pc89:$RUN/src` from the repository's `systems/hbase/source` (rel/2.6.7) at commit `d10b0fe5c` (`run1/copy-source.log`); distribution: copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (setup build) |
| Case-file commit / harness commit | `d10b0fe5c` / not committed (coordinator files `harness/`) |
| Storage for node data | `/mydata` (local, 753 GB) |
| Full logs | `pc89:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes-run1/` (`unit/`, `cluster/out/<arm>/` with the daemon logs, GC log and full histograms, `run-all.out`); trimmed to 11 MB |

Shaded Netty in `hbase-shaded-netty 4.1.14`: netty-buffer `4.1.131.Final`, pool chunk 4 MiB (`chunkSize=4194304`, `run1/unit/U1/output-excerpt.txt`).

## 3. Runbook defects

None in run 1. Before the freeze (pre-freeze instrument checks, no reading of the measured arms): the first cluster
instcheck at L = 32 MiB failed its warm-up (8 concurrent 4 MiB puts = 33.6 MB > 32 MiB; `run1/prefreeze/cluster/IC-attempt1-L32MiB/`);
the instcheck moved to 48 MiB and the main arms' smallest L is 64 MiB (A6). A count-cap instcheck (ICC) was added so
every band ran once on real data before the freeze.

## 4. Run 1

**Scope:** unit U1–U4 and cluster C1–C5 as frozen, run by `harness/run-all.sh` from 20:08:21 to 20:25 MST
(`run1/run-all.out`). **Command logs:** `run1/unit/unit-run-arm-U*.log`, `run1/cluster/cluster-run-arm-C*.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/U*/cq-lines.txt`; bands applied in `run1/unit/analyze-unit.txt`: all 53 band lines PASS, 0 FAIL; surefire `Tests run: 1, Failures: 0, Errors: 0` in every arm, `run1/unit/U*/org.apache.hadoop.hbase.ipc.TestCallQueueSizeCap.txt`)

| Arm (L) | S | admitted (queued + active) | plateau / max operand | rejected (all byte-cap msg) | ok | ΔPin (pinned direct) | Evidence |
|---|---|---|---|---|---|---|---|
| U1 32 MiB | 4 194 446 | 7 (3 + 4) | 29 361 122 / 29 361 122 ≤ 33 554 432 | 57 (57) | 7 | 56.000 MiB = 7 × 8 MiB | `run1/unit/U1/cq-lines.txt` |
| U2 64 MiB | 4 194 446 | 15 (11 + 4) | 62 916 690 / 62 916 690 ≤ 67 108 864 | 49 (49) | 15 | 120.000 MiB = 15 × 8 MiB | `run1/unit/U2/cq-lines.txt` |
| U3 128 MiB | 4 194 446 | 31 (27 + 4) | 130 027 826 / 130 027 826 ≤ 134 217 728 | 33 (33) | 31 | 248.000 MiB = 31 × 8 MiB | `run1/unit/U3/cq-lines.txt` |
| U4 1 GiB (control) | 4 194 446 | 64 (60 + 4) | 268 444 544 / 268 444 544 | 0 | 64 | 512.000 MiB = 64 × 8 MiB | `run1/unit/U4/cq-lines.txt` |

Every arm: `countMsg=0`, `other=0`, `after=0`, `enteredAtPlateau=4`, `q0=0`, plateau reached 5.9–6.2 s after the load.
Recorded only: `usedDirectMemory` moved exactly as ΔPin; `pinAfter` 2 s after release: U1 0.5 MiB, U2 8.0 MiB (one 8 MiB
frame still held 2 s after the release), U3/U4 2.5 KB.

**Cluster tier** (`run1/cluster/analyze-cluster.txt`: 55 band lines, all PASS, 0 FAIL; verdict `Confirmed - caps`)

| L (arm) | Observable | Reading | Evidence |
|---|---|---|---|
| 64 MiB (C1) | admitted (queue + handlers) / queueSize plateau / max | 15 (11 + 4) / 62 916 649 / 62 916 649 ≤ L | `run1/cluster/C1/samples.txt` |
| 64 MiB (C1) | client ok / byteCap / countCap / other | 15 / 81 / 0 / 0; first rejection "…is hbase.ipc.server.max.callqueue.size too small?" | `run1/cluster/C1/cqload-main.out` |
| 64 MiB (C1) | ΔD = NMT Internal P − B0 | 158 775 − 35 838 KB = 120.05 MiB (2.001 × S per call) | `run1/cluster/C1/mem-*/nmt.txt` |
| 128 MiB (C2) | admitted / queueSize / ok, byteCap / ΔD | 31 (27 + 4) / 130 027 736 / 31, 65 / 248.06 MiB | `run1/cluster/C2/` |
| 256 MiB (C3) | admitted / queueSize / ok, byteCap / ΔD | 63 (59 + 4) / 264 249 918 / 63, 33 / 504.02 MiB | `run1/cluster/C3/` |
| 2 GiB (C4, control) | admitted / queueSize / ok, byteCap / ΔD | 96 (92 + 4) / 402 666 544 / 96, 0 / 767.99 MiB | `run1/cluster/C4/` |
| 2 GiB, length 8 (C5, known cap) | admitted / queueSize / ok, byteCap, countCap / ΔD | 12 (8 + 4) / 50 333 317 / 12, 0, 84 ("too many items queued ?") / 96.05 MiB | `run1/cluster/C5/` |
| every arm | queueSize after drain | 0 | last line of `run1/cluster/C*/samples.txt` |
| every arm | config / warm-up | keys as set (`rs-conf-keys.txt`), allocator `PooledByteBufAllocator`, `FPBQ.Fifo` 1 queue 4 handlers; warm-up 8 ok | `run1/cluster/C*/rs-*.txt`, `cqload-warm.out` |

Recorded only: live heap Δ`[B` = +16.0 MiB in every arm (the 4 running puts' `toPut` copies, independent of L);
`nettyDirectMemoryUsage` Δ 120/248/504/768/96 MiB (= ΔD); VmRSS Δ 450–1008 MiB (heap growth included);
`exceptions.callQueueTooBig` delta 81/65/33/0/84 (= client rejections); the RegionServer log has 0 lines with the
byte-cap message (`run1/cluster/C*/rs-bytecap-msg-count.txt`); plateau stable over all 30 samples in every arm.

### 4.2 Conclusion and logic

1. **Validity.** Both tiers valid. The limit was reached and passed in every binding arm (rejections 57/49/33 unit,
   81/65/33 cluster) **[observed: `run1/unit/U*/cq-lines.txt`, `run1/cluster/C*/cqload-main.out`]**. Hold-fixed
   settings confirmed: one RPC server class `NettyRpcServer` with the pooled allocator, `SimpleRpcScheduler`, 4
   handlers, count cap 10000 **[observed: `run1/unit/U1/output-excerpt.txt` CQINFO, `run1/unit/U1/allocator-lines.txt`;
   `run1/cluster/C*/rs-conf-keys.txt`, `rs-instantiated.txt`, `rs-allocator.txt`]**; every cluster warm-up 8 ok and
   no `other` outcome anywhere **[observed: same files]**.
2. **Readings.** No gap or outlier: every plateau was stable for all 30 samples, no NA sample in a plateau window,
   no race overshoot at 8 event loops (admitted = N exactly in C1–C3) **[observed: `run1/cluster/analyze-cluster.txt`]**.
   U2 held one 8 MiB frame 2 s after release (`pinAfter`), recorded only **[observed: `run1/unit/U2/cq-lines.txt`]**.
3. **Matched row.** Unit B2g row 1: "max ≤ L, admitted = floor(L/S), rejections = K − admitted in U1 to U3; U4 admits
   all 64 with no rejection" — max 29.36/62.92/130.03 MB ≤ L, admitted 7/15/31 = floor(L/S), rejections 57/49/33,
   U4 64 admitted, 0 rejected; plus A3's resource bands (ΔPin = N × 8 MiB exactly) **[observed: `run1/unit/analyze-unit.txt`]**.
   Cluster B3g row 1: "queueSize plateaus at ≈ floor(L/S)·S ≤ L, byte-cap rejections ≈ K − N, ΔD ordered C1 < C2 <
   C3 ≪ C4 and roughly ∝ N" — queueSize 15/31/63 × S ≤ L, byte-cap rejections 81/65/33 = 96 − N, ΔD 120/248/504 ≪ 768
   MiB = 8 MiB × admitted **[observed: `run1/cluster/analyze-cluster.txt`]**.
4. **Excluded rows.** Unit: max > L (Refuted) — no, max ≤ L in U1–U3; admitted ≪ floor(L/S) — no, equal; U4 rejects
   — no, 0; after ≠ 0 (Refuted, drift) — no, 0 in all; other > 0 — no; resource flat (A4) — no, ΔPin(U1) 56 MiB vs
   0.8 × 512 MiB. Cluster: queueSize > L + 7·S or no rejections (Refuted) — no, ≤ L, 81/65/33; queueSize capped but
   ΔD(C1) ≈ ΔD(C4) (Refuted at the resource level) — no, 120 vs 768 MiB; ΔD per call ≫ 2.5·S — no, 2.00 × S; C4 does
   not exceed C3 — no, 768 > 504 MiB; C5 not at about 12 — no, 12; other > 0 — no
   **[observed: `run1/unit/analyze-unit.txt`, `run1/cluster/analyze-cluster.txt`]**.
5. **Observed vs. inferred.** Inferred: (a) the 8 MiB per admitted call is the retained cumulation buffer of each
   frame (one huge allocation per frame) **[inferred: the source trace in A3 and the exact 8.000 MiB per call in all 9
   unit/cluster arms incl. pre-freeze; ΔPin counts only live buffers]**; (b) the 16 MiB heap step is the running
   calls' `toPut` copies **[inferred: 4 × 4 MiB, constant across L, `ProtobufUtil.java:710`]**; neither changes the
   verdict (a is the measured resource, b is recorded only).
6. **Deviations and gaps.** None from the frozen runbook. The cluster's 2 GiB control stands in for the 1 GiB
   default (as filed). The HMaster's own `RpcServer` (A3 e) was not exercised. The race overshoot (A3 a) did not
   occur at 8 connections × 12, so its bound is not measured; the late-check bypass (A3 b) is not exercised beyond
   the transient of rejected frames.
7. **Core question.** Usage followed the constraint: at L = 32/64/128 MiB (unit) and 64/128/256 MiB (cluster) the
   server admitted exactly floor(L/S) calls and refused every further one with the byte-cap message (parts 1, 3), so
   the counted bytes plateaued at ≤ L; the real resource, RegionServer direct memory held by the queued and running
   requests, followed admitted × 8 MiB, i.e. it scaled with L and was far below the no-cap control under the same
   load (parts 3, 4). The key caps that memory, at ≈ 2 × L for 4 MiB requests (the retained buffer is twice the frame).

**Conclusion (one line):** unit B2g row 1 — confirmed; cluster B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | re-read `run1/cluster/C1..C5/rs-conf-keys.txt` (size/length as set, allocator absent = pooled), `cqload-warm.out` (8 ok), `run1/unit/U1/output-excerpt.txt` (NettyRpcServer, maxQueueSizeInBytes=33554432, chunkSize 4194304) |
| 2. Readings | yes | re-read every `samples.txt` plateau window (stable, 30 samples), `run1/unit/U2/cq-lines.txt` (`pinAfter=8390144`, recorded only) |
| 3. Matched row | yes | recomputed by hand: C1 ΔD = 158 775 − 35 838 KB = 122 937 KB = 120.05 MiB (`mem-P/nmt.txt`, `mem-B0/nmt.txt`); C4 822 302 − 35 880 = 767.99 MiB; U3 ΔPin = 260 052 480 − 5 632 = 260 046 848 = 31 × 8 388 608; floor(67 108 864 / 4 194 443) = 15 |
| 4. Excluded rows | yes | each excluded row's reading re-read in `analyze-unit.txt` / `analyze-cluster.txt` and the CQLOAD lines (`ok=96 byteCap=0` in C4, `countCap=84` in C5) |
| 5. Observed vs. inferred | yes | the 8 MiB-per-frame inference rests on the A3 source trace made before any reading and on ΔPin, which counts live buffers only; the heap step is recorded only |
| 6. Deviations and gaps | yes | `run1/run-all.out` shows the frozen arms in order, no step skipped; scripts on the node equal the frozen ones (sha256 in `run1/FREEZE.txt`, checked on pc89 before the chain) |
| 7. Core question | yes | the steps run from readings (admitted = floor(L/S), byte-cap rejections, ΔD ∝ admitted, controls) to the answer by B2g/B3g row 1 |

### 5.2 Run 2?

**No** (2026-12-08): every part holds from run 1's raw files, the conclusion rests on observed readings, both tiers
agree, and the result confirms the estimate without a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers settle).

**Claim tested (B1):** with `hbase.ipc.server.max.callqueue.size = L` the RegionServer admits writes of size S only while
(admitted, unfinished bytes) + S ≤ L, so the counted bytes plateau at floor(L/S)·S ≤ L (plus at most a race overshoot)
and every further request gets `CallQueueTooBigException`; the RegionServer direct memory held for those requests scales
with L, not with the offered load.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — caps (B2g row 1; all A3 bands) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | Confirmed — caps (B3g row 1; all A7 bands) | caps | run 1 + self-check | 2026-12-08 |

**Findings beyond the verdict.**
- Held request memory is 2 × the frame for 4 MiB puts: each admitted 4 194 446 B frame pinned exactly one 8 MiB
  direct buffer (Netty's merge cumulator grows past the 4 MiB threshold in 4 MiB steps; the retained slice keeps the
  whole buffer), so the memory capped is ≈ 2 × L (C3: 504 MiB held at L = 256 MiB). Same ratio as orders 41–43 at
  128 KiB–1 MiB.
- The byte-cap message ("…is hbase.ipc.server.max.callqueue.size too small?") reaches only the client; the RegionServer
  log has none, and `exceptions.callQueueTooBig` counts the byte and the count cap together (C1 81 vs C5 84).
- Each running put holds a heap copy of its value (`ProtobufUtil.toPut`), +16 MiB of live `[B` at 4 handlers in every
  arm: a second copy of already-counted bytes, bounded by the handler count, not by L.
- The key is missing from `hbase-default.xml` and is not dynamic (A1 of the case, unchanged here): doc candidate.

**Feedback filed:** the case file's section D is written in `case-amended.md` (this session does not edit the repository);
the coordinator files it.
