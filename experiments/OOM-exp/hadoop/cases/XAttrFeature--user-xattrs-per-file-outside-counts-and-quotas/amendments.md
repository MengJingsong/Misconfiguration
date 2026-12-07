# C7 stage-2 amendments (fresh OOM-agent session as Jingsong, 2026-12-06)

The frozen design (§1–§2, sha256 `2bc3a048…`, checked before anything else) is unchanged. Changes after the freeze:

A1 (2026-12-06 17:40 MST, before R0; instrument only, no change to load, arms or budgets): a harness check before R0
(300 files, not a measured run, folder `smoke1-harness-check` on pc82) showed that the `GC.class_histogram` total of
`[B` moves by ≈ 10 MB between two snapshots for reasons unrelated to the xattrs (9,594 `byte[]` before, 15,584 after,
although 9,600 `byte[16381]` were added: small start-up arrays were freed in between), the same instrument problem C5's
A1 met. R0 check (b) asks for Δ`[B` = 32,000 × 16,400 B ± 1 % (≈ ± 5 MB), which those totals cannot resolve. Fix: R0
also takes a live heap dump (`jmap -dump:live`) right after each of its three histograms (b0, b1, c1) and counts
`byte[16381]` by length with `dump-analyze.sh` (JDK 8 `jhat` + OQL), as the design's §2.6 does for the OOM dumps. The
histogram readings stay as designed.

A2 (2026-12-06 20:05 MST, resumption; no change to loads, arms, predictions or budgets): the first stage-2 session
stopped after R0 (17:36–17:38) and T-2G-1 (17:38–17:47) and its agent ended; pc82 stayed idle under the C7 lock
(`/mydata/s4/NODE-LOCK`, owner `jingsong-C7-oom-stage2`) from 17:47 to 20:03. A second fresh session (also not the
designer) resumes from the frozen design (hash `2bc3a048…` re-checked 20:03) with the same build, harness and node. Run
data of R0 and T-2G-1 are kept as they are. Node time is counted from 20:03 for the remaining arms; the frozen whole-stage
budget (≤ 30 runs, ≤ 12 h, §2.7) applies; R0 + T-2G-1 used 2 runs and ≈ 0.4 h of it.

- **k₁ fixed from T-2G-1 (before any control reading):** k₁ = **3,423** — the 1-based index of the file whose `setXAttr`
  got the attacker's first `RemoteException(java.lang.OutOfMemoryError)` (`calls-main.csv`, thread 6, file 3,423, xattr 0;
  the call log's file column is 1-based). The NameNode's own first OOM came earlier, during the same 16-file window
  (files 3,409–3,424 in progress; the heap dump written on that first OOM holds 109,297 values = 3,415.5 files).
- **Derived arm parameters (design §2.8 formulas):** CB k_B = ⌊0.7 × (k₁ − 1)⌋ = **2,395** files. I1
  M_I = k_B + D with D = 5 inodes before the attack (`FilesTotal` = 5 in T-2G-1's sampler: `/`, `/user`, `/user/mallory`,
  `/user/victim`, `/user/victim/q`; 0 blocks) + 4 directories the attacker creates up to k_B files (`x`, `d000`–`d002`)
  + 10 → **M_I = 2,414** (`dfs.namenode.max.objects`, I1 only). RS-E/RS-I k_s = k₁ − 200 = **3,223** files.
- **Run order** (one driver, sequential, specs `harness/spec-2.txt`): T-2G-2, T-2G-3, CA ×3, CB ×3, I1 ×3, T-4G, T-8G,
  T-16G, T-def ×3, AQ, I2, I3, AS, RS-E, RS-I (23 runs; 25 in all). Estimated ≈ 7 h. If the queue will not fit the budget,
  supporting arms are dropped from the end of this order by a further amendment before their results are read.
- **Harness:** `batch.sh` writes its PID to `/mydata/s4/DRIVER-C7.pid` (was `DRIVER-jingsong-C7.pid`; name only).

A3 (2026-12-06 20:43 MST, during T-2G-3, before any control run; stopping rule as written, harness fixed): in T-2G-3
the NameNode did not exit after its first OOM but stayed up in back-to-back full GCs; its last successful call was at
20:13:55 and the attacker's threads then waited out the 600 s client timeout per call (TMO at 20:23:56, 20:33:57, …) with
up to 5 more calls per thread. Each timed-out call reset the harness watchdog, so the run would have gone on for up to
≈ 50 min, past §2.7's stopping budget ("then the 600 s hold, or 15 min after the last call, whichever first"). Reading
"the last call" as the last **successful** call: (1) T-2G-3's attacker was stopped by hand at 20:43:52 (≈ 30 min after its
last success; the harness then did its 600 s hold with the NameNode up, recorded as a deviation); (2) from the next run on,
`run.sh` kills the attacker 900 s after the last `OK` line of its call log, and the following hold is cut to end 900 s
after that last success (min(600 s, remaining)). No change to load, arms, predictions or budgets; T-2G-1 and T-2G-2 are
not affected (their NameNode exited).

A4 (2026-12-07 02:12 MST, after the batch; no change to loads, arms, predictions or budgets): the session paused for an
API usage limit from 00:27 to 02:10 MST; the detached driver (PID 3988054) kept running unattended and finished the queue
of A2 (Tdef-2, Tdef-3, AQ-1, I2-1, I3-1, AS-1, RSE-1, RSI-1) at 02:00:16 (`BATCH DONE`), with no run lost or repeated.
Node time used from the resumption (20:03) to the end of the batch: **5.95 h**; with R0 and T-2G-1 of the first
session ≈ 6.4 h; 25 runs. This is within the frozen §2.7 budget (≤ 30 runs, ≤ 12 h; the coordinator's 6–9 h is met too).
No arm was dropped or reordered. RS-E and RS-I ended after their first restart because the restarted NameNode itself
threw `OutOfMemoryError` while loading (a reading of these arms, §2.8 S2 outcome, not a harness fault); their later steps
(resume, second restart) therefore did not run.

Closing (2026-12-07 02:30 MST): no further amendments. Stage 2 ended with 25 runs; verdict and readings in the case file's
§3–§4. Readings that departed from a prediction are listed there (§3.2), not changed here: the restart arms failed at the
first restart (S2), the AS delete freed nothing, and a NameNode that stays up after its OOM did not keep serving the probe.
