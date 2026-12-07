# B10 stage-2 amendments

Recorded by the stage-2 session (Jingsong, fresh OOM-agent session), dated (node clock, MST); the frozen §1–§2 are
unchanged (hash `5fa86422…` checked 2026-12-06 23:55 MST before any run). Node `pc75` (40 cores, W = 80).

**A1 (2026-12-07 00:07 MST, after R0, before any test, control or L reading): harness choices and run order.**
New evidence: R0 only (reachability; readings in §3). Changes, none to an arm's load, budget or prediction:
1. **Run order** = the §2.8 table order, except that **R0-L runs first** (it is the gate for the L arms and a failing L job
   must be known early) and the L arms and RW run last: R0-L, T1-2G × 3, T1-3G, T1-3.5G, CA1 × 3, T-IF-2G × 3, T-IF-4G/8G/16G,
   T-IF-def × 3, CA-IF × 3, W-4G × 3, W-8G, W-16G, W-def × 3, CW × 3, I1 (T-IF load × 3, T1 × 1, W replay × 1), I1-CB, I2 × 3,
   L-512M × 3, L-1G, RW (`harness/spec-main.txt`, 46 runs; with R0 47 of ≤ 55).
2. **Fetcher model across invocations:** `Fetch` keeps K_model in `<run>/model.txt` so that a later fetch in the same run
   (T arms' legit fetch 120 s after the planted one) continues the same model. R0 ran before this fix, so its three separate
   fetches each started at K_model = 0 (R0 (b) logged 1,048,560 instead of 3,072 + 1,048,560; R0 fetched one legit map, not four).
3. **Holds in CW, I1's W replay and I2** are those of W (10-min hold, victim job, kill step with a histogram 300 s later), so
   that the controls match the test arm; T/CA/L/RW runs wait 120 s after the last fetch, then (T, CA, RW) one legit fetch
   (L1, RW: L2) to show the shuffle still serves.
4. **I1-CB's job** is `sleep -m 4 -r 32 -mt 1000 -rt 1000` (a full 32-reducer sleep job, §2.8), run after a burst of the 4 legit
   fetches + 80 × `S12:bad`; the victim job in W-type arms is the designed `sleep -m 2 -r 2 -mt 1000 -rt 1000`.
5. **Heap dumps** (2 and 4 GiB arms, first OOM) are moved to `/mydata/jingsong-oom/B10/dumps/<run>.hprof` at the end of
   each run and analysed after the batch (not inline), then deleted; this changes no reading of the runs.
6. **I1 and I2 builds:** `mvn -o -B -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core package
   -DskipTests` on a `copy-source.sh` copy (`harness/build-diag.sh`; diffs `harness/i1/indexcache-i1.diff`,
   `harness/i2/indexcache-i2.diff`; jar sha256 prefixes in `harness/i?/build-i?.log`). The designed file names
   `indexcache-reserve.diff` / `indexcache-long.diff` are `indexcache-i1.diff` / `indexcache-i2.diff`. I1 refuses with
   `IOException("index file larger than the cache")` or, for the in-flight reservation, `"index loads in flight exceed the cache"`.
7. Other daemons (NN, DN, RM) run at `-Xmx2g` as designed; the victim NM's heap per arm via `YARN_NODEMANAGER_HEAPSIZE`.

**A2 (2026-12-07 02:27 MST, after W-16G, before any W-def, CW, I1 or I2 reading): victim job after the kill step.**
New evidence: in W-16G (the first W-type run whose NodeManager survived to the victim step) the victim sleep job stayed
ACCEPTED for its whole 300 s limit (rc 124). The RM log shows why: the default CapacityScheduler
`maximum-am-resource-percent` (0.1 of the 8,192 MiB node) admits a second application master only when the first ends
("maximum-am-resource-percent is insufficient … skipping enforcement to allow at least one application to start"); the
victim's AM started at 09:12:30 UTC, right after the kill step ended the attacker's application. The victim job as
sequenced in A1.3 (before the kill step) therefore measures the scheduler, not the NodeManager. Change, for every later
W-type run (W-def-1 is already executing the old order and is judged the same way as W-16G; W-def-2/3, CW × 3, I1's W
replay, I1-CB, I2 × 3): **kill step first** (kill the attacker's application, class histogram 300 s later), **then the victim
job** (limit 300 s). The W-16G and W-def-1 victim readings are reported as "blocked by the AM limit (not a reading)". No
change to loads, budgets, arms or predictions; the kill-step reading (retained bytes unchanged after the application ends)
is unaffected. The victim job is a service reading only; the endpoint rows O1/O3 do not depend on it.

**A3 (2026-12-07 02:45 MST, before any W-def-2, W-def-3 or later reading): W-def-2 rerun.** W-def-2 aborted at its start
(02:41:26, "port 8040 busy": W-def-1's NodeManager with a 30 GiB heap had not released its ports yet) and produced no
reading (invalid start, as O7). Changes: `run.sh` now waits up to 120 s for the ports to be free before aborting, and
**W-def-2 is rerun as `W-def-2b`, appended at the end of the batch** (after RW). No change to any arm, load, budget or
prediction.

**After A3 (2026-12-07 06:19 MST, filing).** The batch ended with `BATCH DONE` at 06:19: 47 runs + 1 aborted start
(W-def-2), ≈ 6.4 h of node time, every frozen arm of §2.8 run. No further amendment. All predictions were judged as frozen
in §2.7–§2.8; §3.2 lists those that failed (T-IF bands at 16 GiB and the default, W-def n_B, I1 latency, the L counts).
