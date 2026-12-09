# U5 stage-2 amendments

All dated 2026-12-09 (EST; pc89 clock MST shows 2026-12-08 evening). Each was written before the readings it affects.
None changes a capacity constraint, a budget, an arm's load or a prediction of the frozen design.

## Harness check HC (2026-12-09 00:10 EST; not an arm, readings discarded)

One instrument check (`runs/hc1`, 2 GiB, defaults) before R0: 100 small Gets read, 3 large Gets read, 500 small Gets
`noread` held 20 s, then close. It found two harness defects, fixed before R0: (1) the endpoint detector matched the
`-XX:OnOutOfMemoryError=kill -9 %p` text of the RS's `vmInputArguments` log line (now `java.lang.OutOfMemoryError` /
`OutOfDirectMemoryError` only); (2) a duplicated histogram row. It also showed that the R0(b) frame rule needed A1
(written into `run.sh` before HC ran).

## A1 — R0(b) frame count (before R0)

§2.5 R0(b) sends 40,000 `noread` frames, "n must stay below the 2 GiB endpoint: if k₀ < 12,000, use `--n 35,000`".
With k₀ ≪ 12,000 both 40,000 and 35,000 frames hold more responses than the predicted 2 GiB endpoint (25,800–32,100),
so the frozen rule cannot meet its own aim when k₀ is small. **Change (harness, diagnostic arm only):** R0 adds a phase
**b0** (3,000 `noread` frames at 2,000/s; k₀ = (server Send-Q + client Recv-Q of the attacker connection) / 157 B from
`ss` 20 s later; then close and a forced histogram), and R0(b) sends **N_b = min(40,000, k₀ + 20,000)** rounded up to
1,000 frames: ≈ 20,000 held responses (≈ 0.7 × the predicted 2 GiB lower bound). When k₀ ≥ 20,000 this is the frozen
40,000. R0 (a), (b) readings and (c) are otherwise as frozen.

## A2 — stopping budget as implemented (before R0)

§2.7: "Per run: N_cap frames, then the endpoint or 10 min after the last frame (30 min at the default heap), whichever
first; then a 300 s hold (only if the RS is up) and the 120 s recovery window." Implemented in `run.sh` `watch_attack`:
- **Last frame** = the attacker's `SEND-DONE`, or, if it stops making progress (no frame sent for 30 s, not in a
  D-oom pause) the time of its last sent frame; if sending resumes the clock resets.
- **Endpoint** = the RS process gone, or a `java.lang.OutOfMemoryError` / `OutOfDirectMemoryError` line in the RS
  `.out`/`.log`. On an exit the attacker closes at once; on an OOM with the RS up (e.g. condition L's direct OOM, or
  a VM-raised OOM while the heap dump is written) the 300 s hold starts at the endpoint, and a later exit still closes
  the attacker at once.
- **I1, I1-L and CA** go straight from the last frame to the 300 s hold (no 10-min endpoint wait): their frozen
  prediction is no OOM and a flat held set over the hold, which the hold measures; the 10-min wait is a maximum for
  the arms that predict an endpoint (T-*, I2, T-L). CA's forced histograms are at 60 s after the last frame and at the
  hold end (its "heap after GC … flat over the hold"), then the close.
- **CB arms**: the reading client closes itself after N responses (cap 900 s after its last frame).
- **After every run** (exit or close): a 120 s window with probe and sampler running (recovery if the RS is up;
  otherwise the HMaster's view of the dead RS), a forced histogram 30 s after the close if the RS is up (release on
  close, OC-462 reading of Netty direct memory from the sampler), then teardown.
- Every run starts its 60 s baseline with one forced histogram (`GC.class_histogram`, live heap B before the attack).
- D-oom: the pause histograms are taken 5 s into each 40 s pause.
- The design's `sampler.sh` is `sampler.py` (same instruments and intervals: JMX/proc 1 s, `ss` 5 s, NMT 10 s,
  `jmap -histo` 15 s at ≤ 4 GiB and 60 s above, `jstat -gc` 1 s).

## A3 — run order (before R0)

§2.8: condition L runs after S's required arms "only if node time remains"; the optional arms (T-4G/8G/16G, I2) also
run only if time allows (coordinator note). Order: R0, T-2G-1 (k₁), D-oom, T-2G-2/3, CB ×3, CA, I1 ×3, I1-CB,
T-def ×3, then T-L ×3, CB-L ×3, I1-L ×3, then T-4G, T-8G, T-16G, I2, within the ≤ 32-run / ≤ 10 h budget.

## A4 — harness defects found in T-2G-1; k₁ source (2026-12-09 ≈ 00:35 EST, during D-oom, before T-2G-2 and CA)

1. **T-2G-1's heap dump was lost.** `hprof.py` read the CLASS DUMP instance-size field 4 bytes early (offset 56
   instead of 60) and stopped with "unknown subtag 0x0"; `run.sh` then deleted the dump as planned (size
   2,120,554,614 B, sha256 prefix `07a504e2d92ae0eb`, `deleted-dumps.txt`). Fixed (and Thread names resolved through
   `String.value` on this JDK); tested on a ZooKeeper JVM dump. `run.sh` now keeps a dump whose analysis fails.
2. **The RS `.out` loses the JVM's OOM lines.** `hbase-daemon.sh` holds the `.out` open without `O_APPEND` and
   writes its "Killed" message at offset 0 after the kill, overwriting the JVM's `java.lang.OutOfMemoryError` /
   `Dumping heap` / `Executing /bin/sh -c "kill -9 …"` lines (the detector saw them at +24.2 s in T-2G-1; the file
   now holds only the wrapper's two lines). From T-2G-2 on, `run.sh` copies the `.out` as it is written
   (`tail -F` → `rs-out-capture.txt`). T-2G-1 (and D-oom, already running) keep the detector's reading, the
   2.12 GB dump that only `HeapDumpOnOutOfMemoryError` writes, and the wrapper's "Killed" line as evidence.
3. **k₁** (§2.8: "n at the endpoint of the first T-2G run (from its dump)"): T-2G-1 has no dump, so k₁ is taken from
   the **first T-2G run with an analysed dump (T-2G-2)**; CA_N = ⌊0.7 k₁⌋ + k₀ with k₀ from R0(b) (Send-Q + Recv-Q
   / r at the plateau). T-2G-1's n is estimated from JMX (`receivedBytes` and k₀) and recorded as an estimate.
