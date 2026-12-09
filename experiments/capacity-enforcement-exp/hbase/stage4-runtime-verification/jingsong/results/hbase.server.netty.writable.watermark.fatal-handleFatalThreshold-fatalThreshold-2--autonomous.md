# hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous — stage-4 results  <!-- file: results/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous.md -->

> **Case:** [`hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous.md)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-08)
>
> **Outcome class:** true positive — stage-3 estimate positive, and both tiers Confirmed — caps: unit peak = ceil(F/S′)·S′ ∈ [F, F+S′) at every F with direct memory released; cluster 18 / 21 closes at F + ≤ 25,744 B with heap and direct copies back to baseline, while F = 0 held 258 MB ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster);
> "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback section is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: [`hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous/run1/`](hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous/run1/).
Harness: [`../harness/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous/`](../harness/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous/).
Stage-4 session: one autonomous worker agent (queue order 50), node `pc99`, 2026-12-08 (EST; node shells MST).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository commit `30de2bb38`, sha256 `46fb98accb5831aef6bc147926e62496f11e8e8cb252e9dc21bd846aca19f1d7`. Frozen after amendments A1–A6 (2026-12-08): sha256 `3b7e0c252ed1635d7d40e82099e42e4396684a18f8ee1816d553347ff06f7287` (copy: `run1/case-amended.FROZEN.md`). |
| **Harness** | `harness/<stem>/`: `TestFatalWatermarkCap.java` (unit test, U1/U2/K5), `unit-run.sh`, `unit-parse.py`; `SlowReader.java`, `cluster-run.sh`, `cluster-seq.sh`, `cluster-parse.py`; `known-answer/` (inputs and outputs of both parsers). Not committed by this worker (the coordinator files them). |
| **Tiers and values** | Unit (B2): U1 F ∈ {0, 512 KiB, 4 MiB, 16 MiB, 32 MiB} × 3 repeats (+ one discarded warm-up arm), U2 F ∈ {0, 16 MiB} × 3, K5. Cluster (B3): F ∈ {0, 128 MiB, 32 MiB}, W = 256, 60-s SIGSTOP hold; plus one recorded-only arm with the default pooled Netty allocator, F = 32 MiB. |
| **Audit bottom line** | Ready after amendments — 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: bytes of responses queued in one channel's Netty outbound buffer (heap + direct). A6 adds the second (direct) copy the filed text did not count. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: 0, 512 KiB, 4, 16, 32 MiB; B3b: 0, 128 MiB, 32 MiB. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met after A3/A5 | Filed unit tier measured only the operand (gap named in B2d); A3 adds server-side direct memory (`pinnedDirectMemory` of an isolated server allocator). Cluster: live `[B` (heap copy) + NMT `Internal` (direct copy) with an unpooled RPC allocator (A4/A5); the filed design measured heap only. |
| A. Core question | usage driven to the limit and past it | Met | U1 F = 0 holds 64 responses (≈ 67 MB) > every F; cluster W = 256 ≈ 256 MiB > 128 MiB; the F = 0 arms are the positive controls. |
| B. Logic | each step says what it establishes | Met | B2e/B2h, B3e/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met after A3/A5 | Exact unit numbers (ceil(F/S')·S') existed; the operand per message lacked Netty's 96-B entry overhead and the task estimate (A6); cluster bands lacked allowances and the steady-state closes (A5). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met after A3/A5 | Missing rows: several closes per arm (steady state already reaching F), memory released vs. allocator-retained; the verdict rules of A3/A5 map every band failure to a row. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Peak = ceil(F/S')·S' per F; disallow evidence = WARN line + `maxOutboundBytesExceeded` + the rejected write's `before`. |
| B. Logic | alternative explanations and their controls | Met | F = 0 arms (same workload), exact in-loop sampling (U1), real TCP backpressure (U2), DisabledRegionSplitPolicy and one connection (cluster). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f, B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met after A1/A4 | Missing: call-queue length for `FifoRpcScheduler(conf,1)` (10), surefire class timeout, pseudo-distributed start without ssh, G1 flag conflict, sampling schedule. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after A1–A5 | As above; the U1 wait "until the latch reaches 64" cannot finish for F > 0 (unread requests never answer): replaced by client completions + 2 s quiet. |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met after A2 | The echo workload as written crashed the JVM (use-after-free of the request buffer, A2). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Pre-freeze check: U1 F = 0 64 × S' = 67,144,000; cluster W = 64 steady state 56.6 MB pending (so W = 256 reaches ≈ 4×). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `NettyRpcServerChannelWritabilityHandler.java:63-108`, `NettyRpcServer.java:127-129,160-217,252-262,498-511`, `NettyUnsafeUtils.java:44-60`, `NettyRpcServerResponseEncoder.java:43-57`, `ServerCall.java:161-170,307-322`, `CallRunner.java:154-161`, Netty 4.1.131 bytecode (entry overhead 96, task overhead 32, `filterOutboundMessage`). |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Raise the unit server's call-queue length; own event-loop group per server; isolated server allocator; two surefire invocations (6-min Medium class timeout) | A1, 2026-12-08 (not committed by this worker) | Needed for a valid F = 0 control and a memory reading |
| 2 | Echo server-made cells, no request cells | A2, 2026-12-08 | The filed workload crashes the JVM (use-after-free) |
| 3 | Exact unit bands incl. Netty's 96-B entry overhead, U1 wait rule, memory bands M1/M2, verdict rule | A3, 2026-12-08 | Unambiguous pass/fail before any reading |
| 4 | Cluster runbook as executed (daemons, G1, NMT, table split policy, warm-up arm, schedule) and unpooled RPC allocator | A4, 2026-12-08 | Runnable on these nodes; direct memory measurable |
| 5 | Cluster bands with allowances; ≥ 1 close instead of exactly one; verdict rule | A5, 2026-12-08 | Steady state reaches F before the SIGSTOP (pre-freeze check) |
| 6 | Count both retained copies (heap original + transport's direct copy) and Netty's per-entry/per-task estimates | A6, 2026-12-08 | "Count every retained copy" lesson |
| 7 | Stage 3: note that the default pooled Netty allocator keeps released chunks per event-loop arena, so process direct memory is not bounded by F under reconnect churn | left for stage 3 (finding, section D) | Changes the resource story, not this claim's bands |

**Pre-freeze instrument checks (not run-1 evidence; kept in `harness/known-answer/` and the run folder `instcheck/`).**
(1) Unit harness, first try with the filed echo workload: surefire JVM crashed (SIGSEGV in `Unsafe.copyMemory` under
`CellBlockBuilder.encodeCellsTo`, `hs_err_pid4070270.log`) → A2. (2) Unit dev runs with A2 (U1 F = 0 and 4 MiB, one
repeat; U2 F = 0 and 16 MiB, one repeat): both parsers' end-to-end inputs; every band read the value from where the
system writes it (S4 lines, the handler's WARN line in the surefire output). (3) Cluster check, W = 64, F = 0 and
16 MiB, default pooled RPC allocator (`ic-*`): steady state already held 56.6 MB of pending responses (so closes recur
before the SIGSTOP at F > 0: 77 closes at 16 MiB), and the Netty pool kept released chunks (+32 MiB after the F = 0
kill, +373 MiB NMT `Internal` at F = 16 MiB with reconnect churn) → A4/A5 (unpooled allocator, ≥ 1 close). (4) The same
with `unpooled` (`ic2-*`): every A5 band passed on real output (`instcheck/ic2-parse.txt`). No band was moved after the
freeze; the freeze precedes every run-1 reading (freeze 21:04:27 EST, `run1/freeze-time.txt`; first run-1 surefire
start 19:04:34 MST = 21:04:34 EST, `unit-u1-mvn-tail.txt` / `mvn.log` on the node).

**Analysis scripts at freeze** (sha256 at 2026-12-08 21:04 EST, `run1/harness-sha256-at-freeze.txt`; the two
analysis scripts and the test class unchanged afterwards; `cluster-run.sh`, a collection script, changed once by the
runbook fix D1, §3):

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `unit-parse.py` | `591a9d4a8aebb38ab282ea2e9a86ae334a04659e137ddac5c4a90b105ad0c301` | `ka1-u1-pass` → Confirmed / Confirmed; `ka2-u1-refute` (5th write accepted at `before` ≥ F, no close) → Refuted / Refuted; `ka3-malformed-missing` (bad `F=abc` line, an echoed source line and a log line containing "S4 SUMMARY" mid-line, one run missing) → Partial, 1 MALFORMED, mid-line text ignored / same; `ka4-empty` (no readings) → Not confirmed / Not confirmed; `ka5-u2-pass` → Confirmed / Confirmed; `ka6-u2-refute` (WARN value ≥ F + S' + tasks) → Refuted / Refuted; real pre-freeze outputs `dev2-u1`, `dev3-u2` excerpts → Confirmed / Confirmed (`ka-unit-results.txt`, `real-instcheck-unit-results.txt`) |
| `cluster-parse.py` | `87d942caf25a46e910b0759a7dbb5a13c390a12f2cf763f7c6c4d9e21d269571` | `known-answer/cluster/make-ka.py` arms: pass set (incl. one empty JMX read, skipped) → Confirmed / Confirmed; F = 32 MiB operand 200 MiB with no close → Refuted / Refuted; garbled WARN line + missing histogram → Partial (MALFORMED + MISSING) / same; F = 0 plateau below U(128 MiB) → Partial / Partial; absent arm dir → Not confirmed / Not confirmed (`ka-cluster-results.txt`); real pre-freeze output `ic` (pooled) → the two release bands fail as observed, `ic2` (unpooled, `--w 64 --plateau-min U(16 MiB)`) → Confirmed / Confirmed |
| `TestFatalWatermarkCap.java` (prints the raw S4 lines) | `421b882311c1b8dfbc04adf086fabaf3d82e0ab7a964e728292553c784fcce78` | exercised by the dev runs above |
| `unit-run.sh`, `cluster-run.sh`, `cluster-seq.sh`, `SlowReader.java` | `c8fb1cfa…`, `e172d949…`, `75a84975…`, `eaf1d03c…` (full values in `harness-sha256-at-freeze.txt`) | exercised by the dev / ic / ic2 runs |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 (EST; node shells print MST, EST − 2 h) | not done |
| Node (CloudLab name and type) | `pc99` (hostname `node4`, CloudLab UMass; one node, pseudo-distributed cluster) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`, set explicitly by `unit-run.sh` and `cluster-run.sh`; the node's default `java` is 11.0.33 and was not used) | |
| Maven (`mvn -v`) | Apache Maven 3.6.3 | |
| Local source copy | HBase `rel/2.6.7` copied by `copy-source.sh` to `$R/src` (deleted at the end); Netty from `hbase-shaded-netty` 4.1.14 (Netty 4.1.131) | |
| Case-file commit / harness commit | As-filed case at repository HEAD `30de2bb38` (sha256 `46fb98ac…f1d7`); frozen `case-amended.md` sha256 `3b7e0c252ed1635d7d40e82099e42e4396684a18f8ee1816d553347ff06f7287`; harness not committed by this worker (files in `harness/`) | |
| Storage for node data | `/mydata` (local LVM, 753 GB, 4 % used) | |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2-run1/` (`$R`): `unit/<label>/` (surefire reports, `mvn.log`), `arms/<arm>/` (arm.log, jmx.txt, reader.out), `logs/` (master, RS — gzipped —, ZK, `rs-gc.log`), `conf/`, `harness/`. Trimmed to 3.4 MB (src, distribution copy, root/wal/zk/tmp deleted) | |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | 1 (cluster tier, first attempt, arm F = 0) | B3e step 6–7 as amended in A4 (stop window readings at STOP + 20/30/40/50 s, kill after STOP + 60 s) | `cluster-run.sh` took the first stop-window reading at STOP + 10 s and labelled it "stop+20", so every later label was 10 s early and the kill came at STOP + 52 s instead of ≈ 64 s. The script did not do what the frozen A4 text says; the case file and every band were right. | Script fixed to wait 20 s before the first reading (`cluster-run.sh` sha256 `e172d949…` at freeze → `06c7e91a…` after); the attempt was stopped cleanly, its data renamed `r1a-*-aborted` (kept, recorded only: its F = 0 bands also pass, `run1/cluster-r1a-F0-aborted/parse-recorded-only.txt`), and the whole cluster tier restarted from its first arm. No analysis script changed. | Runbook defect, §9a unchanged → fix and restart (2026-12-08); listed as an owner call for visibility | none (case file unchanged; the harness file is filed by the coordinator) |

## 4. Run 1

**Scope:** unit tier U1 (F ∈ {0, 512 KiB, 4 MiB, 16 MiB, 32 MiB} × 3 repeats after one discarded warm-up arm), U2
(F ∈ {0, 16 MiB} × 3), K5; cluster tier F ∈ {0, 128 MiB, 32 MiB}, W = 256, 60-s SIGSTOP hold, unpooled RPC
allocator; plus one recorded-only arm with the pooled allocator at F = 32 MiB. K4 not run (A4). **Command log:**
`hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous/run1/` —
`unit-u1-mvn-tail.txt`, `unit-u2-mvn-tail.txt`, `cluster-r1-seq.log`, `cluster-r1pooled-seq.log`, each arm's `arm.log`.

### 4.1 Readings

**Unit tier** (`S'` = 1,049,125 B in every run, band [1,049,104, 1,049,168]; `unit-u1-parse.txt` 123 bands PASS, `unit-u2-parse.txt` 27 bands PASS)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U1 F = 0 (×3) | accepted 64; peak 67,144,000 = 64·S' (×3 identical); counter 0; no WARN; 64 calls succeed; server `pinnedDirectMemory` +83,886,080 (= 64 × 1,310,720, ≥ 67,137,856) | `run1/unit-u1-parse.txt`, `run1/unit-u1-output.excerpt.txt` |
| U1 F = 512 KiB (×3) | accepted 1; peak 1,049,125 ∈ [F, F+S'); rejected write's `before` = WARN value = 1,049,125; counter 1; 64 calls fail; pinned end − start = 0 | same |
| U1 F = 4 MiB (×3) | accepted 4; peak 4,196,500 = 4·S' ∈ [4,194,304, 5,243,429); WARN = peak; counter 1; 64 fail; pinned released (0) | same |
| U1 F = 16 MiB (×3) | accepted 16; peak 16,786,000 ∈ [F, F+S'); WARN = peak; counter 1; 64 fail; pinned released | same |
| U1 F = 32 MiB (×3) | accepted 32; peak 33,572,000 ∈ [F, F+S'); WARN = peak; counter 1; 64 fail; pinned released | same |
| U1 after close | every later write reads before = after = 0 (closed channel) in all 12 F > 0 runs | `run1/unit-u1-parse.txt` (U1-after) |
| U2 F = 0 (×3, real TCP backpressure) | max sampled operand 65,045,750 (×3) ≥ 62,686,208; counter 0, no WARN; 64 calls succeed after the gate opens | `run1/unit-u2-parse.txt`, `run1/unit-u2-output.excerpt.txt` |
| U2 F = 16 MiB (×3) | one WARN each: 16,786,000 / 16,786,440 / 16,786,160 ∈ [F, 17,828,944); max 10-ms sample 10.49–12.59 MB; counter 1; last hold sample 0; 64 fail; pinned released (0) | same |
| K5 (low 8 MiB, high 16 MiB, fatal 16 MiB) | `getWriteBufferFatalThreshold()` = 0 after construction; WARN "…16777216, which is lower than the hbase.server.netty.writable.watermark.high value of 16777216, ignoring." present | `run1/unit-u1-parse.txt` (K5), `run1/unit-u1-output.excerpt.txt` |
| Build / test status | both invocations BUILD SUCCESS, `Tests run: 1, Failures: 0, Errors: 0`; first surefire start 19:04:34 MST = 21:04:34 EST, after the freeze (21:04:27 EST) | `run1/unit-u1-mvn-tail.txt`, `run1/unit-u2-mvn-tail.txt`, `run1/freeze-time.txt` |

**Cluster tier** (`cluster-parse.py` on the three frozen arms: 15 bands PASS, `run1/cluster-parse.txt`; `S_c` bound U(F) = F + 1,059,041)

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| F = 0 | control | fatal WARN lines / `maxOutboundBytesExceeded` | 0 / 0 | `run1/cluster-r1-F0/arm.log`, `jmx.txt` |
| F = 0 | control | `nettyMaxPendingOutboundBytes` in [STOP+15 s, KILL) | 257,985,612 at every sample (≥ 135,276,769) | `run1/cluster-r1-F0/jmx.txt` |
| F = 0 | control | live `[B` − idle2 at STOP+30/40/50 | 257,985,888 (×3) ≥ 0.85 × 257,985,612 | `run1/cluster-r1-F0/arm.log` |
| F = 0 | control | NMT `Internal` − idle at STOP+30/40/50 | 258,113,536 (×3) | same |
| F = 0 | control | after kill: Δ`[B` / ΔInternal | 16,728 B / 164,864 B (≤ 16 MiB / 12 MiB) | same |
| F = 128 MiB | A | fatal WARN lines (value − F) / counter | 18 closes, +19,008 … +25,744 B (all < 1,059,041); counter 18 = WARN lines; all closes during the 20-s steady state, the last at STOP − 2.0 s | `run1/cluster-r1-F134217728/arm.log`, `jmx.txt` |
| F = 128 MiB | A | max `nettyMaxPendingOutboundBytes` | 0 at all 103 samples (< U(F); see §4.2 part 2) | `run1/cluster-r1-F134217728/jmx.txt` |
| F = 128 MiB | A | Δ`[B` / ΔInternal at STOP+30/40/50 | 296,496 B / 495,616 B (×3) | `run1/cluster-r1-F134217728/arm.log` |
| F = 128 MiB | A | client | 4,638 failed gets by the STOP (`RetriesExhaustedException … ConnectionClosedException`) | `run1/cluster-r1-F134217728/reader-excerpt.txt` |
| F = 32 MiB | B | fatal WARN lines (value − F) / counter | 21 closes, +4,752 … +12,656 B; counter 21; the last at STOP − 0.9 s | `run1/cluster-r1-F33554432/arm.log`, `jmx.txt` |
| F = 32 MiB | B | max `nettyMaxPendingOutboundBytes` | 0 at all 103 samples | `run1/cluster-r1-F33554432/jmx.txt` |
| F = 32 MiB | B | Δ`[B` / ΔInternal at STOP+30/40/50 | 345,888 B / 198,656 B (×3) | `run1/cluster-r1-F33554432/arm.log` |
| F = 32 MiB | C (recorded only, pooled allocator) | WARN / counter / Δ`[B` / ΔInternal | 27 closes, all in [F, U(F)); counter 27; Δ`[B` 444,720 B; ΔInternal 218,512,384 B (the pool keeps released chunks; this arm has no band) | `run1/cluster-r1pooled-F33554432/arm.log`, `run1/cluster-r1pooled-parse.txt` |

### 4.2 Conclusion and logic

1. **Validity.** The limit was reached and passed at both tiers: U1 F = 0 held 64·S' = 67,144,000 B > every F
   [observed: `run1/unit-u1-parse.txt`]; U2 F = 0 held 65,045,750 B over real TCP [observed: `run1/unit-u2-parse.txt`];
   cluster F = 0 held 257,985,612 B > 128 MiB for the whole window [observed: `run1/cluster-parse.txt`]. Hold-fixed
   settings: watermarks low/high off and one client connection (`hbase-site.xml` in `$R/conf`, `numOpenConnections` 2
   before the reader, 3 while it runs, so the reader adds exactly one connection) [observed: `run1/cluster-r1-F0/jmx.txt`]; unpooled RPC allocator [observed:
   `$R/conf/hbase-site.xml` via `cluster-run.sh write_site`; recorded in `run1/cluster-r1-seq.log`]; the unit runs used
   `hbase.netty.worker.count=1`, call-queue length 1000 and the isolated server allocator (A1) [observed:
   `harness/TestFatalWatermarkCap.java`, `run1/unit-u1-output.excerpt.txt`]. Valid.
2. **Readings.** (a) In the F > 0 cluster arms the JMX operand read 0 at every 1-s sample [observed: `jmx.txt`]:
   the metric is cached for 10 s and each over-F connection lived only ≈ 0.1–2 s before its close, so the band
   "max operand < U(F)" passed without information; the exact operand comes from the 18 + 21 WARN values (the value
   `handleFatalThreshold` compared, at the moment of the close) [inferred: 10-s JMX cache (B3d), close spacing in
   `arm.log`]. (b) Closes recurred during steady state instead of once after the STOP, as A5 anticipated from the
   pre-freeze check; after the STOP no further close happened and the RS held < 0.5 MB for the stopped client
   [observed: `arm.log` WARN times vs. `STOP sent`; Δ`[B`, ΔInternal]. (c) The U2 F = 16 MiB 10-ms samples peaked at
   10.5–12.6 MB, below F: the sampler missed the moment before each close, which the band allows (A3) [observed:
   `unit-u2-parse.txt`]. No reading contradicts another.
3. **Matched row.** Unit B2g: "F>0: peak in [F, F+S), counter 1, pending 0 after close — claim confirmed: the check
   caps the per-channel operand at F + one response" — peaks ceil(F/S')·S' ∈ [F, F+S') for all 4 F > 0 values × 3,
   counter 1, before = after = 0 after the close, direct memory released (M2) [observed: `unit-u1-parse.txt`]; U2
   WARN in [F, F+S'), counter 1, last sample 0 [observed: `unit-u2-parse.txt`]; F = 0 row "peak ≈ 64·S — positive
   control" [observed]. Cluster B3g as amended by A5: "F > 0: several closes, each in [F, U(F))" with heap back to
   baseline while the client is stopped, and "F=0: plateau P0 > F held 60 s" — 18 and 21 closes within F + 25,744 B,
   Δ`[B` ≤ 345,888 B and ΔInternal ≤ 495,616 B during the stop window, F = 0 plateau 257,985,612 B with heap and
   direct copies each ≈ P0 [observed: `run1/cluster-parse.txt`, arm logs].
4. **Excluded rows.** Unit "peak ≥ F+S or writes accepted while `before` ≥ F" (Refuted): every rejected write's
   `before` = peak < F + S', accepted = ceil(F/S') [observed]. "pending ≥ F but no close and counter 0" (Refuted):
   counter 1 in all 12 runs [observed]. "F=0 peak far below F" (inconclusive): 67.1 MB [observed]. "U2 WARN ≥ 16Mi+S"
   (Refuted): max 16,786,440 [observed]. "K5 threshold not 0": 0 [observed]. Cluster "operand or heap delta stays > F+S
   with no close" (Refuted): 18/21 closes, heap delta < 0.4 MB [observed]. "close happens but heap does not return to
   baseline" (Refuted for the resource): Δ`[B` and ΔInternal at STOP+30/40/50 within 16/12 MiB in both F > 0 arms
   [observed]; the pooled arm C shows a 218 MB direct residue, but A4/A5 made that arm recorded-only because the pool,
   not the channel, keeps it (§5 finding) [observed: `cluster-r1pooled-parse.txt`; inferred: pool retention, shown by
   the pre-freeze `instcheck/ic-parse.txt`]. "F=0: P0 < 128 MiB": 258 MB [observed]. K4 row: not run (A4).
5. **Observed vs. inferred.** The conclusion depends on: (i) the WARN value is the channel's pending bytes at the
   close (the handler logs the same `outboundBytes` it compares, `NettyRpcServerChannelWritabilityHandler.java:95-104`;
   confirmed at the unit tier, where WARN value = the in-loop `before` exactly); (ii) at the cluster tier the heap and
   direct memory held before each close was ≈ F — not read directly for F > 0, inferred from the F = 0 arm where
   Δ`[B` and ΔInternal each equal the operand within 0.1 %; (iii) the cluster JMX operand band carries no information
   (part 2a).
6. **Deviations and gaps.** D1 (§3): cluster tier restarted after a harness timing fix. The unit tier does not
   measure the heap copy (named in A3; the cluster tier does). The cluster F > 0 stop window shows memory already
   released (the last close came before the STOP), not a cap reached during the hold. K4 (per-connection scope) not
   run. The pooled default allocator is outside the bands (recorded-only arm C).
7. **Core question.** Usage follows the constraint: with F > 0 the bytes pending on one connection never exceeded F
   plus one response (unit: exactly ceil(F/S')·S'; cluster: ≤ F + 25,744 B over 39 closes), while the same workload
   with F = 0 held 64 responses (67 MB) in the unit test and 258 MB on the RegionServer (parts 1, 3). The constraint
   caps usage: at each close the connection's heap and direct response copies were released (unit M2; cluster
   Δ`[B`/ΔInternal ≤ 0.5 MB with the client stopped), following B1's logic steps: limit reached (part 1), close at
   [F, F+S) (part 3), memory released (parts 3–4).

**Conclusion (one line):** B2g/B3g "F>0: peak/closes in [F, F+S), counter = closes, memory released; F=0 plateau
above every F" — **confirmed** at both tiers.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/cluster-parse.txt` (C0-plateau min 257,985,612), `run1/unit-u1-parse.txt` (U1-peak F = 0 = 67,144,000 ×3), `run1/unit-u2-parse.txt` (plateau 65,045,750 ×3); `cluster-r1-F0/jmx.txt` shows `numOpenConnections` 2 before the reader, 3 from STOP − 10 s to the kill, 2 after it. |
| 2. Readings | yes | Re-read `cluster-r1-F134217728/jmx.txt`: every sample `nettyMaxPendingOutboundBytes` 0; `maxOutboundBytesExceeded` steps 0 → 5 → 18 at the 10-s refreshes (cache confirmed). WARN times in `arm.log` all precede `STOP sent` (1796782570.55). |
| 3. Matched row | yes | Re-read U1-peak/U1-rej/U1-memRel lines (e.g. F = 4 MiB: peak 4,196,500, rejBefore 4,196,500, WARN (4,196,500, 4,194,304), pinnedEnd − pinned0 = 0) and the cluster WARN lines (F = 128 MiB values 134,236,736 … 134,243,472). |
| 4. Excluded rows | yes | Every Refuted row of B2g/B3g is addressed in §4.2 part 4; `unit-*-parse.txt` show `fail=0 missing=0 malformed=0`. |
| 5. Observed vs. inferred | yes | Inference (i) checked against the unit runs (WARN = in-loop `before`, byte-exact); inference (ii) checked against F = 0 (Δ`[B` 257,985,888 vs. operand 257,985,612). |
| 6. Deviations and gaps | yes | D1 and its restart are in `run1/cluster-r1a-seq-aborted.log` / `cluster-r1-seq.log`; script sha change recorded in §3. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Follows B1's three falsifiers: no pending above F + S, a close whenever pending reached F (counter = WARN lines), memory released after the close. |

### 5.2 Run 2?

**No** — every part of §5.1 settles from run 1's raw files; the only inferred step the conclusion needs (heap ≈
operand before a close) is checked against the F = 0 arm, and neither tier refutes the case or shows a bypass.
Decided 2026-12-08.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** true positive (positive, caps).

**Claim tested (B1):** "With `hbase.server.netty.writable.watermark.fatal = F > 0` (watermarks off), the bytes of
not-yet-written responses held for one client connection never exceed `F + S`, where S is the largest single
response. When a write finds pending ≥ F, the connection is closed and the held response memory is released. With
F = 0, the same workload holds about N×S for that connection."

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — caps (B2g "F>0: peak in [F, F+S), counter 1, pending 0 after close"; 150/150 A3 bands) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | Confirmed — caps (B3g as amended by A5, "several closes, each in [F, U(F))", heap and direct released; 15/15 A5 bands) | caps | run 1 + self-check | 2026-12-08 |

**Feedback filed:** the case file's section D "Stage-4 feedback" filled in `case-amended.md` (2026-12-08; committed
by the coordinator); sections amended A1–A6 (2026-12-08, before the freeze).

**Findings beyond the verdict (for section D and the coordinator):**
- With the default pooled Netty allocator (`hbase.netty.rpcserver.allocator` unset), closing the connection releases
  the buffers to Netty's per-event-loop arenas, not to the OS: process direct memory (NMT `Internal`) stayed
  +218 MB after the closes at F = 32 MiB (arm C) and grew by +373 MiB with reconnect churn at F = 16 MiB
  (`instcheck/ic-parse.txt`). The per-connection cap holds; the process-level direct footprint is not bounded by F.
- `TestProtobufRpcServiceImpl.echo` returning the request's cells is a use-after-free under `NettyRpcServer`:
  `CallRunner` releases the request buffer (`call.cleanup()`, `CallRunner.java:156`) before `setResponse` (`:160`);
  with 1 MiB cells the surefire JVM crashed with SIGSEGV in `Unsafe.copyMemory` (pre-freeze, A2).
- Each pending response is held twice (the heap original until the write completes, plus the transport's pooled or
  unpooled direct copy, 1,310,720 B pooled run per 1 MiB response): about 2 × F of memory per connection at the cap,
  not F (A6; unit M1 83,886,080 B direct for 64 responses; cluster F = 0 Δ`[B` ≈ ΔInternal ≈ 258 MB).
- With a client slower than the RegionServer, steady state alone reaches F, so the server closes the connection
  every 0.1–2 s and the client sees `RetriesExhaustedException` (4,638 failed gets in 20 s at F = 128 MiB, W = 256).

## Owner ruling (2026-12-08, Jingsong)

runbook defect D1 accepted (stop-window readings 10 s early, cluster tier restarted, no band or analysis script changed) and the JMX operand band accepted as uninformative (10 s cache; the WARN log values decide); class true positive. Strict reading: unchanged (no band was missed). Rule for the paper (owner, 2026-12-08, review item 9): report both the strict (literal frozen result) and the lenient (accepted correction) counts.
