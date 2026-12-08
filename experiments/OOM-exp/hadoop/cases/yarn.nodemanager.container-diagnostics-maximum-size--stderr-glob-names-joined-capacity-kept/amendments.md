# B13 stage-2 amendments and implementation notes (stage 2, 2026-12-07)

Stage 2 by a fresh OOM-agent session working as Jingsong on `pc72` (node lock `jingsong-B13-oom-stage2`, taken
2026-12-07 13:42 MST). Freeze hash checked before any run:
`86eadb0b11f78b46ed0ce78cc614e23273b647bdcb9c86dc0dcfaaf7b8adf175` (matches §2's last line; recomputed with the
`awk … | sha256sum` command given there).

## Implementation notes (not design changes), each written before the readings it affects

- **N1 (13:45, before R0).** Harness under `harness/`: `mkfiles.py`, `b13-container.sh` (§2.5), `GlobProbe.java` +
  `r0a.sh` (R0a), `run.sh` (one run), `batch.sh` + `spec-*.txt` (arms), `dump-analyze.sh` (JDK 8 `jhat` OQL; per
  `ContainerImpl` the `diagnostics.count` and `diagnostics.value.length`; every `char[]` ≥ 1 M characters),
  `i2/build-i2.sh` (I2 build). The victim NM runs in the foreground under a wrapper that records its exit status
  (`nm.exit`), inside `systemd-run --user --scope -p MemorySwapMax=0` (HANDOFF: no swap for a measured process; the
  scope has no memory limit, `memory.max` = max, recorded in each run's `env.txt`). NN, DN, RM via `--daemon` at
  `-Xmx2g` each. Container log dirs are read from the file system for `B13 MADE`, never through the NM web.
  Container processes are session leaders under the DefaultContainerExecutor; `run.sh` kills their sessions at the end.
- **N2 (13:47).** I2 diagnostic build: `copy-source.sh` copy at `/mydata/jingsong-oom/B13/i2-src`, the one-line patch of
  §2.8 inserted directly after `diagnostics.delete(…)` inside the `if` (`harness/i2/containerimpl-trim.diff`),
  `mvn -o -B -pl …/hadoop-yarn-server-nodemanager package -DskipTests` (BUILD SUCCESS, 19 s wall, 1 m 38 s CPU); the jar
  (sha256 prefix `c509d7dc0b06f043`; shipped `905ad3f4260d4d36`) replaces
  `share/hadoop/yarn/hadoop-yarn-server-nodemanager-3.4.2.jar` in the separate copy `/mydata/jingsong-oom/B13/hadoop-i2`.
- **N3 (13:58, after R0).** Readings of R0 (details in §3.2):
  - **R0a:** E = **50,001** for 50,000 files + `stderr` — **each file is listed and joined once, not twice.** The
    pattern `{*stderr*,*STDERR*}` is not split into two listings: `GlobExpander.expand` only expands brace groups that
    contain a `/` (`GlobExpander.java:40-43`, its javadoc), so the braces stay inside one `GlobPattern` and one listing.
    Joined length 12,850,006 = 257 N + 6 (one entry per file). `f` = 2,094 B per `FileStatus` entry (histogram
    111.7 MB − 7.0 MB base over 50,001 entries); names 554 B each; listing ≈ 170 µs per entry.
  - **R0b (NM, 2 GiB, 1 retry container, N = 20,000, 6 failures):** `count` = 10,000, `value.length` =
    **10,281,238** = 2D + 174 with D = 5,140,532 = 257 N + 526 (fixed text 526 characters); no OOM; handling time
    h = 3.28–3.87 s (mean 3.507 s = 0.175 ms per file, ≈ 10× the design's 10–20 µs per entry); B = 26.8 MB (heap after
    full GC, fresh NM). Victim check OK.
  - This is outcome row **O5** ("E = N + 1: recompute with the measured E — the needs halve") for the name list; the
    retention mechanism (D3: kept capacity 2D + 174 with K = 10,000) holds exactly as designed.

- **N4 (14:24, during T1-2G run 2; affects no reading).** The inline `jhat` analysis of T1 run 1's 2.16 GB OOM dump
  (9.0 M objects) took ≈ 11 min of the 19-min run. From run `t1-3` on, `run.sh` marks each dump `.ready` and a separate
  loop `harness/analyzer.sh` (`nice -n 10`, PID in `/mydata/s4/DRIVER-jingsong-B13-analyzer.pid`) analyses and deletes
  it while the next run proceeds. `jhat` runs in its own JVM; the victim NM's heap is fixed by `-Xmx` and the node has
  ≥ 60 GB free during any run, so the budget is unaffected (only CPU is shared, 40 cores). Runs `t1-1`, `t1-2` were
  analysed inline.
- **N5 (17:28, after I2 run 1; no design change).** I2 run 1 (trim build, T7S load) reached a caught `Java heap space` in
  `StringUtils.join` on `ContainersLauncher #1` before any failure was handled (nothing retained): container 2's first
  failure took > 110 s to handle while five containers were still creating their files, and overlapped container 3's
  failure. The design allows overlapping windows (§2.5) and fixes D_s by rule; it is not changed after this reading
  (stage 2 must not fit the design to readings). I2 runs 2–3 and the remaining arms run as planned; the consequence for V4
  (T7S) is stated in §3–§4.
- **N6 (19:50, during T7S-4G, before any of its failures; no design change).** At T7S-4G (7 × 480k files) the files are
  made far more slowly than at 240k (≈ 2.3 M of 3.36 M after 22 min, the `mkfiles.py` processes in `D` state on ext4
  journal I/O), so `run.sh`'s wait for `B13 MADE` (`N/5000 + 300` = 396 s) ended with 0/7 made at 19:32:53 and the run's
  wall cap (`MAXSEC` 3,000 s) counts from there: the run ends at 20:22:53 at the latest, which leaves room for the first
  failure of every container and part of cycle 2, not the 28 handled failures of A1's stop rule. The run is not
  restarted (no time within the 8 h cap); what it reached is reported as is. Also during the run, `harness/inflight.py`
  (handlings in flight at once, from the NM log) was added to read the overlap of handling windows in the T7S, I2 and CB
  runs already made (`logs/inflight.txt`); it is a reading aid, not a stop rule.

## Design amendments after the freeze

**A1 (2026-12-07 14:00 MST, after R0, before any test, control or intervention reading). Files per container doubled;
D_s from the measured h; count-based stop for retry arms.**

- *Reason.* R0a/R0b (N3) measured one listed entry and 257 characters of message per file, half the design's 514. Every
  arm of §2.4/§2.8 was sized by its bytes (need against old generation / heap, with stated margins); with the frozen N
  each arm would carry half its planned message and retained bytes (T7S-2G at 120k: ≈ 0.86 GB retained + ≈ 0.5 GB
  transient against a 2.15 GB heap — no longer a test of the claim but a near-certain O3). O5 directs a recomputation
  with the measured E; the only workload dial that restores the designed bytes is the file count (names are already
  at ext4's 255-character limit). Doubling N restores, per container, exactly the designed message length D and kept
  capacity 2D + 174 of every arm (e.g. T7S-2G: 240k files → kept capacity ≈ 123.4 M characters, the design's
  123,360,988 ± 600), and keeps every control's and intervention's relation to its test arm.
- *Change.* N per container: CA1 200k; T1 boundary 400k, 600k; T1 800k; I3 (T1 load) 800k, (T7S load) 240k; T7S-2G 240k;
  CB 240k; I2 240k (T7S load), 800k (T1 load); T7S-4G 480k, -8G 960k, -16G 1.92 M; T7S-def stays at **2,000k**
  (the design's per-directory ceiling, §2.4 "N ≤ 2,000,000 per directory"; at 2 M it now carries the bytes the design
  gave 1 M, need ≈ [18.5, 22.7] GB against 30.0 GiB: predicted **no OOM**, a boundary point). X245 keeps 100k (its
  holder lists files, it does not depend on E).
- *D_s.* The frozen rule ("if h at the arm's N, scaled linearly from R0, exceeds D_s/2, raise D_s to the next listed
  value") with R0b's 0.175 ms per file: T7S-2G/I2 240k → h = 42.1 s → **D_s = 90 s, R = 630 s**; CB keeps R = 140 s as
  frozen (no stagger); T7S-4G 480k → h = 84 s > 45 s at the largest listed value → D_s = 90 s, R = 630 s, overlap of
  handling windows recorded (allowed by §2.5).
- *Stop.* For retry arms "3 cycles after the last stagger offset" is implemented as: stop when every container has had
  its first failure plus 3 relaunch failures handled (T7S/I2: 28 handled failures; CB: 4), or at the endpoint + 60 s,
  with a wall cap (MAXSEC). With R = 630 s plus h the frozen time formula would end before the 3rd cycle.
- *Budget and order.* The measured h makes the retry arms ≈ 3× longer than §2.7 planned (one T7S/I2 run ≈ 25–45 min).
  The 8 h cap of §2.7 is kept; arms run in this order and the tail is dropped if the cap is reached (recorded in §3):
  T1-2G ×3 → CA1 ×3 → I3 (T1 load) ×3 → T1 boundary 400k, 600k → T7S-2G ×3 → CB ×3 → I2 (T7S load) ×3 → I2 (T1 load) ×1 →
  I3 (T7S load) ×1 → T7S-4G ×1 → T7S-def ×1 → X245 (only if ≥ 30 min remain).
  *Order change (14:50, after CA1 run 1, before any T7S, CB, I2 or upward reading):* T7S-4G moved ahead of I3 (T7S load);
  the upward point decides the reported heap boundary (V7), the one-run I3 at T7S load only supports I3.
  *Tail dropped (17:53, during I2 run 2, before any T7S-def or X245 reading):* **T7S-def is not run.** Creating 7 × 240k
  files in parallel ran at ≈ 7.7 k files/s and deleting 1.68 M files took 3–8 min, so 14 M files need ≈ 30 min to create
  and ≈ 40 min to delete on top of the 35-min run: it cannot end before the 8 h cap (21:42) after the arms ahead of it.
  Its A1 prediction was no OOM at 2 M files per directory (need ≈ 18.5–22.7 GB against 30.0 GiB). **X245** (3 runs g = 8,
  1 run g = 1, as §2.8) is queued last and runs only if ≥ 30 min remain when it is reached.
  *Tail cut (19:50, during T7S-4G, before any of its failures and before any I3-T7S or X245 reading):* **X245 is not run**
  (with T7S-4G ending ≈ 20:45 after deleting 3.36 M files and I3 at T7S load needing ≈ 50 min, fewer than 30 min remain);
  **I3 at T7S load runs only if it starts by 20:55**, else it is dropped too. OC-245 stays `open` with no B13 reading.
  (Applied by `harness/i3t7-gate.sh`: T7S-4G's file deletion ran until 21:18, so **I3 at T7S load was dropped at
  20:55**; the batch ended 21:18:53 with no further run. A first copy of the gate matched the R0 batch's earlier
  "batch end" line and exited at 19:49 without acting; it was fixed and restarted at 20:34, before the deadline.)
- *Predictions (recomputed with the measured numbers, before readings; c = 514 N B, a_L ≈ f/514 + 1.08 + 3 ≈ 8.1 c).*
  T1 at 800k: launcher need ≈ 3.4 GB ≫ 2.15 GB → OOM in the listing or join (D1/D2), 3/3. Boundary 400k: need ≈ 1.7 GB
  (inside the band, either outcome), 600k ≈ 2.6 GB (OOM). CA1 at 200k: ≈ 0.86 GB < 1.41 GB old (−39 %) → no OOM.
  T7S-2G at 240k: retained 14 c = 1.73 GB + one failure ≈ 1.0 GB → OOM in cycle 2 (as the design's O1). CB at 240k:
  retained 2 c = 0.25 GB + 1.0 GB → no OOM. I2: no retained growth → no OOM. These are the design's §2.4 needs at
  the doubled N with the measured f (≈ 2.1 KB per entry against the design's 2 × 1.2–2.0 KB per file).
