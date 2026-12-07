# B9 stage-2 session notes (usage pause, 2026-12-07 ≈ 00:30 MST)

Paused on the coordinator's request (usage limit). Nothing is filed yet: §3–§4 of the case file, `_INDEX.md` and OC-141 are
untouched. The frozen hash `e64bfd7c…` was checked before any run.

## Node state (pc99), left as is

- **Lock held:** `/mydata/s4/NODE-LOCK/owner` = `jingsong-B9-oom-stage2 2026-12-06 23:56:47 MST`.
- **Detached driver:** `batch.sh harness/spec-1.txt`, PID **2495505** (in `/mydata/s4/DRIVER-B9.pid`). It runs, in order,
  `r0` (done), `ramp2g` (running since 00:28 MST), `ramp8g`; then it removes the pid file and exits. Each run stops its own
  NameNode, DataNode, probe and attacker. To stop early: `touch /mydata/jingsong-oom/B9/STOP` (ends after the current run).
- Run data: `/mydata/jingsong-oom/B9/` — `golden/` (name 485 MB, DataNode data 8.2 GB, the build logs), `dist-base`, `dist-i1`,
  `dist-i2` (1.1 GB each), `build-i1/`, `build-i2/`, `runs/<run>/`, `batch.log`. /mydata 674 GB free.
- `pc99:/mydata/jingsong-oom/C1/` belongs to another case (untouched).

## Done

- **Harness** (case folder `harness/`, copied to the node): `golden.sh`, `mkconf.sh`, `BuildConcat.java`, `LocFlood.java`,
  `StockOpen.java`, `NnProbe.java`, `run.sh`, `batch.sh`, `summarize.py`, `gcstw.py`, `dump-analyze.sh`, `excerpt.sh`,
  `mkdiag.sh`, `i1/apply-i1.py` + `i1/i1-BlockManager.java.diff` (on node), `i2/apply-i2.py`; `spec-1.txt`. Diagnostic builds
  I1 (`newLocatedBlocks(10000)` + DIAG-I1 WARN) and I2 (concat block-limit check, DIAG-I2) are built: `dist-i1`, `dist-i2`
  (hdfs jar sha256 `32bbb462…` / `840cef52…`; base `f2404d4c…`). Copy `harness/i1/*.diff`, `build-i1.log` (and i2) back from
  the node into the case folder at filing.
- **G (golden build), 23:59–00:11 MST:** `big` = 1,048,576 one-byte blocks (1 + 104 × 10,000 + 8,575; 898,575 files after the
  restart, 466 s), `legal` = 10,000 blocks; every concat SUCCESS, no block-limit error (O4 not observed); `BlocksTotal`
  1,058,576, `MissingBlocks` 0; fsck of `legal` HEALTHY; saveNamespace; clean stop. Build ≈ 2,300–3,400 files/s with P = 128.
- **R0 (8 GiB), 00:12–00:28 MST:** clean start takes ≈ 45 s to safe mode OFF; B (`histo-base`, full GC) = **233.7 MB**
  (2.36 M objects). Every whole-file call returned **all 1,048,576 blocks** in a **317,686,986-byte** response (303.0 B/block,
  DN hostname `pc99.cloudlab.umass.edu`), 118 "Large response size" WARNs. Latency: 4.2 s to first byte with a fresh heap
  (R0 a, first call); 47–52 s to first byte, 54–57 s per call in R0 (c) (one call at a time while a histogram loop forced
  ≈ 84 full GCs — the loop slowed it; not a clean latency reading). R0 (c) peak histogram: 1,048,577 `LocatedBlock` (50.3 MB),
  1,048,577 `DatanodeInfoWithStorage` (209.7 MB), up to 2.04 M `LocatedBlockProto` (two calls overlapping briefly), heap
  total up to 2.36 GB. R0 (b) (one response held unread 60 s): heap 1,351.6 MB with 1,048,578 each of `LocatedBlockProto`
  (83.9 MB), `DatanodeInfoProto` (151.0 MB), `DatanodeIDProto` (67.1 MB) and `byte[]` 379.3 MB → pb + r ≈ 1.12 GB per call
  (≈ 1,070 B/block, vs design 716 + 305); after close `histo-b2` = 232.8 MB (back to B within 10 s; no accept-key retention
  seen here), `histo-b3` 232.9 MB. Note: `histo-a` (taken after the hand-stopped R0 a) = 1,033.9 MB with ≈ 1 M
  `LocatedBlockProto`/`DatanodeInfoProto` still live (one built response pinned: probably the last unread one of the killed
  attacker's connection, U6 A1 retention; check before filing) — `histo-c-end` also 1,033.9 MB, then b2 back to B.
  Still to compute for §3: lb (≈ 50.3 + 209.7 MB + ExtendedBlock/Token/strings per N from `histo-c-9`), pb, r, s, compare to
  §2.4 (O7 if outside 1.10–1.60 kB). Small logs to excerpt with `harness/excerpt.sh r0`.

## Amendments so far (`amendments.md`, all written before the readings they affect)

N1 builder retries (port exhaustion), N2 legal = 1 + 9 × 1,000 + 999, N3 R0 order a → c → b and readings, N4 ramp steps
(2 GiB: 10k…320k, 640k, N; 8 GiB: 160k, 320k, 640k, N; stop at first OOM), N5 instruments, N6 attacker parse fix (R0 a has
one valid call; fixed before R0 c; no other run affected). No change to arms, loads, budgets or predictions.

## Next steps (on resume)

1. Check `batch.log` / `runs/ramp2g`, `runs/ramp8g` (`summary.txt`, `endpoint.txt`, `run.log`): n₁ at 2 GiB and 8 GiB.
   If the 2 GiB ramp's first OOM is at step s, run one refine ramp at 2 GiB between the last surviving and failing steps
   (2 halving steps, design §2.5), then fix **CA2 n = ⌊0.7 n₁(2 GiB)⌋** in `amendments.md` before any control runs.
2. Batch 2 spec (`DUMP=1 ANALYZE=1` for T-2G and T-4G; `POST_CAT=1` on T-2G-1 for the unpatched `hadoop fs -cat`):
   T-2G ×3 (`HEAP=2g C=10 N=1048576 HOLD=120 DUR=600`), T-4G, T-8G, T-16G, T-def (`HEAP=def DUR=1200`), CA ×3
   (`TPATH=/user/attacker/c/legal N=10000 DUR=600`, no endpoint → cap), CA2 ×3 (`N=⌊0.7 n₁⌋ DUR=600`), L (`OP=list
   TPATH=/user/attacker/b`), ST (`OP=stock`), I1 ×3 (`DIST=i1`), I1-RD (`DIST=i1 ... POST_CAT=1`, short attack or none),
   I2 (needs a separate script: fresh format with `dist-i2`, builder as G to ≥ 20,000 blocks → the concat past 10,000 must
   fail with DIAG-I2; then attack). S-def / E21 optional. Budget: ≈ 6–7 h total; ≈ 0.6 h used at pause.
3. Filing per the task: §3–§4, `amendments.md`, `logs/` excerpts (no dumps; `logs/deleted-dumps.txt`), B9's `_INDEX.md` row,
   OC-141's status in `phase1-oom-candidates.md`. Cleanup: golden/ and dist copies deleted (design §2.9 call 5 default:
   delete), lock and pid file removed.
