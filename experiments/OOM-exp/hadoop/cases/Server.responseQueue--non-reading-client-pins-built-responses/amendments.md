# U6 stage-2 amendments

Recorded by the stage-2 session (Jingsong, fresh OOM-agent session), dated; the frozen §1–§2 are unchanged
(hash `9f7e49fd…` checked 2026-12-06 13:00 MST before any run).

**A1 (2026-12-06 13:25 MST, after R0, before any T arm): release-on-close check, diagnostic R0d and a post-run new-connection
check.** New evidence: R0 step (c) did not see the release the design predicted ("back to B ± 5 MiB", §2.5; §2.1 step 6 "closing
it … makes the whole queue garbage"): after the attacker closed (NameNode logged the Responder `output error` and the Reader
`Connection reset by peer`; `NumOpenConnections` 3 → 2; the socket left `ss`), the live heap stayed at 350.3 / 350.2 MB with
391,001 `HdfsFileStatusProto` (B = 43.9 MB). One extra diagnostic run (**R0d**, 2 GiB, counted in the 30-run budget) repeated
R0(b), took `jmap -dump:live` 30 s after the close, then opened a second non-reading connection (20 calls), then a reading one
(20 calls). Readings: 350.3 MB after the close; **53.0 MB right after the second connection was accepted**; 43.8 MB at the end.
The dump's root path (jhat `/roots/`) for the closed `Server$Connection` (queue 391, `rpcCount` 392) is
`Server$Listener.acceptChannel` → `ServerSocketChannelImpl.keys[0]` → `SelectionKeyImpl.attachment` → the Connection:
`Listener.doAccept` attaches every newly accepted connection to the accept key ("so closeCurrentConnection can get the
object", `Server.java:1636`), so the **last accepted connection stays reachable after it is closed until the next connection
is accepted**. Dump deleted after analysis (424 MB, `after-close.hprof`; size and sha256 prefix in `logs/deleted-dumps.txt`).
Changes (no change to any arm, load, budget or prediction; predictions stay as frozen and are judged as written):
1. Every normal run, after the 120 s recovery window and its histogram, opens one new client connection
   (`hdfs dfs -ls -d /oc28/e`) and takes one more class histogram 5 s later (`histo-afteraccept`). This only reads what a
   later connection releases; it is after every reading the design defines.
2. The recovery prediction (heap back to B ± 50 MiB within 120 s after the close) is judged as written; where it fails, the
   Result says whether a new connection released it.
The extra retention is a property of the holder (D1's lifetime row), not a new holder: the bytes are the same queued
responses; only the release point moves from "connection close" to "close and the next accept on that port".

**k₁ fixed (2026-12-06 13:45 MST, after T-2G-1, before any control):** k₁ = **2,068** queued calls in the attacker connection's
`responseQueue` in the first-OOM dump (`rpcCount` 3,074); k₀ = 8 (R0). CA load N_A = ⌊0.7 × 2,068⌋ + 8 = **1,455** frames.

**A2 (2026-12-06 13:55 MST, before any control, I1 or T-purge reading): when the 300 s hold starts in arms predicted not to reach
the endpoint, and run order.** Implementation choice made explicit: in T arms (T-2G, D-hist, T-4G/8G/16G, T-def) the harness waits
for the endpoint up to 15 min after the last frame (30 min at the JVM default heap) and holds 300 s from the later of the last
frame and the endpoint (§2.7). In CA, CB, CC, I1, I1-CB and I2 the 300 s hold starts at the last frame (§2.8 "hold 300 s"; for
I1 the server closes the connection, so nothing is left to wait for); T-purge holds 35 min from the last frame. Reason: the
6 h stopping budget (a 15-min idle wait in each of 7–8 control runs would take ≈ 2 h). Run order: R0, R0d, T-2G × 3, D-hist,
T-4G, T-8G, T-16G, CA × 3, CB × 3, I1 × 3, I1-CB, T-def × 3, CC, T-purge, then I2 (optional) if time remains. No change to loads,
budgets or predictions.

**A3 (2026-12-06 16:25 MST, during CB-1, before any CC, T-purge or T-def reading): 6 h budget.** The measured run lengths (T-2G
16–20 min with the inline jhat dump analysis, T-4G 43 min, T-16G 18 min) put the remaining queue (CB × 3, I1 × 3, I1-CB,
T-def × 3, CC, T-purge) at ≈ 6 h 20 min of node time from the 13:00 start, past the design's 6 h stopping budget (§2.7).
Changes: (1) **CC is not run** (supporting, 1 run): its question, whether memory follows the response size rather than the call
count, is already answered by the class histograms of R0(b) and D-hist (the live rise is 1,000 `HdfsFileStatusProto` + one
316,041 B array per queued call) and by CB (8,000 handled calls, nothing held once read). (2) **T-purge ends its hold 120 s after
the server-side socket of the attacker connection leaves ESTABLISHED** (or at the designed 35 min), and its recovery window after
the attacker's own close is 30 s (the connection is already closed by then). Its prediction is unchanged and judged as written.
I2 (optional) is not run. No other arm, load, budget or prediction changes.

**A4 (2026-12-06 17:38 MST, after T-def-1, before any T-purge or T-def-2 reading): T-def repetitions within the 6 h budget.**
New evidence: at the JVM default heap (30.0 GiB) the first OOM came only after ≈ 9 min of back-to-back full GCs (T-def-1:
`GC overhead limit exceeded` at +555 s), so with the 30-min window, 300 s hold and recovery one T-def run takes ≈ 30 min. Running
T-def-2, T-def-3 and T-purge would end ≈ 19:40 MST, 40 min past the 6 h budget (13:00–19:00). Change: the remaining order is
**T-purge, then T-def-2; T-def-3 is not run**. T-def is reported as n/N of the runs made (V1's 3/3 rests on T-2G; the owner
ruling of 2026-12-06 accepts a 2 GiB result as a deployment result). No change to loads, budgets or predictions.

**A5 (2026-12-06 20:05 MST, resumed session after an interruption, before any T-purge or T-def-2 reading): run the two
remaining arms past the 6 h wall-time budget.** New evidence: none from the runs; the previous stage-2 session stopped at
17:44 MST (STOP file after T-def-1) and its agent ended; a fresh stage-2 session (Jingsong) resumes. The node (`pc75`) was
checked idle at 20:01 MST (no Java process, U6's node lock still held, 691 GiB free). Change: the design's stopping budget
(§2.7: ≤ 30 runs, ≤ 6 h of node time) is extended by ≈ 1.5 h of node time to run **exactly the two arms A4 left queued,
T-purge then T-def-2, as already specified** (`spec-t2.txt`: T-purge 2 GiB, N = 1,455, hold 35 min or 120 s after the
server closes the connection (A3); T-def-2 JVM default heap, N = 120,000, 30-min wait). Reason: the protocol allows a
changed design as a dated amendment before new readings (verification-protocol.md "Case evidence"); both arms are frozen
arms of §2.8 (T-purge is the only test of the claimed purge release; T-def-2 adds a repetition at the shipped heap); the
run count stays within the budget (22 of ≤ 30); no load, budget, arm or prediction changes and no new arm is added
(T-def-3, CC and I2 stay not run, per A3/A4). Both predictions are judged as written. Nothing else is extended.

**After A5 (2026-12-06 20:43 MST, filing).** T-purge (20:02–20:21) and T-def-2 (20:21–20:42) ran as specified in
`spec-t2.txt`; the batch ended with `BATCH DONE`. No further amendment: stage 2 ends with 22 runs (R0, R0d, T-2G × 3,
D-hist, T-4G, T-8G, T-16G, CA × 3, CB × 3, I1 × 3, I1-CB, T-def × 2, T-purge). Not run: CC (A3), T-def-3 (A4), I2 (optional,
A3). All predictions were judged as frozen in §2.7–§2.8; the case file §3.2 lists those that failed (k range, O7; release
within 120 s after the close; T-purge's release at the next GC; I1's attacker write error; probe < 50 % at the default
heap).
