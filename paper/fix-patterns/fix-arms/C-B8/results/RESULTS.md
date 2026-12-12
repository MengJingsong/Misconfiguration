# A18 option A — C-B8 fix arm (FX): results

*Run 2026-12-11 20:48–21:41 MST on pc34 by a run agent. I wrote nothing into the repository and ran no git
command. Design: `paper/fix-patterns/fix-arms/C-B8/FX-design.md` + `fx.diff` (commit 805f8e810).*

## Verdict

**T (diagnostic condition).** FX meets E1, E2, A1, A2 and U1–U3 in **3/3** runs. The stock control T reached the heap
OOM in replay in **3/3** runs. Every run is valid and none was rerun. Per D8 this counts as tier T. Condition S stays
`verified-OOM · diagnostic`, and pattern P1 does not change.

## Freeze check

- `awk '/^.sha256 of this design at freeze/{exit} {print}' FX-design.md | sha256sum` = `701e8b55…6f806`, which matches.
- `sha256sum fx.diff` = `e27c2674…7f355`, which matches. The copy on the node (`$B/fx.diff`) has the same hash.

## Environment (as recorded)

| Item | Value |
|---|---|
| Node | pc34 (hostname `node0`), x86_64, 40 cores, 251 GiB RAM, `/mydata` 715 GB free, cgroup v2 (`memory` available) |
| JVM | OpenJDK 11.0.33.1 (`/usr/lib/jvm/java-11-openjdk-amd64`); the load client uses the same JVM |
| Base | `/mydata/s4/cassandra-base`: tag `cassandra-5.0.9` (`bf31114`), clean tree, jar `c9caf71d…0659b234`. It was never run or written: after the batch it is still clean, has no `data/` and has the same jar sha |
| Run dir | `B=/mydata/jingsong-oom/a18-fx/C-B8` (D7) |
| T build | `$B/cassandra-stock` (rsync copy of the base), jar `c9caf71d644b8868…0659b234` (unchanged) |
| FX build | `$B/cassandra-fx`: copy of the base + `patch -p1 < fx.diff` + javac of `CommitLogReplayer.java` (frozen command) + `jar uf` of the 8 `CommitLogReplayer*.class`. Jar `0e01cd4c49763da9b30ee036da46d00aa727cedeb81fcef271f565fba6a52151` |
| Build checks (`BUILD.txt`) | one `apache-cassandra*.jar` per copy. `javap` finds 1 `PartitionUpdate.unsharedHeapSize` call in FX and 0 in stock. The jars have the same entry count (5,954) |
| Per run (`arm.log`) | `max=2147483648 swap.max=0` in both phases. Expected jar sha and `jar_count=1`. `removed n sstables` with n = 28–66. `remaining Data.db: 0`. A `Replaying` line in every run |
| Recipe | `arm3.sh <id> 1024 map 5900 150 64 $FS` with `DROP_SSTABLES=1 REPLAY_TIMEOUT=900 KEEP_DUMP=0 HISTO_AFTER=20`, Byteman flush stall 10 s, shipped heap-dump flag (D5) |
| Linger (D6, `LINGER.txt`) | 20:48:54 `Linger=no` → enable-linger, rc 0 → `Linger=yes`; 21:41:09 disable-linger, rc 0 → `Linger=no` |
| Lock | `/mydata/s4/NODE-LOCK` was taken at 20:48:54 (it did not exist before) and removed at 21:41:20. Detached driver PID **195370** was recorded in the lock and in `/mydata/s4/DRIVER-a18fx-C-B8.pid`; the driver deleted that file when it exited |
| Node time | **52 min** (cap 90 min) |

## Runs

Order as frozen: t-1 (gate), fx-1, t-2, fx-2, t-3, fx-3. t-1 reached the OOM, so the gate passed. "acks" = `summ.py` `client_ok`
(load phase).

| Run | Build | Replay outcome | Replay s | OOM (stdout) | `oom_kill` | Max live after Full GC (MiB) | Replay Full GCs | +20 s histogram: live MiB / `Mutation` n | Replayed N | Acks | N / acks | Replay errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| a18-t-s-p64-1g-r1 | stock | died | 44 | yes (`Java heap space`) | – (scope gone) | 992 | 44 | failed (heap full) | – | 17,766 | – | 0 |
| a18-fx-s-p64-1g-r1 | FX | **started** | 445 | no | 0 | **394** | 36 | 373 / **36** | 9,873 | 18,599 | **0.53** | 0 |
| a18-t-s-p64-1g-r2 | stock | died | 42 | yes | – | 1,000 | 42 | failed | – | 18,090 | – | 0 |
| a18-fx-s-p64-1g-r2 | FX | **started** | 486 | no | 0 | **405** | 39 | 405 / **73** | 10,715 | 17,966 | **0.60** | 0 |
| a18-t-s-p64-1g-r3 | stock | died | 61 | yes | 0 | 995 | 79 | failed | – | 18,827 | – | 0 |
| a18-fx-s-p64-1g-r3 | FX | **started** | 439 | no | 0 | **422** | 40 | 381 / **43** | 9,689 | 18,633 | **0.52** | 0 |

- **T dumps** (`hprofhist.py`; the dumps were deleted after analysis with `KEEP_DUMP=0`; no `.hprof` is left): 1,363–1,373 MiB.
  The top holders are the replay payload: `HeapByteBuffer` 391–395 MiB, `byte[]` 237–240, `ArrayCell` 214–218 MiB
  (4.01–4.07 M cells ≈ 680–690 P64 mutations of 5,900 cells), `SingleItemCellPath` 131–133, `BufferCell` 92–93.
  This is the same holder as the case's reference (≈ 733 queued mutations).
- The +20 s `GC.class_histogram` failed in every T run because the heap was full at that point. The case's
  `s-p64-1g-r1` failed the same way. The design does not use this reading for T.
- Replay error lines (`CommitLogReplayException`, `ERROR … CommitLog`, any `^ERROR`) in the replay `system.log`: 0 in all six runs.
- The load phase was the same for both arms: 17.8–18.8 k acks in 150 s, load-phase max live after Full GC 456–474 MiB,
  and 25–34 Full GCs. Each run's `arm.log` says `OOM in load: stdout:1`. That count is a regex artifact: the
  `CompileCommand … Ljava/lang/OutOfMemoryError` line matches the harness's unescaped `.` pattern. It appears in the
  case's reference runs too and is not an OOM.

## Decision per §4

| Rule | Reading | Result |
|---|---|---|
| Validity: T OOM ≥ 2/3; memory.max / swap.max / jar sha / n > 0 in every run | T OOM 3/3, live after Full GC 992–1,000 MiB (≥ 900); all items present | valid |
| E1 started within 900 s | 445 / 486 / 439 s | 3/3 |
| E2 no OOM, no `.hprof`, `oom_kill 0` | none / none / 0 in each FX run | 3/3 |
| A1 `Mutation` ≤ 200 at +20 s | 36 / 73 / 43 (predicted 65–80; T ≈ 680+ in dumps) | 3/3 |
| A2 max live after Full GC ≤ 600 MiB | 394 / 405 / 422 | 3/3 |
| A3 (reported) replay > 90 s | 439–486 s | yes |
| U1 `Log replay complete` | present in each FX run | 3/3 |
| U2 N ≥ 0.25 × acks | 0.53 / 0.60 / 0.52 | 3/3 |
| U3 no replay errors | 0 | 3/3 |
| **Outcome** | | **T (diagnostic condition)** |

Observations, not part of the rule:
- FX replay took 7.3–8.1 min, about 2× the count-64 analogue that the design used for its estimate (173–214 s on
  aarch64). With the reader now waiting on the 10 s stalled flushes at a ≈ 64 MiB heap bound, it advances in steps
  of roughly one segment per 22 s.
- x86 reached the stock OOM earlier (42–61 s) than the aarch64 reference (40–127 s), as §4 predicted.
- FX replayed about 9.7–10.7 k mutations, 0.52–0.60 of acks. This is higher than the case's aarch64 runs
  (0.29–0.43); x86 retains more log per run (commit log 529–593 MiB at the kill).

## Deviations

Mechanics only; see `amendments.md`. AM1: the driver's wait pattern excludes the driver's own PID. AM2: the order to
use if t-1 started but t-2 OOMed; this case did not arise. AM3: the JVM-arguments excerpt in `collect.sh` reads from the
first run instead of `cal1`. Notes: the patched classes were compiled without `-g`, as the frozen command has no
`-g`; the driver implements the §8 cap, STOP and validity checks. No load, arm, prediction or threshold was changed.

## What is left on pc34

- No Cassandra, B8Load, driver, arm3 or systemd-run scope process of ours (`ps -u`, `pgrep -u jason92 java`: none).
  No `NODE-LOCK`, no DRIVER PID file, no `.hprof`. Linger is `no`.
- Kept until the owner releases them (§7): `$B/runs/` (96 MB), `$B/cassandra-stock` (956 MB) and `$B/cassandra-fx`
  (845 MB). Each copy includes the `data/` of its last run (538 / 427 MB), which arm3 clears at the start of a
  run. Also kept: `$B/harness/`, `$B/harness-orig/`, `$B/loadcls/`, `$B/build-fx/`, `$B/excerpts/`.

## Files here

`RESULTS.md`, `summary.json`, `amendments.md`, `BUILD.txt`, `LINGER.txt`, `batch.log`, `excerpts/` (the
`collect.sh` output: arm-outcomes, summary, replay histograms, oom-evidence, timelines, Full GCs, JVM args),
`dump-hists/` (T dump histograms, FX +20 s histogram heads), `harness-adapted/` (the changed scripts + SHA256SUMS).
