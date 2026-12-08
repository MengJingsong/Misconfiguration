# U33 stage-2 amendments and implementation notes (stage 2, 2026-12-07)

Stage 2 ran on `pc72` only (node lock `/mydata/s4/NODE-LOCK`, owner `jingsong-U33-oom-stage2`, taken 2026-12-07
21:51:52 MST; node-time cap 6.0 h → release by 03:51 MST). The freeze hash of §1–§2 was checked first
(`932d0047…7d91515a`, equal to the stated hash).

## Design amendments after the freeze

None. All 21 designed runs ran in §2.7's order within the cap (lock released 2026-12-08 01:47:47 MST, 3 h 56 min of
node time); nothing was dropped or changed.

## Implementation notes (not design changes), all written before the readings they affect

- **N1 (2026-12-07 21:55 MST, harness).** The harness is U12's (`harness/` here; on the node
  `/mydata/jingsong-oom/U33/harness/`) with the changes §2.5 allows: `BASE=/mydata/jingsong-oom/U33`; driver PID file
  `/mydata/s4/DRIVER-jingsong-U33.pid`; application names `u33-<arm>-<payload>-<seq>` (occupier `u33-occupier`);
  `run.sh` switches `SITE_EXTRA` (extra `yarn-site` properties, I3), `OCC=0` (no occupier; `RmProbe -` then reads cluster
  metrics only, A-FIN), `LIVEDUMP=1` (`jmap -dump:live` at the end of the hold, CA-done-1), `HOLDHISTO=1` (class
  histogram at the start of the hold as well as at its end, CA-done); `endpoint.txt` and the excerpts count the RM log's
  "max number of completed apps kept in memory met" lines (and, separately, the state-store twin's "kept in state store
  met" lines); `sampler.py` appends `AppsCompleted` (QueueMetrics `root.default`) as the **last** column, so the other
  columns keep U12's positions; at the end of every hold the RM's completed applications are counted with `GET
  /ws/v1/cluster/apps?states=KILLED,FINISHED,FAILED` (the D2 side, logged in `run.log`). Removed from U12's harness: the
  ST / I1 parts (`StockMrSubmit`, `mkcache.sh`, `i1/`), which no U33 arm uses. `i2/apply.py` and
  `i2/release-on-finish.diff` are U12's, unchanged.
- **N2 (21:55, harness).** `SubmitCtx --unmanaged-finish` (A-FIN) follows U11's `UnregFlood` flow: the application is
  submitted with `setUnmanagedAM(true)` and the same LR16 `ContainerLaunchContext` and 1024 MiB AM resource as the other
  arms; the driver waits (≤ 60 s) for the attempt to be LAUNCHED, takes `getAMRMToken`, registers and calls
  `unregisterApplicationMaster(SUCCEEDED, "", "")` as the attempt's UGI (`AMRMClient`), then waits (≤ 60 s) for FINISHED.
  An exception anywhere in that sequence is handled like a failed submission (OOM check, then the 30 s reachability check).
- **N3 (21:55, harness).** Kill path (all `--kill` arms, as U12's T-done): `killApplication` right after
  `submitApplication` returns (ACCEPTED), then `getApplicationReport` every 200 ms until KILLED (≤ 60 s). k_done = driver
  lines with `killed=KILLED` (A-FIN: `finished=FINISHED`) before the endpoint; `summarize.py` reports it.
- **N4 (21:55, tooling).** `copy-source.sh`'s default source path (`<script>/../../../../../systems/hadoop/source`) no longer
  resolves after the Hadoop stage-4 folder merge; it was run with `HADOOP_SRC=<repo>/systems/hadoop/source` (the same pinned
  3.4.2 source the design names). `dump-analyze.sh` runs `jhat` with a 64 GB heap (§2.6; U12 used 96 GB, its N10).
- **N5 (21:55, R0-done).** `MODE=r0done` runs §2.5's R0-done sequence with one class histogram per step: before the driver
  (B₀) → 2 × LR16 submitted and killed, KILLED + 30 s → the ordinary reads (`yarn application -status <id>` as `mallory` for
  both killed applications, the web page `/cluster/app/<id>` for both, `GET /ws/v1/cluster/apps`) → 2 × ENV16 submitted
  and killed, KILLED + 30 s → 300 s hold. No heap dump in R0-done (§2.6 names only CA-done-1's live dump).
- **N6 (21:55, harness, as U12 N5 and N9).** Every run takes one class histogram before the driver starts (after the occupier
  is up). The restart check (stop rm1 if up, restart once at the same heap) runs after every run that reached an endpoint;
  runs that end at their count only stop.
- **N7 (21:55, harness).** `kmax` is passed to the driver as `--count` (the driver stops there); the values are set in the spec
  files from R0-done's refined bands (2 × the refined band top) before the T runs.
- **N8 (22:20, harness; before any I2 reading).** I2's prediction "`getApplicationReport` of every killed app still returns
  state KILLED, name, user and queue" is read with `run.sh REPORTS=1`: at the end of the hold, `yarn application -status
  <id>` (as `victim`, i.e. `getApplicationReport`) for every crafted application, the id/name/user/queue/state lines kept
  in `reports-end.txt` and counted in `run.log`. Used in I2 and I2-ENV only.
- **N9 (22:20, harness).** `excerpt.sh`'s histogram filter matches class names at the end of the line (JDK 8
  `GC.class_histogram` prints the class last); `summarize.py` ignores `histo-after-reads.txt` when it lists the per-app
  histograms. Tooling only.
- **N10 (22:20, run order).** After T-done-2G (k_done = 8, 8, 8): k_A = ⌊0.6 × 8⌋ = 4. The rest of §2.7's order runs as two
  sequential batches, `harness/spec-main.txt` (CA-done ×3 → I2 ×3 → T-done-def ×3 → I3 → T-done-4G → -8G → -16G → CS-done)
  and, chained after it, `harness/spec-tail1.txt` (A-FIN → A-ENV-done); I2-ENV last, with 2 × A-ENV-done's k_done.
- **N11 (2026-12-08 00:50, observation, not a change).** T-done-def-3 completed 137 applications like runs 1–2, then the RM
  spent the rest of the 45-min cap in back-to-back full GCs (≈ 100 % of wall time over the 2,240 s from the 137th completion
  to the cap, 298 full GCs) without logging an `OutOfMemoryError` (the JVM's GC-overhead check never fired; no thread's
  allocation failed outright). The driver was stopped by the cap, the RM ignored SIGTERM for 30 s and was SIGKILLed (137)
  after the hold. Recorded as the design's row O8 for that run (service loss at the default heap); no rerun (O8 is not an
  invalid run, O5) and no change to any arm.
- **N12 (01:35, run order, before I2-ENV).** A-ENV-done reached its endpoint at k_done = 8, so I2-ENV runs 2 × 8 = 16 ENV16
  applications (`harness/spec-tail2.txt`, chained after `spec-tail1.txt`).
