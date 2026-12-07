# C7 stage 2 — session notes (paused 2026-12-07 00:27 MST for the usage limit; resumed 02:10, stage 2 finished 02:30 — see the case file §3–§4)

Second stage-2 session (resumed the interrupted first session at 20:03 MST 2026-12-06). Paused on the coordinator's
request; the detached driver and the node lock are left as they are.

## Node state (pc82)

- **Driver:** `bash harness/batch.sh harness/spec-2.txt`, PID **3988054** (also in `/mydata/s4/DRIVER-C7.pid`),
  started 20:03 MST, running detached (setsid). It runs the spec lines sequentially and will continue unattended:
  after Tdef-2 come Tdef-3, AQ-1, I2-1, I3-1, AS-1, RSE-1, RSI-1, then `BATCH DONE` and it removes its PID file.
  To stop it: `touch /mydata/jingsong-oom/C7/STOP` (stops before the next run) or kill the PID.
- **Node lock:** `/mydata/s4/NODE-LOCK/owner` = `jingsong-C7-oom-stage2` (held; leave until cleanup).
- **Run in progress at pause:** Tdef-2 (started 00:06:51). Disk `/mydata` 631 GB free (T-def writes ≈ 25 GB of edits,
  deleted at the end of each run).
- Run data: `/mydata/jingsong-oom/C7/runs/<run>/`, `batch.log`, `summary-all.jsonl`, `deleted-dumps.txt`.

## Runs done (readings, short)

| Run | Result |
|---|---|
| R0 (first session) | all checks pass: 33rd xattr IOE, 16,385 B SIZE; Δheap b1−b0 = 529.1 MB (pred. 527.4 ± 1 %); dump Δ`byte[16381]` = 32,000 exactly; delete back to +1.8 MB |
| T2G-1 (first session) | NN OOM, exited (FSEditLogAsync `Exception while edit logging` → exit 1); attacker first OOM reply at file 3,423; dump 109,297 values (3,415.5 files); slope 525,149 B/file (0.996 R) |
| T2G-2 | NN OOM (first in handlers at `ByteString.toByteArray` ← `PBHelperClient.convertXAttr:2943`, Jetty), exited (`Exiting with status 1`, RedundancyMonitor); first OOM reply file 3,417; dump 109,305 values; slope 526,201 (0.998 R) |
| T2G-3 | NN OOM (Jetty selector first), **stayed up** with RPC dead: FSEditLogAsync, IPC listener, Socket Reader threads died (uncaught OOM), 8 live handlers; heap 1,854 MB pinned at end; attacker TMO at file 3,435; dump 109,722 values (3,428.8 files); slope 523,638; attacker stopped by hand at 20:43:52 (A3) |
| CA-1..3 | no OOM 3/3; heap 81.0 MB after fill (pre 53.3), 78.0 MB after 600 s; `XAttr` = 2,050; probe 663/663 each |
| CB-1..3 (k_B 2,395) | no OOM 3/3; heap 1,309.8 MB (pred. ≈ 1,316) → 1,306.8 after 600 s → 43.6 MB after delete (below pre 53.3: start-up arrays freed); probe 100 % |
| I1-1..3 (M_I 2,414) | no OOM 3/3; 2,405 files filled, 2,595 creates refused (`Exceeded the configured number of objects 2414`); heap 1,312 MB flat; probe `mkdirs` refused once the cap was reached (≈ 40 failures/run listed) |
| T4G-1 | first OOM `GC overhead limit exceeded` in IPC handler 4 (setXAttr, caught) + Socket Reader died; NN **up**, RPC dead, 9 handlers; dump 218,864 values → k ≈ 6,840 (band 5,179–7,767); heap 3,685 MB pinned; watchdog (A3) ended the attacker |
| T8G-1 | first OOM `GC overhead` (Jetty /jmx); NN **exited** (`Bug in read selector!` → exit 1); 12,393 files full (band 10,557–15,615) |
| T16G-1 | first OOM `GC overhead` (Jetty selector); NN exited (`Bug in read selector!`); 24,824 files full (band 21,313–31,311); slope 528,302 B/file; heap after last full GC 12,744 MB |
| Tdef-1 | MaxHeapSize 32,210,157,568 B (30.0 GiB); first OOM `GC overhead` (Jetty selector) at ≈ 06:49:37 UTC; IPC listener died, NN **up** with RPC dead, 10 handlers; 46,514 files full (band 40,125–58,768); heap after full GC 23,891 MB; slope 528,388; live 25.05 GB at end histogram; edits 24.5 GB; watchdog ended attacker 00:04:20 |

All so far: O1/O2 in every T run (OOM in band, D1 holder); controls/intervention 0 OOM. Excerpts for R0 … Tdef-1
are already in `logs/<run>/` (via `harness/excerpt.sh`).

## Next steps on resume

1. Wait for the driver to finish (Tdef-2, Tdef-3, AQ-1, I2-1, I3-1, AS-1, RSE-1, RSI-1; ≈ 3 h from 00:27 if
   unattended; budget ≤ 12 h from 20:03 → by 08:03 MST). If it has finished, check `batch.log` for `BATCH DONE`.
2. Run `harness/excerpt.sh` for the remaining runs; copy `batch.log`, `summary-all.jsonl`, `deleted-dumps.txt` to `logs/`.
3. Analyse against §2.7/§2.8; fill §3–§4, header (Stage 2, Verdict), Summary; `_INDEX.md` C7 row only; OC-151 line in
   `capacity-enforcement-exp/hadoop/stage5-oom-clue-find/phase1-oom-candidates.md` (currently `picked: C7 (2026-12-06)`).
4. Cleanup on pc82: no process left, dumps deleted (driver does it), trim `runs/*/` large files if any, delete
   `hadoop/`, `hadoop-i2/`, `src-i2/` copies (recreatable), remove lock dir and `/mydata/s4/DRIVER-C7.pid`; report
   disk left in `/mydata/jingsong-oom/C7/`. Leave C5's folder alone.

## Amendments so far (in `../amendments.md`)

- A1 (first session): live dumps in R0.
- A2 (20:05): resumption; k₁ = 3,423; k_B = 2,395; M_I = 2,414; k_s = 3,223; run order; driver PID file name.
- A3 (20:43): stopping rule = 15 min after the last *successful* call; `run.sh` watchdog/hold patched (node copy
  installed atomically); T2G-3's attacker stopped by hand.
- No draft amendment pending. Points for §3.2: T2G-3/T4G/Tdef-1 NameNode stays up with RPC dead (O3); first OOM site
  is often Jetty (the sampler's `/jmx` requests) — an instrument thread, O2 reading; T-def is ≈ 46.5 k, below k_up.
