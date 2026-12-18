# Cassandra at the shipped default heap (TODO A17, W1)

*Started 2026-12-09 (Jingsong, owner go of 2026-12-09: "A17 补跑关键 Cassandra case"). Task:
[`paper/TODO-ATC27.md`](../../../../paper/TODO-ATC27.md) A17; column: [`paper/a11-columns/`](../../../../paper/a11-columns/).*

## Why

Cassandra 5.0.9 ships G1 (`conf/jvm11-server.options:63`), under which `cassandra-env.sh:51-56` resolves the heap to
min(½ RAM, **31,744 MiB**) and the direct-memory limit to half of that (15,872 MiB). On the 125 GiB pc nodes the shipped
heap is therefore 31,744 MiB. Until 2026-12-09 `experiments/measure-lib/systems.json` gave 15,872 MiB (the CMS cap), and
several cases ran their "default heap" arm at 15,872 MiB. Those readings are labelled "15,872 MiB only: below the shipped
default" in the A11 draft (`default-heap-draft.md`, column "Default run at"). This folder re-runs only the key cases at
the real shipped default.

## Which cases (key cases = upstream-report candidates and cases with an OOM read only at 15,872 MiB)

| Order | Case | Why it is key | Reading so far at the default | Node |
|---|---|---|---|---|
| 1 | B19 | first-wave report (security@) | OOM at 15,872 MiB only — that reading was stage 2's diagnostic `S_vm` arm (VM-limit error), not T2 (found by the re-run) | pc89 |
| 2 | B13 | first-wave report (security@) | OOM at 15,872 MiB only (direct endpoint) | pc91 |
| 3 | R22 | OOM read only at 15,872 MiB | OOM 3/3 at 15,872 MiB | pc89 |
| 4 | U15 | OOM read only at 15,872 MiB | OOM at 15,872 MiB | pc91 |
| 5 | B23 | OOM read only at 15,872 MiB | OOM 3/3 at 15,872 MiB | pc89 |
| 6 | B25 | OOM read only at 15,872 MiB | OOM up to 15,872 MiB | pc91 |
| 7 | R20 | public-JIRA report candidate (owner 2026-12-10): qualifies for the first public wave if it OOMs at the shipped heap | never run above 16 GiB (OOM 3/3 at 4 and 8 GiB, 1/1 at 16 GiB; at 16 GiB only the second trigger wave OOMed) | next free |
| 8 | U17 | public-JIRA report candidate (owner 2026-12-10); lower odds | one run at 31,744 MiB (32 connections): GC service loss, no OOM in 600 s — the design must state before the first run how connections and window scale with the heap | next free |
| 9 | U18 | VM-limit ruling (owner 2026-12-10): the single-frame kill is the VM-limit flavour, not a heap OOM; the heap OOM at the shipped heap rests on one exploratory multi-frame run | 17 frames on 17 connections: heap OOM + kill 1/1 at 31,744 MiB (exploratory; `paper/a11-columns/vm-limit-cases.md`) → bring to 3/3 with a matched control | next free |
| 10 | B30 | same as U18 | two n = 2,147,483,645 frames: heap OOM + kill 1/1 at 31,744 MiB (exploratory); one frame survives 1/1 → bring to 3/3 with a matched control | next free |

Not re-run: B9 and B29 (survive at 15,872 MiB; a larger heap cannot make them OOM sooner, so they stay "no – survives"
with the 15,872 MiB label); *(Withdrawn for B9 on 2026-12-17, A11 D1 and D6: B9's 15,872 MiB was the direct limit, with a 4 GiB heap,
and its half-sent variant HS-auto reached a direct OOM 1/1 there; B9 is now "mixed / conditional",
`paper/a11-columns/check-proposals.md` §2. B29, covered by the same sentence, was first kept (2026-12-17, D6); *withdrawn for B29 too the same day (A11 E3)*: its 15,872 MiB is the heap, but its load grows with the heap (Q 8 → 64) and each run is a fixed 96 queries, so the survival does not carry over to 31,744 MiB; B29 is now "not run at default", `paper/a11-columns/check-proposals-2.md` §1.)* B21 and U13 (mixed at 15,872 MiB; to the owner if needed); the first-wave cases B30, B31, U18
already name a 31,744 MiB run; the 35 Cassandra rows never run at any default stay "not run at default" (W1 is answered
by grouping them, A11).

## How

One fresh agent per case, which did not design or run the case's stage 2, on one node under `/mydata/s4/NODE-LOCK`
(owner line `jingsong-a17 <case>`), run data `/mydata/jingsong-oom/a17-<case>/`. The only change from the case's verified
stage-2 test arm is the budget: no `MAX_HEAP_SIZE`/`HEAP_NEWSIZE` override, so `cassandra-env.sh` resolves 31,744 MiB heap
and 15,872 MiB direct (checked in the running JVM's flags); any load that scales with the heap is scaled by a formula
written in the design before the first run. Arms: **D-T** test ×3 and **D-C** matched control ×1 (the same shape as the
W2 Kerberos arms, `../../hadoop/kerberos/`). Design and analysis scripts frozen (sha256, known-answer inputs) before the
first run. Per case: `<case>/DESIGN.md`, `<case>/RESULTS.md`, `<case>/harness/`.

## Results

Rows after U17 are A11 batch A1 (C2, C9) and batch B (from R12; owner go 2026-12-17, client-triggerable-alone cases not yet run at the shipped default, paper checks in [`paper/a11-columns/step0/batchB/`](../../../../paper/a11-columns/step0/batchB/)) (2026-12-17/18, same method with the load scaled to the direct limit (A1) or to the shipped budget (B) by a formula frozen before the first run; batch B owner rulings in [`paper/a11-columns/check-proposals-3.md`](../../../../paper/a11-columns/check-proposals-3.md); brief adapted from A17's; handoff [`paper/a11-columns/HANDOFF-default-heap.md`](../../../../paper/a11-columns/HANDOFF-default-heap.md) step 1).

| Case | D-T (OOM n/3) | D-C | A11 category at 31,744 MiB | Node, date | Files |
|---|---|---|---|---|---|
| B19 | 0/3 (one frame's 1.9 GiB request fits; LZ4 fails, connection reset, node alive) | alive 0/1 | no – survives (a single frame cannot ask more than 2³¹−3 B: 2 GiB-class only) | pc89, 2026-12-09 | [`B19/RESULTS.md`](B19/RESULTS.md) |
| B13 | 3/3 direct-buffer OOM (NIO-NET) at 285.3–285.5 s, same first error as stage 2; heap after GC < 170 MiB | 0/1 (flat at 54 % of direct up to 853 s) | yes (direct endpoint: the 15,872 MiB direct limit is the same at both heaps) | pc91, 2026-12-10 | [`B13/RESULTS.md`](B13/RESULTS.md) |
| R22 | 3/3 heap OOM at W+507–524 s (≈ as fast as at 15,872 MiB, twice the queued blobs: 1,755–1,763 × 12 MiB in the MutationStage backlog) | 0/1 (backlog 0 for 655 s) | yes | pc89, 2026-12-10 | [`R22/RESULTS.md`](R22/RESULTS.md) |
| U15 | 3/3 heap OOM at W+658–681 s, same chain as stage 2 (two failed flushes, all 32 MutationStage threads parked, ≈ 22,200 queued 1 MiB writes = 74 % of heap) | 0/1 (no stall in 900 s) | yes | pc91, 2026-12-10 | [`U15/RESULTS.md`](U15/RESULTS.md) |
| B23 | 0/3 heap OOM within 1,200 s; 3/3 GC service loss (hint backlog 257.7–259.6 k = 63 × the 4,096 limit, 0 refusals, heap 99.6 % after Full GC, stop-the-world ≥ 99 % for 6–17 min); n1 recovers once the client's 850 k operations end (most fail fast after the stall) | 0/1 (K ≤ 2) | no – service loss only (the bypass holds; the endpoint does not; budget and node pc75 → pc89 not separated) | pc89, 2026-12-10 | [`B23/RESULTS.md`](B23/RESULTS.md) |
| R20 | 0/3 heap OOM to the frozen cap (first trigger wave + 600 s); 3/3 GC service loss: ≥ 90 % stop-the-world for 702–708 s, no load responses, 99.3 % of heap live (23 lexer-error collectors); the second trigger wave was still being decoded when the hold ended | 0/1 (110,189 responses, triggers answered in 118–218 ms, stop-the-world ≤ 1 %) | no – service loss only | pc34, 2026-12-10 | [`R20/RESULTS.md`](R20/RESULTS.md) |
| B25 | 3/3 heap OOM ("Java heap space") after 106–107 profiled tables at 1,750–1,760 s; dumps: ≈ 26.9 k slab regions (85 % of heap) held only by sampler entries, memtable pool counter 2.5–2.6 GiB (twice stage 2's figures) | 0/1 (write-side samplers, 248 sessions + tail, 0 pinned regions) | yes | pc91, 2026-12-10 | [`B25/RESULTS.md`](B25/RESULTS.md) |
| B30 | 3/3 heap OOM ("Java heap space" at ForwardingInfo.java:103) at +4.06–4.17 s: two connections, one 27-byte FORWARD_TO frame each declaring n = 2,147,483,645; shipped kill -9 followed; no VM-limit line | 0/1 (same two connections, n = 2³⁰: both 12 GiB allocations released, probe 178/178) | yes | pc91, 2026-12-10 | [`B30/RESULTS.md`](B30/RESULTS.md) |
| U18 | 3/3 heap OOM ("Java heap space" at ByteBufferUtil.read:449) 1.2–1.6 s after sending: 17 frames declaring 1.90 GiB each on 17 forged-peer connections (frozen rule ⌊1,984/122⌋ + 1), 15 arrays alive; shipped dump and kill -9, node gone at 40–42 s; no VM-limit line | 0/1 (same 17 connections at 768 MiB each: allocated and released, probes 185/185) | yes | pc34, 2026-12-10 | [`U18/RESULTS.md`](U18/RESULTS.md) |
| U17 | 0/3 heap OOM within the 2,400 s cap (32 concurrent 13 MB vector-literal INSERTs); 3/3 GC service loss (≥ 90 % stop-the-world from L+17 s, Full GC every ≈ 3.2 s, 0 of 32 requests answered) | frozen D-C-1 (time-bounded, N = 32): heap OOM at L+1,361 s through a **different holder** (MutationStage backlog of 13 MB blob writes, no parse objects); D-C-R5 (stage 2's 5-round control, added after that reading): no OOM, 160/160 | **no – service loss only** (owner ruling 2026-12-10: D-C-1 is a different holder, D-C-R5 is the control); frozen output mixed / conditional kept | pc89, 2026-12-10 | [`U17/RESULTS.md`](U17/RESULTS.md) |
| C2 | 3/3 direct OOM (Netty `OutOfDirectMemoryError` in `Message.encode`, used = max = 16,642,998,272 B, 992 `PoolChunk`) at 24.8–24.9 s with 4,096 outstanding 3.5 MiB reads (stage 2's 1,024 × 15,872/3,982), then forced heap OOM and kill -9; heap after GC ≤ 126 MiB | 0/1 (512 outstanding, 240 s, direct ≤ 24 % of the limit) | yes (direct endpoint; A11 batch A1, convergence) | pc89, 2026-12-17 | [`C2/RESULTS.md`](C2/RESULTS.md) |
| C9 | 3/3 direct OOM (`Direct buffer memory` on ReadStage in the scanner-opening loop of `PartitionRangeReadCommand.queryStorage`) at load + 29.1 / 11.8 / 12.0 s; read-ahead buffers 14,904 MiB (94 % of the limit) each; 15,500 sstables (stage 2's 2,000 × 15,872/2,048), 40 range readers; DT-2/3 threw at the scanner's chunk-cache overflow allocation (counted by the frozen ≥ 0.8 D rule); then forced heap OOM and kill -9. Cassandra pinned to 20 CPUs (`taskset`) as on the stage-2 node | 0/1 (1 reader, 1,395 s cap, direct ≤ 27.9 %) | yes (direct endpoint; A11 batch A1, convergence) | pc34, 2026-12-17 | [`C9/RESULTS.md`](C9/RESULTS.md) |
| R12 | 3/3 heap OOM ("Java heap space") at W+165.5 / 165.6 / 166.8 s; dumps: the slow-query monitor kept 673–682 operations (cap 50+50), 623–632 uncut 32 MB names, ≈ 97 % of heap; load not heap-derived (13 connections, distinct 16,000,000 B values), cap 2,325 s; no VM-limit line in any load window | 0/1 (identical values, 2,325 s, 43,213 reads, heap flat) | yes | pc34, 2026-12-17 | [`R12/RESULTS.md`](R12/RESULTS.md) |
| U8 | 3/3 heap OOM ("Java heap space") at ≈ L+309 / ≤ 342 / 413 s, each after 329–492 s of GC service loss; N = 47 concurrent `SELECT JSON` (stage 2's 4 GiB failing arm's margin 1.37 applied to the heap), cap 1,800 s | 0/1 (plain `SELECT v`, N = 47, 169,341 responses, no Full GC) | yes | pc99, 2026-12-17 | [`U8/RESULTS.md`](U8/RESULTS.md) |
| R13 | 3/3 heap OOM ("Java heap space", shipped kill -9) at +147 / +1,078 / +683 s, each after 95–1,024 s of GC service loss; admitted A = 225 requests, N = 258 connections (verified arm's margin 16/14), cap 1,800 s; live histogram: decoded requests 97–99 % with `byte[]`; x86 shakedown at 2 GiB reproduced stage 2's aarch64 stack first | 0/1 (64-blob payload, 1,800 s, 199,506 responses; direct held at its limit by explicit Full GCs, no direct OOM) | yes | pc82, 2026-12-17 | [`R13/RESULTS.md`](R13/RESULTS.md) |
| U7 | 3/3 heap OOM ("Java heap space", shipped kill -9) at +423 / +431 / +491 s after one prepared UPDATE of 32,103 × 20,000 (stage 2's P × (H − 75)/(2,048 − 75) = 16.05), each after 332–408 s of GC service loss; nothing applied | 0/1 (scaled L and matched-wire M applied; heap after GC ≤ 36 %, 900 s) | yes | pc75, 2026-12-17 | [`U7/RESULTS.md`](U7/RESULTS.md) |
| B27 | 0/3 heap OOM through 600 s (54,250 connections = 1,750 per GiB, window 1.43 × heap); STW ≤ 0.38 per 60 s, no GC service loss; the client's 10 GbE link ran at line rate (1.18 GB/s) and the fixed 12 s `native_transport_timeout` held resident requests at 92–151 k (≈ 256 k needed); victim pc75, clients pc82 (pc72 resets under LAN load, owner-accepted 2026-12-18) | 0/1 (15,500 connections, same plateau) | no – survives (clients over one 10 GbE link; resident requests capped by the 12 s queue timeout × link rate; owner 2026-12-18) | pc75 + pc82, 2026-12-17 | [`B27/RESULTS.md`](B27/RESULTS.md) |
| B10 | 0/3 heap OOM to the 1,200 s cap (310 connections × 1,024 × 125,074 B = 1.19 × heap); decoded requests 0.32–0.46 of the window, post-Full-GC heap ≤ 14.5 GB, STW ≤ 0.37; 10 GbE link from the client node saturated, 12 s timeout drops and re-sends; rerun of a confounded first attempt (clients on the victim host, [`B10/attempt-1-confounded/`](B10/attempt-1-confounded/RESULTS.md)) | 0/1 (124 connections, alive at the cap) | no – survives (clients over one 10 GbE link; resident requests capped by the 12 s queue timeout × link rate; owner 2026-12-18) | pc89 + pc85, 2026-12-18 | [`B10/RESULTS.md`](B10/RESULTS.md) |
| C6 | 0/3 heap OOM; 3/3 GC service loss: heap 30.46–30.53 GiB after Full GC (0.96 of heap), STW 0.97–0.98 per 60 s, the client's frozen stall rule stopped the load after 21,055–21,141 written tables (1.00 MiB each, as in stage 2); no OOM within the 1,200 s wait; M = 27,001 tables by the frozen gate | 0/1 (27,000 rows into one table, heap + 65 MiB) | no – service loss only | pc34, 2026-12-18 | [`C6/RESULTS.md`](C6/RESULTS.md) |
| B20 | 3/3 heap OOM ("Java heap space") in the index build at trigger + 234.0 / 244.5 / 78.7 s, same stack as stage 2 (indexPartition); dump: 3,956 × 7 MiB values = 29.04 GB (87 % of heap) in one partition; rows 7 MiB, n = 8,858, page 1.95 × heap | 0/1 (no skew, K = 4, build done in 283 s, heap after GC ≤ 105 MiB) | yes (with the row size changed from 1 MiB to 7 MiB, owner F4; at the verified 1 MiB shape the page is bounded at 0.315 × heap: no OOM by own bound) | pc89, 2026-12-18 | [`B20/RESULTS.md`](B20/RESULTS.md) |
| U3 | 3/3 heap OOM ("Java heap space") at +164 / +568 / +1,200 s, each after 103–1,138 s of GC service loss, 0 reads completed; dumps: 15.6–15.8 whole rows, all 32 read threads building; M = 15.5·10⁶ items per set (stage 2's rule 10⁶ × H/2,048 MiB), cap 3,600 s | 0/1 (paged clustering table, same items, 3,600 s, 448 complete reads) | yes (with items per set raised from 10⁶ to 15.5·10⁶, owner F4; at the verified 10⁶ held memory ≤ 24.0 GB: no OOM by own bound) | pc75, 2026-12-18 | [`U3/RESULTS.md`](U3/RESULTS.md) |
| B12 | 3/3 heap OOM ("Java heap space") at +1,409 / +1,585 / +1,644 s, each after 98–318 s of GC service loss; dumps: Paxos-cache key arrays 75–85 % of heap plus 4.2–7.4 GiB of system.paxos memtable; 409,600-entry cache cap (50 MiB / 128 B weigher), time-bounded load | 0/1 (consistency ONE, same 2,048,000 keys, cache empty, heap after GC ≤ 75 MiB) | yes (with the partition key raised from 61,440 B to 65,535 B, owner F4; at the verified shape the cache tops out at 76 % of heap: no OOM by own bound) | pc34, 2026-12-18 | [`B12/RESULTS.md`](B12/RESULTS.md) |

The time-bounded control load in U17 came from the coordinator's case note (prompted by B23, where a heap-scaled operation count ended the attack early); it is what let the control build a blob-write backlog.
