# A18 option A — C-B8 fix arm (FX): design for freeze (DRAFT, not run)

*Written 2026-12-11 by a read-only design agent of the A18 session. Nothing was run; node checks were read-only
(`ls`/`df`/`cat`/`sha256sum`/`grep`). Repo paths are relative to `/proj/misconfiguration-PG0/git-repos/Misconfiguration`;
`CASE` = `experiments/OOM-exp/cassandra/cases/bypass/commitlog_max_outstanding_replay_bytes-accounting-mismatch/`.
The case has no `amendments.md`; its amendments are in `CASE/design/B8-design.md` (A1, A2).*

## 1. Recorded fix (source, quote)

- `CASE/commitlog_max_outstanding_replay_bytes--accounting-mismatch.md:195-196`: "Counting replay mutations by heap
  size (or `count=64`) removes it." (`labels.jsonl` C-B8: source `case-text`, tier S, P1.)
- Same file `:218`: "a patch charging `unsharedHeapSize()` as the V4 intervention for an upstream report";
  `:209-210`: "Not run: … a diagnostic build charging heap size (the count intervention stands in for it)".
- `:184-187` names the bound: CASSANDRA-8639 proposed `cell.unsharedHeapSize()`; the committed fix counts serialized
  bytes against the 64 MiB `MAX_OUTSTANDING_REPLAY_BYTES` (`CommitLogReplayer.java:75`).
- Code site (5.0.9, `systems/cassandra/source/`, identical sha256 on pc34): `CommitLogReplayer.handleMutation`
  `:512-531` — `pendingMutationBytes += size;` (`:517`), `initiateMutation(m, desc.id, size, …)` (`:518-522`), drain
  `pendingMutationBytes -= FBUtilities.waitOnFuture(futures.poll());` (`:529`). The future returns the `size` it was
  given (`MutationInitiator.initiateMutation` `:284-332`, `Stage.MUTATION.submit(runnable, serializedSize)` `:331`).
  `Mutation` has no `unsharedHeapSize()`; `PartitionUpdate.unsharedHeapSize()` is at `PartitionUpdate.java:357-361`.

**Most literal reading (frozen here):** charge Σ `PartitionUpdate.unsharedHeapSize()` of the mutation instead of
`size`, in both places, against the existing 64 MiB bound; nothing else changes (count bound 1,024 kept, no new
property, the N3 cached serialized copy not added). Owner decisions D1-D3 (§9) confirm this reading.

## 2. Diff and build

`fx.diff` (next to this file; sha256 `e27c2674486491b6690b752c39485ede9fc40160df6f4557cbd9de884847f355`), against
`src/java/org/apache/cassandra/db/commitlog/CommitLogReplayer.java` of tag `cassandra-5.0.9` (file sha256 prefix
`793f2d19c3c9b860`, the same in the repo's `systems/cassandra/source/` and on `pc34:/mydata/s4/cassandra-base`),
applies with `patch -p1` from the tree root (dry run checked). One file, +7/-2:

```java
        // A18 FX (C-B8): charge the heap the deserialized mutation holds, not its serialized size
        long heapSize = 0;
        for (PartitionUpdate upd : m.getPartitionUpdates())
            heapSize += upd.unsharedHeapSize();
        int charge = (int) Math.min(Integer.MAX_VALUE, heapSize);
        pendingMutationBytes += charge;
        futures.offer(mutationInitiator.initiateMutation(m, desc.id, charge, entryLocation, this));
```

The future now returns `charge`, so the drain at `:529` subtracts the same unit. `PartitionUpdate` is already imported.

**pc34 as checked 2026-12-11 14:21 EST (read-only):** x86_64, 40 cores (Xeon E5-2660 v3), 251 GiB, `/mydata` 715 GB
free; `/mydata/s4/cassandra-base` = git tag `cassandra-5.0.9` (`bf31114d`), clean tree, built 2026-12-07,
`build/apache-cassandra-5.0.9-SNAPSHOT.jar` sha256 `c9caf71d…0659b234`; Byteman 4.0.20 in `build/lib/jars/`; OpenJDK
11.0.33.1 (case: 11.0.33 on aarch64), JDK 8 also present, `ant` present; no `data/`, no java process, no `NODE-LOCK`;
cgroup v2 with `memory`; **`Linger=no`** for the user (handled per D6, §7). `/mydata/jingsong-oom/` holds `a17-R20`, `a17-U18`.
`bin/cassandra.in.sh:31-43` puts only `build/apache-cassandra*.jar` on the classpath and refuses to start if there are
two such jars, so the patched jar must replace the one in the FX copy, never sit next to it.

**Build (patched jar only; base build untouched).** `B=/mydata/jingsong-oom/a18-fx/C-B8`, `J=/usr/lib/jvm/java-11-openjdk-amd64/bin`:
1. `rsync -a --exclude data --exclude logs /mydata/s4/cassandra-base/ $B/cassandra-stock/` and the same to
   `$B/cassandra-fx/`. `/mydata/s4/cassandra-base` is never run and never written.
2. `scp` `fx.diff` to `$B/fx.diff`; `cd $B/cassandra-fx && patch -p1 < $B/fx.diff`.
3. `$J/javac -proc:none -implicit:none -sourcepath '' --release 11 -nowarn -cp "$B/cassandra-stock/build/apache-cassandra-5.0.9-SNAPSHOT.jar:$B/cassandra-stock/build/lib/jars/*:$B/cassandra-stock/lib/*" -d $B/build-fx/classes $B/cassandra-fx/src/java/org/apache/cassandra/db/commitlog/CommitLogReplayer.java`
   → expect the 8 `CommitLogReplayer*.class` files the stock build has.
4. `cd $B/build-fx/classes && $J/jar uf $B/cassandra-fx/build/apache-cassandra-5.0.9-SNAPSHOT.jar org/apache/cassandra/db/commitlog/CommitLogReplayer*.class`.
5. Checks, recorded in `$B/build-fx/BUILD.txt`: both jars' sha256 (stock must still be `c9caf71d…`); `javap -c -p`
   of `CommitLogReplayer` from the FX jar calls `PartitionUpdate.unsharedHeapSize` and the stock jar does not;
   `unzip -l` shows the same entry count in both jars.
   Fallback if step 3 fails: `ant jar` in `$B/cassandra-fx` (its dependency cache on pc34 was not checked), same checks.
- **T** runs use `$B/cassandra-stock` (unpatched). **FX** runs use `$B/cassandra-fx`. Same yaml, JVM options, Byteman.

## 3. Arms (condition S, frozen in the case; P64 load, 1 GiB, container 2 GiB, swap 0)

All runs use `arm3.sh <run> 1024 map 5900 150 64 $FS` with `DROP_SSTABLES=1 REPLAY_TIMEOUT=900 KEEP_DUMP=0 HISTO_AFTER=20`,
`FS="-javaagent:$BM=boot:$BM,script:$B/harness/flush-stall.btm -Db8.flushdelay=10000"` and `BM` = the run's own
`build/lib/jars/byteman-4.0.20.jar`. This is the recipe of the frozen S arm's first run `s-p64-1g-r1` and of the
count-64 intervention's first run (`CASE/harness/batch5.sh:11-14`); r2/r3 added `-XX:-HeapDumpOnOutOfMemoryError` only to
save time (`batch6.sh:2-3`). Here all six runs use the r1 recipe, with the shipped dump flag (dump → `hprofhist.py` → deleted): D5.

| Arm | Build | Runs | Purpose |
|---|---|---|---|
| **T** (stock control, x86) | `cassandra-stock` | 3 | the S endpoint on this node class (owner: arches are not pooled) |
| **FX** | `cassandra-fx` | 3 | the recorded fix under the same workload |

Order: `t-1` first (gate, §8), then `fx-1, t-2, fx-2, t-3, fx-3` (interleaved against drift). Run ids
`a18-t-s-p64-1g-r<n>`, `a18-fx-s-p64-1g-r<n>`. Nothing else differs between T and FX (env `CDIR` selects the copy).

## 4. Predictions and decision rule (numbers from the case, aarch64 ms0625)

Reference: S stock 1 GiB heap OOM in replay 3/3 after 40-127 s, live after Full GC 1,010-1,014 MiB, dump ≈ 733 queued
P64 mutations (`:136-147`); count-64 0/3 OOM, started after 173-214 s, 3,178-3,198 replayed (r2, r3), 65 live `Mutation`s
at +20 s, 311-383 MiB max live after Full GC (`:137-143`); ledger: 0.93 MiB held per P64 mutation, ≈ 155 B per cell
(`:164`). Predicted charge per P64 mutation ≈ 5,900 × (ArrayCell + value `byte[]` + `SingleItemCellPath` + buffer)
≈ 0.85-0.95 MiB, so the 64 MiB bound admits ≈ 67-75 mutations (vs 1,024).

**T (stock, x86):** heap OOM in replay in each run (`java.lang.OutOfMemoryError: Java heap space` in replay
`stdout.txt`/`system.log`, `outcome=died`), live after Full GC ≥ 900 MiB. x86 reads faster than aarch64, so an earlier
OOM is expected, not a later one.

**FX, per run — endpoint absent** iff all of:
- E1 `replay: outcome=started` (`Starting listening for CQL clients`) within `REPLAY_TIMEOUT` = 900 s;
- E2 no `OutOfMemoryError` in replay `stdout.txt`/`system.log`, no `.hprof`, `memory.events` `oom_kill 0`.

**Fix acted** (reading that the bound now binds), all of:
- A1 at +20 s after `Replaying`: live `Mutation` count ≤ 200 (predicted 65-80; T ≈ 700-1,025). If replay ended
  before +20 s, A1 is replaced by A2 alone.
- A2 max live after any replay Full GC ≤ 600 MiB (count-64: 311-383; stock 1,010-1,014).
- A3 (reported, not in the rule) replay duration > 90 s, i.e. the reader waits for stalled appliers (count-64
  173-214 s; X without stall 45-51 s on aarch64).

**Useful work (T vs T-), all of:** U1 `Log replay complete, N replayed mutations` present; U2 **N ≥ 0.25 × that run's
client acks of the load phase** (`summ.py` `client_ok`; D4 as revised by D10, frozen); U3 no replay
error lines (`CommitLogReplayException`, `ERROR … CommitLog`) in `system.log`. The patch only changes when the
reader waits; it cannot refuse a mutation, so a T- outcome means U2/U3 failed for some other reason and is reported as
such.

**Why 0.25 (D10, owner 2026-12-11).** In the case's own runs of this workload the replayed count is 0.29-0.43 × the
load's acks even when nothing is refused (count-64 `s-int64-1g-r1/r2/r3`: N = 3,907 / 3,178 / 3,198 vs acks 9,024 /
9,625 / 8,918; X runs 0.29-0.36; `CASE/logs/summary.txt`), because flushed commit-log segments are recycled during the
load and `DROP_SSTABLES=1` deletes those flushes. The first decided floor (0.9 × acks) would label a working fix T-;
0.25 × acks sits below every pre-existing reading and is set from those readings only, not from any FX run.

**Decision (after all runs):**
- Validity: T must reach the OOM in ≥ 2/3 runs on pc34, else the comparison is void (stop rule, §8). Every run's
  `arm.log` must show `memory.max 2147483648`, `swap.max 0`, the expected jar sha256, `removed n sstables` with n > 0.
- **T (tier T)**: FX meets E1, E2, A1/A2, U1-U3 in **3/3**, and T reached the OOM in ≥ 2/3 (3/3 expected). Recorded
  as **"T (diagnostic condition)"** (D8): S is `verified-OOM · diagnostic`; it counts as tier T.
- **T-**: E1, E2 in 3/3 but U fails in any run.
- **Fix failed**: any FX run with E1 or E2 false (OOM, or no CQL within 900 s), or A2 false (bound did not limit the
  held bytes). An FX OOM led by a holder other than replay `ArrayCell`s (dump histogram) is still "fix failed", with the
  holder noted.
- Result goes to a CODEBOOK "Revisions"-style addendum. The pattern (P1) does not change.

## 5. Instruments (all reused from the case)

`arm3.sh` (arm log, cgroup limits, `memcur.txt` 1 s, `Replaying`/`Log replay complete` lines, mid-replay
`GC.class_histogram` via `HISTO_AFTER`, `memory.events`), `gcsum.py` (G1 log: Full GCs, max live after Full GC,
worst-60 s STW), `summ.py` (outcome, N, tail memtable charge, client acks, histograms), `hprofhist.py` (dump class
histogram), `collect.sh` (excerpts), `load.sh`/`B8Load.java` (P64 client), `flush-stall.btm`. Added: the jar sha256 line
in `arm.log` (no new measurement).

## 6. Harness adaptation (copy to `$B/harness/`; never write into the repository)

Copy `CASE/harness/*` to `pc34:$B/harness/` with `scp` (read from the repo, written only on the node). Changes:
- `arm3.sh:10` `C=/mydata/b8/cassandra H=/mydata/b8/harness R=/mydata/b8/runs/$RUN` → `C=${CDIR:?}`,
  `H=$B/harness`, `R=$B/runs/$RUN`. Add guards: refuse if `readlink -f $C` is `/mydata/s4/cassandra-base` (`:30` runs
  `rm -rf $C/data $C/logs`) or `$R` already exists; log `sha256sum $C/build/apache-cassandra-*.jar` and the count of
  `build/apache-cassandra*.jar` (must be 1).
- `arm3.sh:17` unit name `b8-$RUN-…` → `a18fx-$RUN-…`; `systemd-run --user --scope` needs the user manager for the
  whole batch: linger is enabled for the batch (D6, §7).
- `arm3.sh:52` (`rm -f …/nb-*`): after it, log the remaining `*-Data.db` count; must be 0 (5.0.9's default
  `storage_compatibility_mode: CASSANDRA_4` writes `nb`).
- `arm3.sh:59` greps `CommitLog.java:206 - Replaying`; `CommitLog.java` is unchanged, so the line number holds.
- `load.sh:28-31`: `/mydata/b8/cassandra` → `$B/cassandra-stock`, `/mydata/b8/loadcls` → `$B/loadcls`; compile once
  with `load.sh --compile`. The client is the same for both arms.
- `batch6.sh` → new `batch-fx.sh`: `cd $B`; wait pattern `^bash harness/(batch-fx|arm3)\.sh`; per run `CDIR=…`,
  `BM=$CDIR/build/lib/jars/byteman-4.0.20.jar`, script path `$B/harness/flush-stall.btm`; writes its PID to
  `/mydata/s4/DRIVER-a18fx-C-B8.pid` and deletes it at the end; `STOP` file `$B/STOP` checked between runs.
- `collect.sh`: `/mydata/b8` → `$B`. `summ.py`, `gcsum.py`, `hprofhist.py`: unchanged (path arguments).
- **Time guards kept as frozen:** node up ≤ 300 s (`:33`), load 150 s (`:39`), client `LSECS+60` (`:36`), replay
  ≤ 900 s (`REPLAY_TIMEOUT`), histogram `timeout 180` (`:62`), stop 60 s then `kill -9` (`:25-26`), `HISTO_AFTER=20`.
- Excerpts (`collect.sh` output, BUILD.txt) are copied into the repository later by the top-level session only.

## 7. Node lock and cleanup

- Before anything on pc34: no `CassandraDaemon`/`B8Load` process (`ps -u $(id -un) -o pid=,args=`, not `pgrep -f`);
  `mkdir /mydata/s4/NODE-LOCK` and write one owner line (`a18-fx C-B8 <session> <start time>`) inside. If held: wait
  ≤ 60 min, then report blocked. Hold the lock from staging to cleanup.
- Linger (D6): after taking the lock, `loginctl show-user $(id -un) -p Linger` (expect `no`), then
  `sudo -n loginctl enable-linger $(id -un)` and `show-user` again; both outputs with times go to `$B/LINGER.txt`.
- After the last run (or a stop): `arm3.sh` already stops the daemon; then check no `CassandraDaemon`, `B8Load`,
  `batch-fx.sh`, `arm3.sh`, `systemd-run` scope of ours remains (kill by PID), delete the DRIVER PID file, check no
  `.hprof` is left in `$B/runs/*/dumps`; `sudo -n loginctl disable-linger $(id -un)` and `show-user` (expect
  `Linger=no`), appended to `$B/LINGER.txt`; then `rm -rf /mydata/s4/NODE-LOCK`. Keep `$B/runs/` and both Cassandra copies (≈ 0.5 GB
  each) until the owner releases them. Report what is left.

## 8. Node-time budget and stop rule

- Estimate per run: node start ≈ 50 s, load 150-175 s, kill, replay: T ≈ 1-2.5 min to OOM, FX ≈ 3-4 min (count-64
  analogue), teardown + dump histogram ≈ 1 min. T ≈ 6 min, FX ≈ 8 min; 6 runs ≈ 45 min; staging + build + linger
  ≈ 15 min. **Total ≈ 1 h; cap 1.5 h of node time.** If the gate stops the batch: ≈ 30 min (2 T runs + staging).
- Gate: if `t-1` starts (no OOM), run `t-2` next; if both start, **stop**, run no FX, report "S endpoint not reproduced on
  x86" (D9). If `t-1` OOMs, continue the interleaved order. An FX failure does not stop the batch (all 3 FX runs are
  reported). At the cap: finish the current run, stop, record what ran.
- An invalid run (wrong jar sha, `memory.max` not 2 GiB, n = 0 sstables removed, no `Replaying` line) is rerun once
  with the same id + `b`; a second invalid run stops the batch.

## 9. Owner decisions (2026-12-11; all as recommended, via the coordinator)

- D1 Unit: Σ `PartitionUpdate.unsharedHeapSize()` only; the N3 cached serialized copy is not charged.
- D2 Plumbing: the charge goes through `initiateMutation`'s size parameter (the future returns it; the drain subtracts it).
- D3 Clamp `(int) Math.min(Integer.MAX_VALUE, …)` kept.
- D4 Useful-work floor: N ≥ 0.9 × that run's client acks of the load phase (superseded by D10).
- D10 (owner, 2026-12-11, after the freeze blocker was shown): N ≥ 0.25 × that run's client acks of the load phase, set from the case's pre-existing runs (0.29-0.43), frozen.
- D5 All six runs use the `s-p64-1g-r1` recipe (shipped dump flag, `HISTO_AFTER=20`, `KEEP_DUMP=0`).
- D6 `sudo -n loginctl enable-linger $(id -un)` before the batch, `disable-linger` after it, both recorded (§7).
- D7 Run dir `/mydata/jingsong-oom/a18-fx/C-B8/` on pc34.
- D8 A 3/3 pass counts as tier T, recorded as "T (diagnostic condition)".
- D9 If the stock T gate (§8) does not OOM on pc34: stop and report; FX not run.


`sha256 of this design at freeze: 701e8b554e2828723bcbe340e01497e4df41ba3200c40e4047aca92016d2f806` · over the lines before this one (`awk '/^.sha256 of this design at freeze/{exit} {print}' FX-design.md | sha256sum`), frozen 2026-12-11; fx.diff sha256 e27c2674486491b6690b752c39485ede9fc40160df6f4557cbd9de884847f355
