# hbase:B1 stage 2 — running notes (for a resumed agent)

Times are pc75's clock (MST, UTC−7) unless marked.

- 2026-12-08 21:58 MST: freeze check OK (sha256 §1–§2 = `b981aa9e…4cb4ac1`, the stated hash).
- 21:59 MST: node lock taken on `pc75`: `/mydata/s4/NODE-LOCK/owner` = `jingsong-hbase-oom B1 HRegion.reckonDeltasByStore--duplicate-qualifier-append-builds-k-merged-cells Tue Dec  8 09:59:21 PM MST 2026`.
  Before: no java process, no listener on 2181/16000–16030. Node: 40 cores, 125 GiB, swap 8 GiB partition (`/dev/sda99`,
  0 B used; the RS runs in a systemd scope with `MemorySwapMax=0`).
- `/mydata/jingsong-oom-hbase/` created (root-owned `/mydata`; `sudo mkdir` + `chown jason92`).
- 22:00–22:02: source copy `~/hbase-2.6.7` (session node, no `.git`) → `pc75:/mydata/jingsong-oom-hbase/B1/src`; patch
  applied (= design §2.8 diff; exact diff `harness/intervention/dedupe.diff`); `mvn -B -o -pl hbase-server package
  -DskipTests -Dmaven.javadoc.skip=true -Dhadoop.profile=3.0` BUILD SUCCESS 56 s (log `B1/build-patched.log`);
  `B1/dist-patched` = copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` with the rebuilt `lib/hbase-server-2.6.7.jar`
  (sha256 in `harness/intervention/jars.sha256`; `HRegion$MutationBatchOperation.class` 33,374 → 33,424 B).
- Harness on node: `/mydata/jingsong-oom-hbase/B1/harness/` (copy of `harness/` here; `classes/` compiled with JDK 8 javac
  against `bin/hbase classpath`). Runs: `/mydata/jingsong-oom-hbase/B1/runs/<run>/` (`run.log` = the run's console).
- Driver: `run.sh <run> <heap> <dist> <dump> <wait-s> "<load>"`, sequential; batch driver `batch.sh` (see below).

## Run log
- 22:06–22:09: harness smoke run `runs/smoke` (load `get r` only, 2 GiB; not a design reading): bring-up 17 s, setup OK,
  B = 48.8 MB (histo-pre), victim 1,336 ok / 0 fail, scope `memory.max=max`, `memory.swap.max=0`; nothing left running.
  `hprof_scan.py` checked on a toy OOM dump (thread name, frames, ArrayList → 23 × byte[10,485,701]).
- 22:11: batch A started detached: `harness/batch.sh harness/spec-a.txt >> B1/batch.log` (driver PID in `B1/DRIVER.pid`,
  777461). Spec A = R0, CAL-20/40/80/160, T-2G-1..3, CA-2G-1..3, CB-1..3, I-2G-1..3, I-tp, T-4G, T-8G, T-16G.
  Spec B (after A) = T-def-1..3, CA-def-1..3, I-def. To stop: `touch B1/STOP` (ends before the next run).
  To resume: rerun the batch with the same spec; existing run folders are skipped (delete a half-done run folder first).
- 22:11–22:29 batch A: R0 (RS up), CAL-20 (ok), CAL-40 (ok, 19 s), CAL-80 and CAL-160 (RS killed; first OOM in the
  AsyncFSWAL consumer: success-path WAL buffer), T-2G-1 (RS killed +6.0 s; dump: handler=29 in reckonDeltasByStore,
  192 × byte[10,485,701] = 97.6 %).
- 22:30: H1 (LogVMOutput → `logs/rs-vm.log`) installed in place → broke T-2G-1's tail and the first T-2G-2 (H2,
  `amendments.md`). 22:31–22:35: batch stopped, all leftover processes killed by PID (node clean: no java, no listener),
  T-2G-1 finished by hand, first T-2G-2 moved to `runs/T-2G-2-invalid`.
- 22:31 (batch restarted, PID 792360, same spec-a; finished runs skipped). Harness files now installed via `mv`.
- 22:34: H1 addendum (`rs-vm-%p.log`, zkcli overwrote `rs-vm.log`). 22:31–23:06: T-2G-2, T-2G-3 (killed +6.0 s, k = 192
  each), CA-2G-1..3, CB-1..3, I-2G-1..3, I-tp: all as predicted (no OOM in controls/intervention).
- 23:08: chained waiter (PID 819267) starts batch B (`spec-b.txt`) when batch A's `DRIVER.pid` disappears (unless `STOP`).
- 23:08–23:45: T-4G, T-8G, T-16G (all killed), batch B: T-def-1..3 (killed +74.4/+65.9/+202.2 s; k = 3,043), CA-def-1..3,
  I-def (no OOM). Batch done 23:44:53.
- 23:45–23:46: node checked clean (no JVM, no listener, no scope), excerpts copied to `logs/`, `dist-patched` and `src`
  deleted, `/mydata/jingsong-oom-hbase/B1` = 45 MB, node lock removed. Stage 2 finished; §3–§4 filled.
