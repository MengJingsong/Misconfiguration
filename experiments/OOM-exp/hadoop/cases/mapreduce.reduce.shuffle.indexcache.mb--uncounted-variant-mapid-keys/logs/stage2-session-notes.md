# B8 stage-2 session notes (paused for the usage limit, 2026-12-07 ≈ 00:24 MST)

**Node `pc91`, still held:** node lock `/mydata/s4/NODE-LOCK` (owner `jingsong-B8-oom-stage2 2026-12-06T20:14:54-07:00`).
**Detached batch driver left running:** `harness/batch.sh`, PID in `/mydata/s4/DRIVER-B8.pid` (2144619). It runs
`/mydata/jingsong-oom/B8/harness/spec.txt` line by line and stops by itself after the last line (`batch end` in
`/mydata/jingsong-oom/B8/batch.log`). To stop it early: `touch /mydata/jingsong-oom/B8/STOP-BATCH` (it stops between runs).

## Runs done (all in `/mydata/jingsong-oom/B8/runs/<run>`; excerpts already in `logs/` for those marked *)

| Run | Arm | Result |
|---|---|---|
| r0* | R0 2 GiB | gate passed at L = 4,000: plain A HIT; 10 variants +10 entries; `A/x` 500 no entry; L 4,050 → 400 no entry; 20,000 variants → 20,011 entries, dump 20,014 `char[4000]`, K = 480,264; key_0 live path via `ShuffleChannelHandlerContext → IndexCache → CHM`; Δheap 8,709 B/key (D1 objects ≈ 8,288 B; rest bounded D2/netty); same-mode +0 entries (+2.4 MB); B = 24.4 MB; ≈ 7,600–10,300 keys/s; vmem rule not applied; victim jobs OK |
| t2g-1* | T-2G | NM exit 255 (`halt(-1)`): uncaught `GC overhead limit exceeded` on `Container Monitor` 03:29:38 UTC; attacker k = 250,946 (conn loss); dump 250,773 IndexInformation, 250,792 `char[4000]`, K = 6,018,360 ≤ C |
| t2g-2* | T-2G | first caught OOM on netty worker 03:36:04 (`Shuffle error`, path-cache loader), 71 HTTP 500 from k = 251,146; uncaught Container Monitor / JvmPauseMonitor / Node Resource Monitor; halt 03:38:03, exit 255; dump 250,753 / 250,778, K = 6,017,976 |
| t2g-3* | T-2G | uncaught Container Monitor 03:44:30, halt 03:44:32, exit 255; 3× 500 from k = 250,961; dump 250,591 / 250,613, K = 6,014,160; key_0 referrer `ConcurrentHashMap$Node` |
| t1g-1* | T-1G | caught netty OOMs from 03:51:15 (14× 500 from k = 123,812), Container Monitor 03:51:22, halt, exit 255; dump 123,592 / 123,617, K = 2,966,112; key_0 ← CHM$Node and LBQ$Node |
| t3g-1* | T-3G | caught netty OOMs 03:57:15 (12× 500 from k = 378,374), Container Monitor 03:57:36, halt, exit 255; dump 378,054 / 378,075, K = 9,073,248; key_0 ← CHM$Node, LBQ$Node |
| t3.5g-1* | T-3.5G | **no OOM** in 45 min (fetch budget): 436,906 entries (plateau, FIFO), live 3,649.6 MB of 3,758 MB; 3,428 full GCs, ≈ 100 % STW in the worst 60 s (O4 + O9); ≈ 90 keys/s; NM web probe 723/723 OK (max 2.0 s); victim jobs OK after app end; heap pinned after app end |
| t4g-1* | T-4G | no OOM, all 873,812 keys in 298 s; plateau 436,906, live 3,653.9 MB; worst 60 s STW 0.91 during the attack; victim jobs OK |
| tdef-1* | T-def (30.0 GiB) | no OOM, 873,812 keys in 56 s; plateau 436,906, live 3,667.8 MB; STW 0.08; victim jobs OK |
| cb-1..3* | CB L = 80 | no OOM 3/3; plateau 436,906; live 254.4 / 254.5 / 257.1 MB (≈ B + 230 MB, ≈ 526 B/entry vs 449 predicted); STW ≤ 0.06; victim jobs OK |
| ca-1* | CA same key | no OOM; IndexInformation = 2 (A + key_0); heap 30.7 MB (B + 6 MB); victim jobs OK |

k vs frozen bands: every OOM arm 2–3 % above k_up (row O7; measured B = 24 MB and GC-overhead firing at ≈ 98 % full). D1 at the
OOM: 95.4 % (1 G), 96.8 % (2 G), 97.3 % (3 G) of the heap. Largest failing heap 3 GiB; smallest surviving 3.5 GiB (no bisect:
not > 0.5 GiB apart). All first OOMs are `GC overhead limit exceeded`.

## In progress / next

- **cc-1** (CC, k_C = 175,661) started 00:13; then **i1-1, i1-2, i1-3** (`hadoop-i1`), **i2-1** (`hadoop-i2`), **i3-1**
  (knob = 1) run automatically, ≈ 22 min each (batch ends ≈ 02:30 MST).
- After the batch: check I1 runs' NM log for `IndexCache (B8-I1) created` and I2's for `ShuffleChannelHandler (B8-I2) loaded`;
  run `harness/excerpt.sh <run> <case>/logs` for cc-1, i1-*, i2-1, i3-1; `python3 -I harness/summarize.py runs/* >
  <case>/logs/summary-all.jsonl`; concatenate `runs/*/deleted-dumps.txt` into `logs/deleted-dumps.txt`; copy `batch.log`
  and `harness/i1-i2.diff`, `spec.txt` into the case folder.
- Write §3/§4 (draft start in the session scratchpad `s3-draft.md`; rebuild from these notes if lost), the header fields
  (Stage 2, Verdict), Summary conclusion, `_INDEX.md` B8 row only, OC-183 Status `true positive (B8)` if I1 holds.
- Clean up: delete `hadoop`, `hadoop-i1`, `hadoop-i2`, `src` (≈ 3.7 GB), keep run logs; remove lock and pid file.
- Expected verdict if the controls/interventions hold: **true positive**, `verified-OOM · deployment`, boundary (3, 3.5] GiB,
  no OOM at the JVM-default heap (owner ruling 2026-12-06: a heap boundary below the JVM default still counts).

## Amendments

No design amendment. Implementation notes N1–N6 are already in `amendments.md` (harness, I1/I2 builds with online Maven, R0
readings and B, k₁/k_C, dump-script fixes). Draft for later: N7 — T-3.5G's attacker was ended by the 45-min `timeout`
before printing TOTAL; its k is read from the last per-second line (k = 705,202 at 21:49).

**Resumed 2026-12-07 02:11 and finished 02:16 MST:** batch ended 02:13 with no failures (CC, I1 ×3, I2, I3 as predicted); §3–§4, `_INDEX.md` B8 row and OC-183 filed; pc91 cleaned (lock and pid file removed). These notes are kept as the record of the pause.
