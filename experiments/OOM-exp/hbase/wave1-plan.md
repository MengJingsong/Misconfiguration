# HBase phase 2 — wave 1 plan

*Written 2026-12-09 (coordinator session for Jingsong).* **Approved by the owner on 2026-12-09**
(`paper/TODO-ATC27.md` O4): the triage's top 10 plus `hbase:OC-460` (stage-4 lead from order 56) as rank 11; up to 6
cases at once, one per node, in rank order, starting the next as a node frees. The ranking, source checks and per-holder
privilege and client type are in
[`triage-2026-12-08.md`](../../capacity-enforcement-exp/hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md) §3; the
deployment and what counts as an endpoint in [`node-requirements.md`](node-requirements.md).

## Candidates

| Rank | Row | Daemon | Mechanism (triage class) | Client | Trigger (triage §3, rough) | Harness | Node time, stage 2 (est.) |
|---|---|---|---|---|---|---|---|
| 1 | OC-288 | RS | B: Append deltas on one qualifier, each merge a new `old+delta` array, 10 MiB check per merged cell | malicious | one ~14 KB Append with ~400 deltas; seconds | stock client | 4–6 h |
| 2 | OC-232 | HMaster | B: forged `reportRSFatalError` near 256 MiB copied several times before the 1 MiB buffer drops it | malicious | one forged RPC to 16000; seconds | raw RPC | 4–6 h |
| 3 | OC-219 | RS (HMaster) | B: client-named codec inflates a ~2 MiB cell block to ~2 GiB on the event loop; charge is the compressed size | malicious | one request | raw RPC | 4–6 h |
| 4 | OC-196 | both | B: repeated empty sub-messages parse to ~30× wire bytes before dispatch (estimate, not measured) | malicious | seconds | raw RPC | 5–8 h |
| 5 | OC-181 | RS (HMaster) | U: a never-reading client keeps finished responses in Netty's outbound buffer (watermarks 0); heap or direct | malicious | minutes | stock client, reads stopped; control client | 6–10 h |
| 6 | OC-314 | RS | B: a header without VersionInfo turns off the multi response cap; one 100 KB multi of 2,000 Gets builds 2 GiB | malicious | seconds | raw header + stock multi | 4–6 h |
| 7 | OC-411 | RS | C: one Get of a ~1 GiB row holds the row plus its cell block; only bound 1 GiB per family per call | careless | minutes to load; many concurrent Gets at the default heap | stock client | 8–12 h |
| 8 | OC-243 | RS | S: each lightly written store takes an uncounted 2 MiB MSLAB chunk; no flush fires | careless | 500–2,000 stores at 1–4 GiB; ≈ 15,000 at the default heap | pre-split table | 10–16 h |
| 9 | OC-309 | RS | B: after the multi cap trips, each further action adds a stringified exception (~1.6 GB, estimate) | malicious | one 1M-Get multi; seconds | stock client | 4–6 h |
| 10 | OC-176 | RS (HMaster) | C: raw TCP connections each hold up to 256 MiB of partial frame in direct memory; no connection cap or idle timeout | malicious | 4–16 connections at small budgets, ≈ 120 at the default (direct = heap) | raw TCP; control client | 5–8 h |
| 11 | **OC-460** | RS | C/B (stage 1 fixes the class): an *accepted* request within `hbase.ipc.max.request.size` costs > 10× its size in heap; concurrent connections multiply it | malicious | one accepted 96 MiB put OOM-killed a 2 GiB RS (stage-4 order 56); at the default heap ~~≈ 25 concurrent~~ (corrected 2026-12-09: the call queue admits at most 4 max-size calls; stage 2 killed the default heap with 4 concurrent 255 MiB puts once memstore and block cache were full) | stock client | 5–8 h |

**Node-time basis.** Hadoop wave 1 took 4–8 h of node time per case for stage 2 (designs frozen 13:50–14:30, verdicts
18:17–08:22 the next day on 5 nodes; B30 and U31 about 5 h each), 12–18 h for cases slow at the default heap. V1–V7 need
≥ 3 failing runs per condition at a small budget and at the shipped default heap, ≥ 3 matched controls and the
intervention × 3; direct-memory cases add the control-client arm (ruling 1). **Wave 1 ≈ 60–100 node-hours, ≈ 12–18 h of
wall clock on 6 nodes**, plus stage 1 (≈ 0.5–1 h of agent time per design, no node) and stage 3-a/3-b (no node except
confirm runs). The usage window, not the nodes, may set the pace; keep ≤ 6 workers.

**Known overlaps** (triage §3 "Overlaps"): OC-176 already has stage-4 evidence from order 48 (4 connections held
4 × 384 MiB of direct memory at a 1 GiB limit; `hbase:OC-461` is its duplicate row); OC-181 from order 50 (pooled arenas keep
released direct buffers; each pending response held twice; `hbase:OC-462`, its own holder, wave 2); OC-460 and OC-176
share the request-size path but not the holder (accepted request's heap work vs. partial-frame buffer).

## Order and nodes

1. Stage 1 for ranks 1–6 can start at once (no node needed): fresh OOM agent per candidate, design frozen in
   `cases/<stem>/`, `_INDEX.md` row `stage 1`.
2. Stage 2 takes a node as it frees: `pc99` first (free since 2026-12-08 ≈ 23:00), then the stage-4 nodes as their last
   cases (orders 58, 59, 62–65) finish. One case per node; the node lock as in [`node-requirements.md`](node-requirements.md).
3. Ranks 7–11 follow in order; OC-243 (rank 8, longest) should start early on a 40-core node (`pc75`, `pc72`, `pc82`).
4. After each verdict: candidate-list Status, `_INDEX.md`, stage 3-a and 3-b by fresh sessions, FLOWCHART and PAPER-PLAN
   numbers from `paper/results.py` (rules in `experiments/CLAUDE.md`), TODO-ATC27 A5 progress line; commit and push.

## Brief for the session that runs wave 1

Start a new session (owner decision 2026-12-09: a dedicated "HBase phase 2" session, not the stage-4 session) with:

> This is Jingsong. Run HBase OOM-exp phase 2, wave 1, as approved on 2026-12-09. Read `experiments/OOM-exp/README.md`,
> `experiments/OOM-exp/oom-agent-playbook.md`, `experiments/OOM-exp/verification-protocol.md`,
> `experiments/OOM-exp/hbase/node-requirements.md` and `experiments/OOM-exp/hbase/wave1-plan.md`, and the Hadoop wave-1
> handoff entries in `HANDOFF-Jingsong.md` for how a wave is run. Run the 11 candidates in rank order, up to 6 at once,
> one per node, a fresh agent per stage per case. Do not start a node that holds a lock; HBase phase-1 stage 4 is
> finishing its last cases on the same nodes. Commit and push after each verdict, with the FLOWCHART, PAPER-PLAN and
> TODO-ATC27 updates the rules require. Bring owner calls to me together, with a recommendation each.

## Owner rulings of 2026-12-09

Wave 1 finished 2026-12-09 (10 true positives, 1 retry). The owner (Jingsong) ruled every wave-1 owner call as recommended
("yes to all", 2026-12-09). The general rulings are 9–12 in [`node-requirements.md`](node-requirements.md#what-counts-as-an-endpoint).

| # | Call | Ruling |
|---|---|---|
| 1 | Lowest secured level | Add "any authenticated principal, no grant" to ruling 8 (B3, U5, B2, B9, B4, B11); reword the RegionServer-principal example (ruling 9) |
| 2 | Heap boundary below the shipped default | Counts (B2, B9, B4); the Result line names the default-heap outcome (ruling 10) |
| 3 | Confirm runs | Run B1's (WRITE-only / READ-only, no KDC) and B11's arms a–b (WRITE-only / no grant, no KDC); the others stay optional, not run |
| 4 | Stage 2 as `(confirmed)` at the open default | Yes for B3, B4, B11 (ruling 11) |
| 5 | Harness fixes | GC log name with `%p` and a per-pid VM-output log are standard in the stage-2 brief |
| 6 | Reference-guide path | Fixed in the stage-3 brief and `node-requirements.md` |
| 7 | "Documented" | Release notes count; generic guide text counts for C7; not for B4, B11 (ruling 12) |
| 8 | Duplicates | Closed as covered: OC-221 → B3; OC-369, 382, 384, 388 → S8; OC-463, 137, 144, 148, 153, 162, 167, 180, 189, 206 → B4 (queued form untested); OC-233–235 (B2) and OC-159, 195 stay open |
| 9 | B11's holder in B2's and B9's dumps | No new candidate; B11 covers it |
| 10 | B1 | Bypass, not U; the one-cell intervention accepted; the 132 s victim hang recorded as service loss; HBASE-13073 related only |
| 11 | B2 | Both boundaries reported (3 GiB one connection, 6 GiB four; 8 GiB 1/5 a tail); malicious client |
| 12 | B3 | Three trigger forms accepted; the 32-connection default-heap kill counts; side findings recorded only |
| 13 | U5 | Proceed despite HBASE-27947; label `known-fixed (incomplete)`; condition L (20 % of new connections reset) not counted |
| 14 | B6 | cal-2000 not counted; malicious client; meta-read route optional |
| 15 | C7 | Careless client; the row-size intervention accepted; level named "table writer + reader" |
| 16 | S8 | HBASE-21436's Incomplete counts as won't fix; duplicates merged; careless at ≈ 6,100 regions |
| 17 | B9 | V4 on the A1 pair accepted; default heap recorded as service loss without OOM |
| 18 | C10 | Ruling 1 kept (retry stays open); a victim put over 4 MiB is ordinary traffic; `ulimit -n` 1,048,576 recorded as found |
| 19 | B4 | RS boundary "≤ 16 GiB as run"; `known-fixed (incomplete)` kept; the header-attribute forms recorded as untested relatives; stage-2 lesson: a no-sampler run when V5 needs the OOM thread |
| 20 | B11 | Label B with Mixed at the default heap; careless at 2 GiB, malicious at the default heap; the "≈ 25 concurrent" wording corrected above; plain boundary as measured (16 GiB 1/3); controls accepted as run; `/dump` a note; `known-open` kept, re-check PR #8489 when the paper's numbers are frozen |
