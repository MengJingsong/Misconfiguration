# B10 stage-2 session notes (pause, 2026-12-07 00:29 MST on pc75)

Paused on the coordinator's request (usage limit). The node driver keeps running; nothing was stopped.

## State
- **Freeze hash** `5fa86422…` verified 2026-12-06 23:55 MST. §1–§2 untouched. §3–§4 still `pending` (not written yet).
- **Node lock** `pc75:/mydata/s4/NODE-LOCK` held, owner `jingsong-B10-oom-stage2 2026-12-06 23:56 MST`.
- **Detached driver**: `batch.sh` PID **3124985** (in `/mydata/s4/DRIVER-B10.pid`), running `harness/spec-main.txt`
  (46 runs, order per amendment A1), log `pc75:/mydata/jingsong-oom/B10/batch-main.log`. Stop it with
  `touch /mydata/jingsong-oom/B10/STOP` (stops before the next run) or `kill 3124985` plus the run's daemons.
- Run data: `pc75:/mydata/jingsong-oom/B10/runs/<run>/`; dumps moved to `pc75:/mydata/jingsong-oom/B10/dumps/` (not
  analysed yet; analyse with `harness/dump-analyze.sh <dump> <out>` then delete, size/sha256 into `logs/deleted-dumps.txt`).
- Distribution copies: `B10/hadoop` (unmodified), `B10/hadoop-i1`, `B10/hadoop-i2` (diagnostic jars built 00:06, diffs in
  `harness/i1`, `harness/i2`); source copy `B10/src` (312 MB). Disk: 690 GiB free.

## Runs done (readings)
- **R0** (2g): legit 200; `S1:good` 200 (K_model 1,048,560 — model reset per invocation, fixed later, A1.2);
  256 MiB `bad` → 500 "Checksum error reading spill index" after 0.71 s, jstat EU +263,043 KiB at the fetch (buffer
  allocated in full before the CRC check). Baseline live heap (histogram Total) ≈ 27 MB. Planted file ls 1,048,568 / du 4 KiB
  (sparse). nproc 40. NM log "IndexCache created with max memory = 10485760". Parallel GC, MaxHeap 2 GiB, OldSize 1,408,237,568.
- **R0-L** (512m): P = 250,000 job initialised (AM 4096/-Xmx3276m), 80 maps done in 247 s; one legit fetch 200
  (payload 6,000,000 B). L arms are runnable.
- **T1-2G-1**: E:bad fetch → 500 "Error Reading IndexFile Java heap space" in 0.61 s; NM log stack exactly as §2.7
  (`HeapByteBuffer.<init>` ← `ByteBuffer.allocate` ← `SpillRecord.<init>(SpillRecord.java:77)` ← `:62` ←
  `IndexCache.readIndexFileToCache(:119)` ← `getIndexInformation(:68)` ← `ShuffleChannelHandler.getMapOutputInfo(:360)` ←
  `populateHeaders(:381)` ← `channelRead0(:275)`); NM up, probe 100 %; legit L1 200 afterwards. Dump 51.8 MB.
- **T1-2G-2, T1-2G-3**: finished (rc 0), dumps written; not yet read in detail (`summarize.py`).
- In progress at pause: **T1-3G** (started 00:26:12).

## Next steps when resumed
1. Check `batch-main.log`; run `python3 -I harness/summarize.py runs <runs…>` on pc75 for each finished run.
2. Poll every 10–20 min **without** the run path in the poller's command line (run.sh's cleanup kills any process whose
   args contain `runs/<run>/`); poll `batch-main.log` instead.
3. After the batch (≈ 8 h from 00:07, i.e. ≈ 08:00 MST): dump analysis, then fill §3/§4, `_INDEX.md` B10 row, OC-184 line,
   logs excerpts, cleanup (dumps, src, hadoop copies, runs' large files, lock, pid file).
4. Expected time-budget pressure: W-type runs (15) ≈ 20 min each; if the 10 h budget (ends ≈ 10:00 MST) is at risk, write a
   dated amendment before the readings it affects (e.g. drop CW/I2 repeats), as U6's A3/A4.

## Draft amendments
- A1 written (amendments.md, 00:07 MST). No other draft yet.

## Harness files (case folder `harness/`, copied to `pc75:/mydata/jingsong-oom/B10/harness/`)
PlantJob.java, Fetch.java (b10.jar), run.sh, batch.sh, spec-r0.txt (on node only), spec-main.txt, build-diag.sh,
i1/apply-i1.py, i2/apply-i2.py, i1/indexcache-i1.diff, i2/indexcache-i2.diff, build logs, dump-analyze.sh, summarize.py.

## Resumed 2026-12-07 02:11 MST — finished 06:3x MST
The driver ran on during the pause (R0-L … W-8G done, W-16G running at 02:11; nothing failed). Amendments A2 (victim job
after the kill step) and A3 (W-def-2 rerun) were written before the readings they affect. Batch done 06:19; dumps
analysed and deleted; §3–§4, `_INDEX.md` B10 row and OC-184 filed; pc75 trimmed to 278 MB in `/mydata/jingsong-oom/B10/`
(run logs only), lock and pid file removed, nothing running.
