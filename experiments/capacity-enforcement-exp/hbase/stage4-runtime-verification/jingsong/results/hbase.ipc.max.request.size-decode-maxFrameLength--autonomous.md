# hbase.ipc.max.request.size-decode-maxFrameLength--autonomous — stage-4 results  <!-- file: results/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md -->

> **Case:** [`hbase.ipc.max.request.size-decode-maxFrameLength--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 2026-12-08 20:18:54 EST (epoch 1796779134); unit run 1
> 01:18:58–01:22:35 UTC; cluster run 1 01:22:54–01:36:00 UTC (node clock 18:22–18:36 MST); self-checked; no run 2
>
> **Outcome class:** **true positive** — estimate `positive`; unit **Confirmed — caps** (14/14 cases in band: accepted frames
> pin exactly K·F of the server's channel allocator, rejected frames ≤ 0.01 MiB, boundary F = L accepted / F = L + 1 rejected,
> F = 160 MiB rejected at L = 128 MiB and held at L = 1 GiB) and cluster **Confirmed — caps** (14/14 runs in band: NMT
> `Internal` +208/+528/+1552 MiB for accepted 4 × 48/128/384 MiB frames, ≤ 16.04 MiB for rejected ones; the same F flips with
> L at 64 MiB / default 256 MiB / 1 GiB; W1 puts above L fail with `RequestTooBigException`)
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A2 (unit) and
> A4 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous/`](../harness/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous/) (`unit/`, `cluster/`, `analysis/`, `known-answer/`, `amend/`).
- Raw excerpts: `hbase.ipc.max.request.size-decode-maxFrameLength--autonomous/run1/` (`unit/`, `cluster/`, `prefreeze/`, `FREEZE.txt`, `case-amended.FROZEN.md`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc99` in `/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-run1/` (`unit/run/` with the surefire output, `cluster/out/<session>/` with `rs.log.copy`, `cluster/logs/`, `cluster/cluster-run-*.log`), trimmed after the run to 4.5 MB (§2).

**Clocks.** Session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; every
reading carries Unix epoch milliseconds.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `30de2bb38`; sha256 as filed `c8594dd1d7a3f5233e380dcfa01c0de8880501560dc7a2f2340150b91608378c` (`case-as-filed.md`). **Frozen** after the audit's amendments A1–A5: sha256 **`828a0ac13456444a01cff30631b2c640ab7739849d9c5e016ea18449c7ac95cd`**, 2026-12-08 20:18:54 EST (epoch 1796779134), before any reading (`run1/case-amended.FROZEN.md`; harness sha256 in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh`, the unit test-compile, a unit instcheck (warm-up, one accepted and one rejected case at K = 1, hold 3 s) and the cluster precheck and instcheck (L = 64 MiB, W2 F = 48 / 128 MiB at K = 1, W1 n = 2 / 66), whose data dirs were wiped before the run. |
| **Harness** | [`../harness/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous/`](../harness/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous/): `unit/TestMaxRequestSizeMemory.java`, `unit/MeteredPooledAllocator.java` (as filed + `pinned()`), `unit/SlowFrameSender.java` (as filed + epoch-ms log prefix), `unit/unit-run.sh`; `cluster/SlowFrameSender.java` (same, no package), `cluster/BigPut.java` (as filed), `cluster/cluster-run.sh`, `cluster/sampler.py`, `cluster/jmxread.py`; `analysis/analyze_unit.py`, `analysis/analyze_cluster.py` (frozen bands), `analysis/known_answer_*.py` + `known-answer/`; `amend/amend.py` (reproduces the frozen file from the file as filed). Not committed by this session. |
| **Tiers and values** | Unit (B2): in-JVM `NettyRpcServer` per case, private pooled direct allocator; L ∈ {32 MiB, 128 MiB, 1 GiB} × F ∈ {24, 48, 96, 160} MiB, K = 4, hold 10 s; boundary L = 32 MiB, F = 33554432 / 33554433, K = 1; discarded warm-up. The unit tier has no "default" arm: the default (256 MiB) is covered by the cluster tier. Cluster (B3): pseudo-distributed HBase 2.6.7, one RegionServer (`-Xmx2G`, `MaxDirectMemorySize=6G`, NMT summary, CMS), production Netty server and pooled allocator; L ∈ {64 MiB, default (key absent = 256 MiB), 1 GiB}; W2 F ∈ {48, 128, 384} MiB, K = 4, hold 30 s; W1 puts n = 62/66, 254/258, 258 × 1 MiB. |
| **Audit bottom line** | **Ready after amendments** (A1–A5), 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: bytes the server buffers per incoming frame (Netty cumulation, direct by default). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B3b: 64 MiB, default (key absent), 1 GiB; B2b: 32 MiB, 128 MiB, 1 GiB + boundary pair. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | B2d: the allocator's `usedDirectMemory()` is chunk-granular (4 MiB per arena touched) → **A2** bands `pinnedDirectMemory()` (bytes of live buffers; pre-freeze known-answer: 2 KiB buffer → pinned +2048, used +4 MiB). B3d: NMT `Internal` (exact) as filed; RSS and BufferPool recorded only (**A4**). |
| A. Core question | usage driven to the limit and past it | Met | Every L has F below and above it in both tiers (B2c, B3c), and W1 n = L/MiB ± 2. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls (lifted-limit row/session, boundary, incomplete frames). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Bands numeric, but the retained copies were not traced: held capacity = F − 1 MiB rounded up to 4 MiB = F, plus pool chunks per arena (unit instrument; cluster NMT +4 MiB per new arena) — **A2**, **A4** (cluster upper edge 4F + 32 MiB with the reason). Rejected cells measured 15 s after the senders had failed (release, not accumulation) → peak readings (**A2**, **A4**). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows exist; no mapping from a missed band to Refuted / Not confirmed → **A2**, **A4** verdict mapping. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow evidence: WARN with both operands, `exceptions.requestTooBig` count, connection closed before the body; the client-visible exception is recorded only (**A2 at B1**: the server closes with unread data, a reset can overtake the response). |
| B. Logic | alternative explanations and their controls | Met | Lifted-limit row (unit L = 1 GiB) and session (cluster), private allocator per server, per-case baseline, warm-up (A1), frames 1 MiB short so nothing is decoded. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 and the B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn install` from the copy, `start-hbase.sh` (ssh to localhost fails), `hbase classpath` (shaded), sender to `localhost` (the RS binds to the host address; found by the pre-freeze instcheck) — **A1**, **A3**. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | NMT diff time relative to the hold, JMX cache, WARN attribution, unit plateau window not exact → **A2**, **A3**. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8u514, Maven 3.6.3, node build of 2.6.7 and `~/.m2`, ports free, 125 GiB RAM, 687 GB free on `/mydata`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Partly → Met | 4 × 384 MiB with ≈ 2× reallocation peaks ≈ 3 GiB of direct memory at the filed `HBASE_OFFHEAPSIZE=3G` → **A3** 6G (the run's sampler peak was 2984 MiB above baseline). Unit 4 × 160 MiB (peak 1256 MiB) fits the fork's 1956 MiB direct limit. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `NettyRpcFrameDecoder.java:52-55, 58-104, 106-155`; `NettyServerRpcConnection.java:72-78, 80-95`; `NettyRpcServer.java:143-200, 290-317`; `NettyRpcServerPreambleHandler.java:58-97`; `RpcServer.java:181, 196, 206, 294`; `MetricsHBaseServer.java:147-148`; `ExceptionTrackingSourceImpl.java:157`; `TestRequestTooBigException.java`; pom `hbase-surefire.argLine` (`-Xmx2200m`). All as cited. |

**Retained copies and noise counted before the freeze (A2, A4).** Per accepted connection: one cumulation buffer whose
capacity is F − 1 MiB rounded up to 4 MiB (= F for every F here: merge cumulator, `calculateNewCapacity` 4 MiB steps
above the 4 MiB threshold, reallocation frees the old buffer, huge buffers are unpooled and exact); read buffers ≤ 64 KiB
released after each merge; no request object (no frame completes). Unit instrument noise: none (`pinned` is exact; the
4 MiB chunks are excluded by construction). Cluster: + up to 4 × 4 MiB pool chunks for new event-loop arenas, +16 MiB other
native activity → upper edge 4F + 32 MiB; rejected peak < 64 MiB (K × 16 MiB). Transient reallocation peaks (≈ 2F per
connection) recorded only.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Unit runbook: no `mvn install` from the copy; test-compile + `mvn -pl hbase-server test`; unique server names; `hbase.netty.worker.count=8`; discarded warm-up | A1, 2026-12-08 (not committed by this session) | Shared `~/.m2`; servers leak their event-loop groups; first-case noise |
| 2 | Unit instrument `pinned()` instead of chunk-granular `used()`; retained copies; rejected = peak; client exception recorded only; verdict mapping | A2, 2026-12-08 | Instrument resolution (4 MiB per arena would read exactly 16 MiB on a rejected K = 4 cell); unambiguous readings |
| 3 | Cluster runbook: node distribution, `hbase-daemon.sh`, `HBASE_OFFHEAPSIZE=6G`, `DisabledRegionSplitPolicy`, sender to `$(hostname -f)`, internal classpath, client conf (rpc timeout 120 s, 3 retries) | A3, 2026-12-08 | ssh to localhost fails; RS binds to the host address; ≈ 3 GiB transient direct memory |
| 4 | Cluster bands: 4F + 32 MiB upper edge; rejected = sampler peak; RSS / BufferPool / client exception recorded only; verdict mapping | A4, 2026-12-08 | Pool chunks per arena; the filed diff of a rejected cell measured release |
| 5 | Analysis scripts frozen with known-answer tests | A5, 2026-12-08 | Pipeline-review rule |
| 6 | Stage 3: trace the Netty capacity rounding and pool-chunk granularity when banding an allocator metric | left for stage 3 | Recurring band error |

### 1.2 Analysis scripts at freeze

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `analysis/analyze_unit.py` | `7adb4984539fd0023c516e4f6769827f3474182381d6ef5d4db6597b5e97af4c` | `known-answer/unit/`: pass → Confirmed / Confirmed; flat → Not confirmed / Not confirmed; refute-buffered → Refuted / Refuted; band-miss → Not confirmed / Not confirmed; malformed-missing (garbage `O48-CASE`, a sender line quoting the WARN text, a marker line, a missing samples file) → Not confirmed / Not confirmed; boundary-refute (F = L + 1 held) → Refuted / Refuted; boundary-eq-rejected → Refuted / Refuted; full-set-missing → Not confirmed / Not confirmed (`known-answer/unit-results.txt`: 8 OK). End to end on the real instcheck: `run1/prefreeze/analyze-unit-instcheck.txt` (accepted Δ = 24.00 MiB, rejected peak 0.00 MiB, WARN 1, Confirmed subset; checked by hand against `lines.txt`, `warn.txt` and `samples/`) |
| `analysis/analyze_cluster.py` | `69a85ab8ad573f5c410e4ba122f7ab8ad9f58b0c1d8b1a2ddcf95c4373388242` | `known-answer/cluster/`: pass → Confirmed / Confirmed; flat → Not confirmed / Not confirmed; refute-buffered → Refuted / Refuted; refute-w1-above-ok → Refuted / Refuted; wrong-L-in-warn → Not confirmed / Not confirmed; nmt-missing-sampler-NA (no `nmt-diff.txt`, an all-NA sampler line) → Not confirmed / Not confirmed; full-set-missing → Not confirmed / Not confirmed (`known-answer/cluster-results.txt`: 7 OK). End to end on the real instcheck (`run1/prefreeze/analyze-cluster-instcheck.txt`): accepted F = 48 MiB K = 1 NMT +52.03 MiB (48 + one 4 MiB chunk), rejected F = 128 MiB peak +4.02 MiB, 1 WARN naming 134217728 / 67108864, W1 n = 66 → `RequestTooBigException`, 1 WARN 69207639 / 67108864; checked by hand against `nmt-diff.txt`, `sampler.txt`, `warn.txt`, `jmx-*.txt`. A first instcheck with hold 10 s (`run1/prefreeze/cluster-instcheck-hold10/`) put the diff after the hold; the script correctly failed C-hold/C-mem there, and the instcheck was repeated with the run's hold of 30 s |
| `analysis/known_answer_unit.py`, `analysis/known_answer_cluster.py` | `82062268…0d96`, `fe5a8d5d…0d07` (full in `run1/FREEZE.txt`) | generators of the inputs above |

**Agreement criteria** — not filled: no run 2 (§5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 (EST) | — |
| Node (CloudLab name and type) | `pc99` (`node4`, experiment `jason92-326665`), 32 cores, 125 GiB RAM; node lock held by the coordinator (`jingsong-hbase-s4 o48 …`), checked by every script | — |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | — |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | — |
| Ant (`ant -version`) | n/a — Maven 3.6.3 (online, `-Dhadoop.profile=3.0`) | — |
| Local source copy (from `systems/hbase/source/` at repository commit …) | `copy-source.sh` → `/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-run1/src` (rel/2.6.7) at HEAD `30de2bb38` (`run1/copy-source.log`); cluster from the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` copied into the run folder | — |
| Case-file commit / harness commit | case file at `30de2bb38` (as filed); frozen amended file sha256 `828a0ac1…95cd`; harness not committed (sha256 in `run1/FREEZE.txt`) | — |
| Storage for node data | `/mydata` (local, 687 GB free) | — |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-run1/` — trimmed after the run (source copy, distribution copy, HBase data dirs and pid dirs deleted; logs, conf, harness, surefire output and readings kept): **4.5 MB**; nothing running (no java, no listener on 2181/16000/16010/16020/16030, no helper process) | — |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | pre-freeze instcheck | B3c W2 command | `SlowFrameSender localhost 16020` → `Connection refused`: the RS binds to `198.22.255.110:16020` (`run1/prefreeze/aborted-instcheck2.log`) | connect to `$(hostname -f)` | A3, 2026-12-08, before the freeze | not committed by this session |
| 2 | pre-freeze instcheck (harness) | B3e step 2 | the status wait used `grep -q` inside a `pipefail` pipe and never matched (`aborted-instcheck1.log`); `grep -c … || echo 0` printed two lines | harness fixes before the freeze (no change to the design) | 2026-12-08 | — |
| 3 | pre-freeze instcheck (harness) | instcheck spec | the first cluster instcheck used hold 10 s, so the diff (15 s after ready) fell after the hold (`cluster-instcheck-hold10/`) | instcheck repeated with hold 30 s, as in the run | 2026-12-08 | — |

No defect in run 1.

## 4. Run 1

**Scope:** unit tier, all 14 cases + warm-up; cluster tier, three sessions (L = 64 MiB, default, 1 GiB), 9 W2 runs and 5 W1
puts. **Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-run.log`; analysis outputs
`run1/unit/analyze-unit.txt`, `run1/cluster/analyze-cluster.txt`.

### 4.1 Readings

**Unit tier** (`run1/unit/analyze-unit.txt` from `lines.txt`, `warn.txt`, `samples/case-<idx>.csv`; Δ = `pinned` reading − baseline; baseline 0.00 MiB in every case; surefire: Tests run 1, Failures 0, Errors 0, `run1/unit/surefire-summary.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| L = 32 MiB, F = 24 MiB, K = 4 (accepted) | plateau Δ = **96.00 MiB** ∈ [92, 112]; 4 × holding; 0 WARN; ΔRTB 0 — PASS | `run1/unit/analyze-unit.txt` case 1 |
| L = 32 MiB, F = 48 / 96 / 160 MiB (rejected) | peak Δ = **0.01 / 0.00 / 0.00 MiB** < 16; 4 WARN each naming (F, 33554432); ΔRTB 4; every connection got `RequestTooBigException` then a reset after 0.75–2.44 MiB written; none held — PASS | cases 2–4, `run1/unit/warn.txt` |
| L = 128 MiB, F = 24 / 48 / 96 MiB (accepted) | Δ = **96.00 / 192.00 / 384.00 MiB** in [92,112] / [188,208] / [380,400] — PASS | cases 5–7 |
| L = 128 MiB, F = 160 MiB (rejected) | peak Δ = **0.00 MiB**; 4 WARN (167772160, 134217728); ΔRTB 4 — PASS | case 8 |
| L = 1 GiB, F = 24 / 48 / 96 / 160 MiB (lifted limit) | Δ = **96.00 / 192.00 / 384.00 / 640.00 MiB**, all in band, 0 WARN — PASS | cases 9–12 |
| Boundary L = 32 MiB, K = 1: F = 33554432 / 33554433 | F = L held, Δ = **32.00 MiB** ∈ [31, 36], 0 WARN; F = L + 1 rejected, peak Δ 0.00 MiB, 1 WARN, ΔRTB 1 — PASS | cases 13–14 |
| Recorded: `used()` (chunk-granular) | accepted Δ = K·F + 16 MiB (K = 4) / + 4 MiB (K = 1); rejected peak exactly 16.00 / 4.00 MiB, which would have sat on the filed "< 16" / "< 4" edges | `analyze-unit.txt` |
| Recorded: transient peaks | `pinned` peaks 336 / 752 / 1256 MiB for held 192 / 384 / 640 MiB (≈ 2× during reallocation); all `pinned` back to 0 after stop | `samples/case-6,7,12.csv`, `O48-STOPPED` lines |
| Recorded: instrument check | `O48-KA`: 2 KiB → pinned +2048, used +4194304; 24 MiB → both +25165824; chunk 4194304; 64 direct arenas; fork max direct 2051014656 B | `run1/unit/lines.txt` |

**Cluster tier** (`run1/cluster/analyze-cluster.txt`; RS `MaxDirectMemorySize=6442450944`, NMT summary on, in every session, `run1/cluster/*/start.txt`)

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 64 MiB | W2 F = 48 MiB (accepted) | NMT `Internal` diff; hold; WARN; ΔRTB | **+208.07 MiB** ∈ [188, 224]; 4 × holding at the diff; 0; 0 — PASS | `run1/cluster/L64/w2-F48/` |
| 64 MiB | W2 F = 128 / 384 MiB (rejected) | sampler `Internal` peak; WARN; ΔRTB; connections | **+16.02 / +16.04 MiB** < 64; 4 WARN (F, 67108864); +4; all reset after 2.44 / 0.31–0.38 MiB, none held, no response reached the raw sender — PASS | `L64/w2-F128/`, `L64/w2-F384/` (`warn.txt`, `sender.out`, `jmx-*.txt`), `L64/sampler.txt` |
| 64 MiB | W1 n = 62 / 66 | put result; WARN; ΔRTB | OK (3.4 s, receivedBytes +62.00 MiB) / FAIL `RequestTooBigException` in 0.81 s, 1 WARN (69207639, 67108864), ΔRTB 1 — PASS | `L64/w1-n62/`, `L64/w1-n66/` |
| default (256 MiB) | W2 F = 48 / 128 MiB (accepted) | NMT diff | **+208.06 / +528.02 MiB** ∈ [188, 224] / [508, 544]; 0 WARN; ΔRTB 0 — PASS | `Ldef/w2-F48/`, `Ldef/w2-F128/` |
| default | W2 F = 384 MiB (rejected) | sampler peak; WARN; ΔRTB | **+16.04 MiB**; 4 WARN (402653184, 268435456); +4 — PASS | `Ldef/w2-F384/` |
| default | W1 n = 254 / 258 | put result; WARN | OK (6.4 s, +254.01 MiB received) / FAIL `RequestTooBigException` 0.90 s, 1 WARN (270538809, 268435456), ΔRTB 1 — PASS | `Ldef/w1-n254/`, `Ldef/w1-n258/` |
| 1 GiB (lifted limit) | W2 F = 48 / 128 / 384 MiB (all accepted) | NMT diff | **+208.04 / +528.05 / +1552.02 MiB** ∈ [188, 224] / [508, 544] / [1532, 1568]; 0 WARN; ΔRTB 0 — PASS | `L1G/w2-F*/` |
| 1 GiB | W1 n = 258 | put result | OK (7.3 s, receivedBytes +258.01 MiB), 0 WARN — PASS | `L1G/w1-n258/` |
| all | recorded only | sampler `Internal` peak during accepted sends; RSS | peaks +224–228 / +712–752 / +2984 MiB for 4 × 48 / 128 / 384 MiB (≈ 2× held during reallocation); RS VmRSS max 1,769,304 / 1,612,852 / 3,296,080 kB per session (L64 / Ldef / L1G) | `*/sampler.txt` |

### 4.2 Conclusion and logic

1. **Validity** — both tiers valid. Unit: every server was a `NettyRpcServer` with a fresh `MeteredPooledAllocator`
   (`O48-SERVER … netty=true freshAllocator=true maxRequestSize=<L>`) [observed: `run1/unit/lines.txt`]; the frames reached
   the decoder (WARN lines carry each F and L; accepted cases held exactly K·F) [observed: `warn.txt`, `analyze-unit.txt`];
   no frame completed (`dReceivedBytes` = 367 B per connection = the connection header) [observed: `lines.txt`]. Cluster: each
   session's site file had the intended L [observed: `*/hbase-site.xml`], the WARN lines name that L [observed:
   `*/w*/warn.txt`], `MaxDirectMemorySize=6G` and NMT were on [observed: `*/start.txt`], every accepted diff was taken inside
   all four holds [observed: `L1G/w2-F384/times.txt`, `sender.out`; checked by C-hold for all runs], no
   `OutOfDirectMemoryError` or unexpected exception in the RS log [observed: `*/rs-log-excerpt.txt` holds only the JVM argument lines and the WARN lines].
2. **Readings** — nothing contradicts another. Two recorded-only observations: (a) the raw sender got the
   `RequestTooBigException` response in the unit tier but no response in the cluster tier (connection reset first)
   [observed: `run1/unit/analyze-unit.txt` vs `run1/cluster/L64/w2-F128/sender.out`], which A2 anticipated; the HBase client
   (W1) did receive `RequestTooBigException` [observed: `*/w1-n66|n258/put.out`]. (b) Transient peaks of ≈ 2× the held bytes
   during cumulation growth [observed: `samples/case-12.csv`, `L1G/sampler.txt`].
3. **Matched row** — B2g "Rejected cells: Δ < 16 MiB and an exception or close; accepted cells: Δ within band → Claim
   confirmed: per-request buffering follows L", together with the lifted-limit row "F = 160 MiB flat under L = 128 but
   Δ ≈ 640 MiB under L = 1 GiB" (0.00 vs 640.00 MiB) [observed: `analyze-unit.txt` cases 8, 12]. B3g "Rejected cells
   < 64 MiB, accepted cells within band, same F flips with L → Claim confirmed on real daemons": F = 128 MiB +16.02 MiB at
   64 MiB vs +528.02 / +528.05 MiB at default / 1 GiB; F = 384 MiB +16.04 MiB at 64 MiB and default vs +1552.02 MiB at 1 GiB
   [observed: `analyze-cluster.txt`].
4. **Excluded rows** — Unit: "F > L with Δ ≥ K×F/2" (Refuted) — largest rejected peak 0.01 MiB vs ≥ 96 MiB; "accepted cases
   do not move" — smallest accepted Δ 32.00 MiB (K = 1) / 96.00 MiB (K = 4); "F = L rejected / F = L+1 accepted" — the
   opposite was observed (case 13 held, case 14 rejected); "rejected with close but no RTB response" — every unit connection
   got the response. Cluster: "rejected Δ ≥ 2 × F" (Refuted) — max 16.04 MiB vs ≥ 256 MiB; "accepted flat" — min 208.04 MiB;
   "WARN's L differs" — every WARN names the configured L; "W1 above-L put succeeds" (Refuted) — both above-L puts failed;
   "K × F without limit across K" — expected, not a failure (aggregate outside the key).
5. **Observed vs. inferred** — inferred: (i) that the NMT `Internal` delta is the cumulation buffers [inferred: it equals
   4F + 16 MiB exactly in every accepted run, returns to baseline + chunks after the close, and the unit tier's private
   allocator shows the same 4F from the buffers themselves]; (ii) that the extra +16 MiB (cluster) / +16 MiB `used` (unit)
   are 4 MiB pool chunks for new arenas [inferred: `O48-KA` shows a 2 KiB buffer costs a 4 MiB chunk; the rejected runs, whose
   connections allocate only first read buffers, show exactly +16.02–16.04 MiB].
6. **Deviations and gaps** — the amendments A1–A5 (before the freeze); the optional `update_config` demonstration was not
   run (the restart requirement is from source, A1 of the case); the unit tier has no default-L arm (the file's B2b has none;
   the cluster covers the default); SimpleRpcServer and SASL paths not exercised (outside the file's scope).
7. **Core question** — Yes. Server memory per incoming request frame followed L: frames declaring F ≤ L were buffered
   (exactly F per connection; parts 1, 3), frames declaring F > L were never buffered (≤ 0.01 MiB unit, ≤ 16.04 MiB of pool
   chunks cluster) while the disallow branch fired with both operands logged and counted (parts 1, 3), and the same F flipped
   from rejected to buffered when L was raised (lifted-limit row and session; part 3). The key caps per-connection,
   per-request buffering; it does not bound the aggregate over connections (4 × 384 MiB held at L = 1 GiB).

**Conclusion (one line):** B2g "rejected Δ < 16 MiB, accepted Δ within band" with the lifted-limit row — **confirmed**;
B3g "rejected < 64 MiB, accepted within band, same F flips with L" — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/lines.txt` (`O48-SERVER` lines: 15 × `netty=true freshAllocator=true`, `maxRequestSize` = case L), `run1/cluster/*/hbase-site.xml`, `*/start.txt` (MaxDirect 6442450944, NMT summary), `L1G/w2-F384/times.txt` (t_diff 1796780077701 inside holds 1796780062041–1796780092633 from `sender.out`), `*/rs-log-excerpt.txt` (only JVM-argument and WARN lines). |
| 2. Readings | yes | `L64/w2-F128/sender.out`: 4 × `write failed after 2555904 body bytes … Connection reset`, no response line; `run1/unit/lines.txt` case 2: response `RequestTooBigException` then reset. `samples/case-12.csv` peak 1256.2 MiB. |
| 3. Matched row | yes | `analyze-unit.txt` (14 PASS, verdict line) and `analyze-cluster.txt` (14 PASS); spot-checked raw: `L1G/w2-F384/nmt-diff.txt` `Internal … committed=1648311KB +1589272KB` (= 1552.02 MiB); `Ldef/w2-F384/jmx-before/after.txt` requestTooBig 0 → 4; `L64/w2-F128/warn.txt` 4 lines "134217728 … max allowed 67108864"; `run1/unit/warn.txt` 4 lines "50331648 … 33554432". |
| 4. Excluded rows | yes | Every Refuted row checked against the same files; the boundary pair re-read in `lines.txt` (case 13 `holding`, case 14 response + reset). |
| 5. Observed vs. inferred | yes | The two inferences rest on exact repeats (+16.02–16.04 MiB on every rejected cluster run; `used` − `pinned` = 16 MiB on every K = 4 unit case) and on the pre-freeze known-answer check. Neither is needed for the verdict: the banded unit instrument (`pinned`) sees the buffers directly. |
| 6. Deviations and gaps | yes | No step skipped after the freeze; the gaps do not touch the claim (B1). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob (accepted Δ = K·F only when F ≤ L) + direct disallow evidence (WARN with operands, requestTooBig = K, connection closed before the body) + lifted-limit control, as B1/B2g/B3g require. |

### 5.2 Run 2?

**No** — 2026-12-08. Both tiers rest on observed, exactly repeated readings with the disallow branch logged per frame;
no self-check part is open, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers Confirmed).

**Claim tested:** On a Netty RPC server, the bytes the server buffers for one incoming request frame on one connection follow
`hbase.ipc.max.request.size` = L: a frame declaring F ≤ L is accumulated (memory rises by about F per connection); a frame
declaring F > L is never accumulated (memory rises by less than 4 MiB per connection) and the connection is closed (the
client-visible exception recorded only, A2). Raising L above F makes the same F accumulate.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps**: B2g "rejected cells Δ < 16 MiB with an exception or close; accepted cells within band" + lifted-limit row (F = 160 MiB: 0.00 MiB at L = 128 MiB, 640.00 MiB at 1 GiB) + boundary (F = L held 32.00 MiB, F = L + 1 rejected) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps**: B3g "rejected < 64 MiB, accepted within band, same F flips with L" (F = 384 MiB: +16.04 MiB at 64 MiB and default, +1552.02 MiB at 1 GiB); W1 above-L puts rejected with `RequestTooBigException`, n = 258 accepted at 1 GiB | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); the accepted cells and the lifted-limit row/session moved the
instruments as predicted.

**Recorded findings beyond the verdict** (not claims of this file): the cap is per connection, so 4 connections held
4 × 384 MiB = 1.5 GiB of direct memory at L = 1 GiB; growing the cumulation in 4 MiB reallocate-and-copy steps briefly
doubles the footprint (RS direct peak +2984 MiB for 1552 MiB held), so the filed `HBASE_OFFHEAPSIZE=3G` would have been
marginal; with the RS closing a rejected connection while request bytes still arrive, a raw client received a reset instead
of the `RequestTooBigException` response (the HBase client did receive it in all three rejected puts).

**Feedback filed:** the case file's section D "Stage-4 feedback" is filled in `case-amended.md` (amendments A1–A5 next to
the text they change); filing into the repository and `_INDEX.md` (sha256 `828a0ac1…95cd`) is left to the coordinator.
