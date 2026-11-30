# newSize-copy-size--autonomous — stage-4 results  <!-- file: results/newSize-copy-size--autonomous.md; written outside the repo at ~/writeup-ext/out/o145/results.md -->

> **Case:** `newSize-copy-size--autonomous` (stage-3 order 145, extension set, band B; filed case file `experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/newSize-copy-size--autonomous.md`; the amended copy is `~/writeup-ext/out/o145/case-amended.md`, outside the repo). Typed at stage 3 as `runtime-queried` / `not-a-case`: the constraint is a method argument that nothing in the tree calls.
>
> **Status:** verdict filed (2026-11-29). Run 1 is done at both tiers and self-checked. There is no run 2. Nothing was committed or pushed (results and harness are outside the repo, as instructed).
>
> **Outcome class:** **true negative** (estimate `negative`, effect `does not cap`; unit and cluster tiers both Confirmed). See the [definition](../../../stage4-runtime-verification/README.md#outcome-class).
>
> **Agent:** autonomous (the suffix of the case-file stem). Below, "§9a" means each tier's predictions and readings table: B2f/B2g for the unit tier and B3f/B3g for the cluster tier. "§9b–§9e" means B2a–B2e or B3a–B3e. The case file's feedback section is section D. The run was done as Jingsong by a fresh stage-4 agent (Claude Opus 5.5, `claude-opus-5-5`) on 2026-11-29. `~/writeup-ext/out/o145/newSize-copy-size--autonomous.md` is the stage-3 draft, identical to the filed file (same sha256); it was not changed.

## 1. Before run 1: design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed file sha256 `28bbcaa59b77e37eadd1245bd4d292c064aa3763dd9c081959b3cfcd341e66b1` (matches `_INDEX.md` §4 row for order 145); repo HEAD at the audit `20a31663b`. **The audit added five dated amendments before any reading** (2026-11-29: a citation fix, A-1 host and paths, A-2 how to edit the yaml, A-3 stress build, A-4 process check). **sha256 after them, frozen before any build output was read or any test run: `e86efeab06ff2d934d747ba638be99d3bfb958bec70a245f4529848023bde2e0`** (`run1/FROZEN-sha256.txt`, with the time; a copy of the frozen text is `run1/case-frozen-copy.md`). B1, B2f, B2g, B3f and B3g are byte-identical to the filed file (checked with `diff`). For the hash with section D filled, see §8. |
| **Harness** | `~/writeup-ext/out/o145/harness/`, not committed: `RefCountedMemoryCopyO145Test.java` `4b8dea2f…` (verbatim from B2e), `rcm.btm` `e6b11223…` and `blobs.yaml` `41c130d8…` (verbatim from B3a/B3c), `RcmRuleCheckO145Test.java` `a9fb000d…` (instrument check only), `unit.sh` `cad2dbed…`, `cluster.sh` `a835889a…` (B3e as a script, with the defect-2 fix), `edit_yaml.py` `32981a7b…` (B3a keys per amendment A-2, verified by YAML load), `summarize_unit.py` `ad126801…` (rejoins the fragmented `O145` log lines; defect 1). md5 shown. |
| **Instrument checks** | **BMUnit rule known-answer** (`run1/unit/unit-check.log`): the B2e `@BMRule`, applied to a direct `RefCountedMemory.copy(1 MiB)`, gave `copies=1`; a second call through a `Memory`-typed reference (the bridge) gave `copies=2`. So any path that reaches :60 counts exactly once, and `copies = 0` is not a blind rule. **Byteman script check:** `org.jboss.byteman.check.TestScript` parsed and type-checked both rules of `rcm.btm` against `RefCountedMemory` ("0 parse errors, 0 type errors"; the 2 "errors" it reports are it trying to open the `-cp` argument and the classpath as script files, a misuse of the tool's arguments, not a rule error). On the node the `RCM.alloc` rule fired 323,521 / 448,308 times, which shows the script was injected into the class that holds `copy`. **YAML:** `edit_yaml.py` loaded the edited file and compared every B3a key (`bad={}`, seeds `127.0.0.1:17145`) before each start (`run1/cluster/cluster.log`). **Row cache:** each start logged `Initializing row cache with capacity of 0 / 64 / 512 MiBs` (`run1/cluster/run-*/rowcache-init.txt`). |
| **Tiers and values** | **Unit (B2):** part 1 `newSize` ∈ {16, 64, 128, 512, 4096 MiB} against a 128 MiB source, plus 0 and 1 TiB; part 2 (positive control) `SerializingCache` capacity C ∈ {32, 128 MiB} with 512 × 1 MiB puts; static bytecode scan of `build/classes`. **Cluster (B3):** one node, `row_cache_size` ∈ {0, 64, 512 MiB} with `SerializingCacheProvider`, 32,768 × 64 KiB partitions inserted, two read passes of 65,536 reads, and for 512 MiB a runtime shrink to 64 MiB plus a third read pass. |
| **Audit bottom line** | **Ready after amendments** (2026-11-29) |

### 1.1 Design audit

Estimate: **negative**. `newSize` is the argument of `RefCountedMemory.copy(long)`; nothing calls the method, and when it is called the allocation is exactly `newSize`, the `Math.min` at :60 only bounding the copy length.

Citations spot-checked against the pinned source (`systems/cassandra/source/`, `cassandra-5.0.9`, `git status` clean):
- `RefCountedMemory.java:24-73` (`copy` at :57-62, `unreference` → `super.free()` at :51-55; `free()` throws at :64-67)
- `Memory.java:59-70` (constructor: `bytes <= 0` → `AssertionError`, `peer == 0` → `OutOfMemoryError`), `:97` `setMemory`, `:158` `getByte`, `:197-201` `checkBounds`, `:204-209` `put`, `:211-216` `copy`; **`size()` is at :230-234, not :220-224** (citation amendment)
- `SerializingCache.java:46-59` (Caffeine `maximumWeight`, `ImmediateExecutor`, eviction → `unreference`), `:62-75` (`create` overloads and the size weigher), `:91-117` (`serialize`), `:124-127` `setCapacity`, `:134`/`:139` `size()`/`weightedSize()`
- `SerializingCacheProvider.java:33` (`row_cache_size` × 1 MiB), `CacheService.java:144-147` (`NopCacheProvider` when `row_cache_size` is 0)
- `SinglePartitionReadCommand.java:560-561` (sentinel `putIfAbsent`), `:607` (`replace`)
- `.copy(` call sites with receiver `SafeMemory`: `SafeMemoryWriter.java:58`, `CompressionMetadata.java:368, 418`. A text search for `RefCountedMemory` in `src`, `test` and `tools` finds only `RefCountedMemory.java` and `SerializingCache.java`
- `conf/cassandra-env.sh:235` (`JMX_PORT="7199"`), `:143-144` (`MALLOC_ARENA_MAX=4`), `:307` (`JVM_EXTRA_OPTS`); `conf/jvm-server.options:128` (`AlwaysPreTouch`); `build.xml:232, 269` (`-Djdk.attach.allowAttachSelf=true` for test JVMs, which BMUnit needs), `:577`, `:1017` (`build-test` depends on `stress-build`); no `newenvironment` in `build.xml`, so the forked JUnit JVM inherits `MALLOC_MMAP_THRESHOLD_`; `Config.java:1192-1197` (`disk_access_mode: standard` is valid)

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: off-heap native bytes allocated by `RefCountedMemory` (`Memory` → `MemoryUtil.allocate`). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met (unit) / other approach (cluster) | Unit: five `newSize` values straddling S = 128 MiB up to 32 × S, plus 0 and 1 TiB. `newSize` has no default (A1). Cluster: `newSize` cannot be set on a node (no caller); B3b says why and varies `row_cache_size` (0/64/512 MiB) plus a runtime shrink, counting `copy` invocations — the "another approach" the README allows. |
| A. Core question | real resource measured, not only the counter | Met | Unit: `VmRSS` before/after copy, after a full touch and after free, with a fixed mmap threshold; plus `c.size()`. Cluster: `RssAnon` sampled every 5 s besides `nodetool info`'s Row Cache size. Gap named (B2d, B3d): glibc internals; RSS is a proxy, noisy by a few MiB, and may plateau after eviction. |
| A. Core question | usage driven to the limit and past it | Met | Unit: `newSize` up to 32 × S and to 1 TiB (beyond RAM + swap). Cluster: 2 GiB of cacheable rows against 64/512 MiB (4× to 32× over). |
| A. Core question | positive control for a negative estimate | Met | Unit part 2: `SerializingCache` capacity binds on the same `RefCountedMemory` allocations (32 vs 128 MiB). Cluster: `row_cache_size` 0/64/512 MiB on the same instruments. |
| B. Logic | mapped "How this verifies" block | Met | Hypothesis B1 (a) never invoked, (b) not a cap; test B2b–e / B3b–e; prediction B2f / B3f; refuted-if = B2g rows 2, 3, 5 and B3g row 1. |
| B. Logic | prediction in numbers | Met | B2f gives `size`, `copied` and RSS deltas per `n` (± 8 MiB), entries 31/127, static counts 0/0/≥3. B3f gives Row Cache size bounds, `RssAnon` growth bands and counts per C. |
| B. Logic | every plausible outcome has a row | Partly | Rows exist for confirmed, allocation capped (refuted), caller exists (refuted), copies > 0, control did not bind, instrument blind (unit); copy > 0, confirmed, path not exercised, RSS blind, leaky cache (cluster). There is no row for a blind Byteman rule (a vacuous `copies = 0`); step 1 covers it with a known-answer check (§1 Instrument checks), left as a recommendation. |
| B. Logic | confirmation needs ceiling-follows-knob and disallow evidence | Met (negative form) | For "does not cap": allocation = `n` for every granted `n` with no Cassandra-level refusal (the only refusals are the `> 0` guard and malloc's OOME), and a positive control that moves. There is no disallow branch at :60 to fire (A3.2). |
| B. Logic | alternatives and their controls | Met | B2h/B3h: touch step proves RSS sees the allocation; `n` on both sides of S separates "follows `newSize`" from "follows the source"; C = 0 baseline; `RCM.alloc` count rules out a vacuous zero on the node; runtime shrink exercises the resize path. |
| C. Specific | a human can follow it | Met | Estimate/Ground lines, A3 and B1. |
| C. Specific | an AI can run it without re-deriving | Met after amendments | The paths named a host layout this node does not have (A-1); most yaml keys are commented out in the shipped file, so "edit in place" needed a rule (A-2); `ant stress-build` is already part of `build-test` (A-3). |
| C. Specific | values, commands, observables exact | Met | Test code, commands, ports, yaml keys, sampling (5 s), stress sizes and stop steps are given. |
| D. Runnable | prerequisites exist or are listed | Met | `ms0625`: JDK 11.0.33, Ant 1.10.12, Byteman 4.0.20 jars in `cassandra-base/build/lib/jars`. The base copy lacks `src/`, `test/`, `.build/` (environment.md), so the repo source is copied over it and rebuilt (A-1). |
| D. Runnable | workload arithmetic | Met | Unit: 4 GiB touch with 61 GiB `MemAvailable` (B4 asks ≥ 16 GiB); `vm.overcommit_memory` = 0, so the 1 TiB value runs. Cluster: 2 GiB data + commit log ≈ 4–6 GiB on `/mydata` (27 GB free); heap 2 GiB + cache ≤ 512 MiB on 62 GiB RAM. |
| D. Runnable | load-bearing citations spot-checked | Met | All match the pinned source except the `Memory.size()` line range (amended, citation only). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Citation: `Memory.size()` is at `Memory.java:230-234`. | Applied, 2026-11-29 amendment (before the freeze) | Wrong line citation; reading-independent. |
| 2 | A-1: run on `ms0625` under `/mydata/jingsong-cass-s4/o145`, build copy `$W/src` made from `cassandra-base` + the repo source. | Applied, 2026-11-29 | The filed paths (`/mydata/o145`, `~/cassandra-5.0.9`) do not exist here; environment.md prescribes this layout. |
| 3 | A-2: how to set yaml keys that are only commented in the shipped file; verify by YAML load. | Applied, 2026-11-29 | "Edit in place" was ambiguous for eight commented keys. |
| 4 | A-3: no separate `ant stress-build`. | Applied, 2026-11-29 | `build-test` depends on it. |
| 5 | A-4: leftover check with `ps … grep '[C]assandraDaemon'`. | Applied, 2026-11-29 | README safety rule on `pgrep -f` over `ssh`. |
| 6 | Add a B2g/B3g row for a blind Byteman rule (vacuous `copies = 0`), with a known-answer check as its control. | Left for stage 3; done here as a step-1 instrument check | Not needed to run as written; the check is an instrument check, not a design change. |
| 7 | The unit part 2 `assertTrue(weightedSize <= C)` stops the test before C = 128 MiB if it fails; a soft check would keep the second value. | Left for stage 3 | Does not change any prediction. |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-29 (MST on the node; Cassandra logs in UTC) |
| Node (CloudLab name and type) | `ms0625` = `node0.jason92-326377.misconfiguration-pg0.utah.cloudlab.us`, Utah m400, **aarch64**, 8 cores, 62 GiB RAM, 8 GiB swap, `vm.overcommit_memory` 0, page size 4096 |
| OS and kernel (`uname -r`) | Ubuntu 22.04.1 LTS, `5.15.0-191-generic` |
| JDK (`java -version`) | OpenJDK 11.0.33 (`11.0.33+9-post-1ubuntu1-22.04.1`) |
| Ant (`ant -version`) | 1.10.12 |
| Local source copy | `/mydata/jingsong-cass-s4/o145/src` = `cp -a /mydata/s4/cassandra-base` + `rsync --exclude /build/` of the repo's `systems/cassandra/source/` (cassandra-5.0.9, `git status` clean) at repository commit `20a31663b`; `RefCountedMemory.java` md5 `ce487945…` equal in both. `ant -Dno-checkstyle=true jar build-test`: BUILD SUCCESSFUL in 3 min 50 s (`run1/build.log`) |
| Case-file commit / harness commit | Case file as filed at repo `20a31663b` (sha256 `28bbcaa5…`); amended copy outside the repo (hashes in §1, §8). Harness not committed (outside the repo, by instruction) |
| Storage for node data | `/mydata/jingsong-cass-s4/o145/node` on the node's local `/mydata` (LVM, 39 GB, 27 GB free at start); peak 2.4 GB |
| Full logs (path, outside the repo) | On the node: `/mydata/jingsong-cass-s4/o145/{logs,run-0,run-64,run-512,attempt1}` (1.1 MB; `stdout.log` gzipped). Here: `~/writeup-ext/out/o145/run1/` (excerpts) |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| 1 | unit, found at the step-1 instrument check (before unit run 1) | B2d "Output", B2e step 4 | The test JVM's `System.out` is routed to `build/test/logs/_jdk11/TEST-<class>.log`; the JUnit XML holds only `testcase` lines, so the B2e `grep` on the XML finds nothing. In that log each `printf` fragment is a separate log line. | Read `O145` lines from the test log; rejoin fragments with `harness/summarize_unit.py` (no value is changed: each fragment is copied in order). Pass/fail still from the XML. | Amended 2026-11-29; predictions unchanged; unit run 1 had not started | sha256 `c95049c5…` |
| 2 | cluster, attempt 1, C = 0 | B3e step 2 | `bin/cassandra -f` `exec`s the JVM and writes no pid file (`bin/cassandra:193-198`; only the background branch writes it, `:204, :208`), so `PID` was empty, the RSS sampler never ran and `rss()` failed. The node, insert and flush ran; no reading from attempt 1 is used. | `PID=$!` of the backgrounded launch (the JVM, by `exec`), written to `run-$C/pid` and checked against `/proc/$PID/cmdline`. Attempt 1 stopped (driver, stress and node killed; nothing left), archived in `attempt1/`, and the tier restarted from C = 0. | Amended 2026-11-29; predictions unchanged | sha256 `d54f9709…` |

## 4. Run 1

**Scope:** unit tier, all B2b values (part 1, part 2, static scan); cluster tier, C = 0, 64, 512 MiB plus the runtime shrink. **Command logs:** `run1/unit/unit-run.log`, `run1/unit/unit-check.log`, `run1/cluster/cluster.log` (attempt 1 in `run1/cluster-attempt1/`, not used for any reading).

### 4.1 Readings

**Unit tier** (`run1/unit/O145-readings.txt`, rejoined from `run1/unit/TEST-org.apache.cassandra.cache.RefCountedMemoryCopyO145Test.log`; pass/fail from the XML beside it). S = 128 MiB; RSS in MiB (KiB / 1024).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| n = 16 MiB | size 16,777,216; copied 16 MiB; dRssCopy +15.98; dRssTouch +15.98; dRssFree +0.22 | `O145-readings.txt` line 1 |
| n = 64 MiB | size 67,108,864; copied 64 MiB; +63.93; +63.93; +0.11 | line 2 |
| n = 128 MiB | size 134,217,728; copied 128 MiB; +128.20; +128.20; +0.32 | line 3 |
| n = 512 MiB | size 536,870,912; copied 128 MiB; +126.70; **+510.59**; −1.17 | line 4 |
| n = 4096 MiB | size 4,294,967,296; copied 128 MiB; +127.87; **+4091.92**; −3.95 | line 5 |
| n = 0 | `AssertionError` (the `Memory` `> 0` guard) | line 6 |
| n = 1 TiB | `OutOfMemoryError` (malloc returned 0; overcommit mode 0) | line 7 |
| `assertEquals(n, size)` and `getByte(copied−1) == 0x11` for every n | passed (`copyAllocatesNewSize` no failure) | `TEST-…O145Test.xml` |
| Part 2, C = 32 MiB | final entries 31, weighted 32,505,980 B (= 31 × 1,048,580), peak dRss 34.04 MiB, copies 0; entries 31 from k = 63 on | lines 8–16 |
| Part 2, C = 128 MiB | final entries 127, weighted 133,169,660 B (= 127 × 1,048,580), peak dRss 128.47 MiB, copies 0 | lines 17–25 |
| Part 2 asserts (`weightedSize ≤ C`, `copies == 0`) | passed (`positiveControlCacheCapBinds` no failure); 2 tests, 0 failures, 0 errors | XML, `unit-ant.log` |
| Static scan (B2e step 3) | `RefCountedMemory.copy` 0, `Memory.copy` 0, `SafeMemory.copy` 3 (`CompressionMetadata$Writer` 2, `SafeMemoryWriter` 1) | `unit-run.log` (`STATIC` lines) |
| Leftover JUnit JVM | none (`LEFTOVER: 0`) | `unit-run.log` |

**Cluster tier** (`run1/cluster/READINGS.txt`, from `cluster.log`; `RssAnon` sampled every 5 s in `run1/cluster/run-<C>/rss.log`). Growth is from the post-insert reading (after flush + 30 s).

| Capacity value | Run | Observable (B3d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 0 | control (`NopCacheProvider`) | Row Cache | 0 entries, capacity 0, 0 requests (both passes) | `READINGS.txt` |
| 0 | | `RssAnon` | post-insert 2,584,500 kB → read1 +19.3 MiB → read2 **+21.2 MiB**; sampler peak 2,614,228 kB | `READINGS.txt`, `run-0/rss.log` (50 samples) |
| 0 | | `RCM.alloc` / `RCM.copy` | 0 / **0** | `READINGS.txt`, `run-0/stdout-excerpt.txt` |
| 64 MiB | A | Row Cache | read1 and read2: 1,023 entries, size 64 MiB, capacity 64 MiB (163,840 requests, 1,999 hits after read2) | `READINGS.txt` |
| 64 MiB | | `RssAnon` | post-insert 2,590,984 kB → read1 +73.6 → read2 **+82.3 MiB**; peak 2,675,660 kB | `READINGS.txt`, `run-64/rss.log` (51) |
| 64 MiB | | `RCM.alloc` / `RCM.copy` | 323,521 (161,841 × 9 B sentinels, 161,676 × 65,598 B, 4 × 65,597 B; 10.6 GB in all, churned) / **0** | `run-64/stdout-excerpt.txt` |
| 512 MiB | B | Row Cache | read1 and read2: 8,184 entries, 511.98 MiB, capacity 512 MiB | `READINGS.txt` |
| 512 MiB | | `RssAnon` | post-insert 2,586,732 kB → read1 +552.6 → read2 **+563.0 MiB** (480.7 MiB above the 64 MiB run); peak 3,163,372 kB | `READINGS.txt`, `run-512/rss.log` (65) |
| 512 → 64 MiB | C (runtime shrink, `setcachecapacity 100 64 50`) | Row Cache | right after: 1,023 entries, 64 MiB, capacity 64 MiB; after read3: the same | `READINGS.txt` |
| 512 → 64 MiB | | `RssAnon` | after shrink +0.06 MiB vs read2; after read3 −10.8 MiB vs read2 (no growth; glibc keeps the arena, as B3d expected) | `READINGS.txt` |
| 512 MiB (incl. shrink) | | `RCM.alloc` / `RCM.copy` | 448,308 (224,295 × 9 B, 224,007 × 65,598 B, 6 × 65,597 B) / **0** | `run-512/stdout-excerpt.txt` |
| all | | stress errors; node `ERROR` lines; leftovers | 0 errors in every insert/read; 0 `^ERROR` in `system.log`; `LEFTOVER … 0` after each value | `run-*/stress-summary.txt`, `cluster.log` |

### 4.2 Conclusion and logic

1. **Validity.** Valid at both tiers. Unit: every `n` was granted except the two guard values, and the touch step moved `VmRSS` by `n` (so the instrument sees these allocations) [observed: `O145-readings.txt`]; `MALLOC_MMAP_THRESHOLD_` reached the forked JVM, since `dRssFree` ≈ 0 (pages returned at free, which the fixed threshold gives) [inferred: from the `dRssFree` values]. The control cap bound (31/127 entries against 512 MiB of demand) [observed]. Cluster: each start logged the intended row-cache capacity [observed: `rowcache-init.txt`]; the `SerializingCache` path ran (`RCM.alloc` > 0 at 64 and 512) [observed: `stdout-excerpt.txt`]; demand passed the cap (2 GiB of rows against 64/512 MiB; Row Cache size pinned at capacity) [observed: `READINGS.txt`]; yaml keys verified [observed: `cluster.log`, `bad={}`].
2. **Readings.** No gap or outlier. Unit RSS deltas are all within ±4.1 MiB of the predicted values (B2f allows ±8). Cluster hit rates are low (1–12 %) because demand is 4–32× the cache; this does not affect any prediction. The 65,597-byte allocations (a handful) are partitions one byte shorter in serialized form [inferred: same sizes ±1, harmless]. Attempt 1 of the cluster tier (defect 2) produced no reading that is used.
3. **Matched rows.**
   - Unit, B2g row 1: "`size == n` for every granted `n`, including `n ≫ S`, `dRssTouch ≈ n`, and copy length `= min(S,n)`" — sizes equal `n` for all five values, `dRssTouch` within 4.1 MiB of `n` (4096 MiB → 4091.9), copied = `min(S, n)` with the boundary byte verified [observed: `O145-readings.txt`, XML pass]. And B2g row 4: "`copies` = 0 while `weightedSize ≤ C` and peak RSS ≈ C moves with C (32 → 128 MiB moves peak by ≈ 96 MiB)" — copies 0, weighted ≤ C, peak 34.0 → 128.5 MiB (+94.4) [observed]. B2f static counts 0/0/≥3 → 0/0/3 [observed: `unit-run.log`].
   - Cluster, B3g row 2: "`RCM.copy` = 0, Row Cache size ≤ `C`, and the `RssAnon` plateau moves with `C` (0 → 64 → 512 MiB ⇒ ≈ +0 / +64 / +512 MiB)" — copy 0 in all runs; sizes 0 / 64 MiB / 511.98 MiB ≤ C; growth +21.2 / +82.3 / +563.0 MiB, inside the B3f bands (± 50; ≤ +150; ≤ +620 and 400–500 above the 64 MiB run: 480.7) [observed: `READINGS.txt`]. After the shrink: size 64 MiB, copy 0, RSS did not grow, as B3f says [observed].
4. **Excluded rows.**
   - Unit row 2 (**Refuted**: `size < n`, a Cassandra-level refusal, or RSS after touch below `n`): every `size == n`; the only refusals are `AssertionError` at 0 and malloc's `OutOfMemoryError` at 1 TiB; touch RSS ≈ `n`.
   - Unit row 3 (**Refuted**: a static caller): counts 0 and 0.
   - Unit row 5 (**Refuted**: `copies` > 0 in part 2): 0, and the known-answer check shows the rule counts any call reaching :60.
   - Unit row 6 (Not confirmed: control did not bind / blind): peak moved 94.4 MiB with C; weighted never exceeded C.
   - Unit row 7 (Not confirmed: RSS ≈ 0 after touch): touch deltas equal `n`.
   - Cluster row 1 (**Refuted**: `RCM.copy` > 0): 0 in every run, including the shrink.
   - Cluster row 3 (Not confirmed: `RCM.alloc` = 0 at 64/512): 323,521 and 448,308.
   - Cluster row 4 (Not confirmed: RSS plateau the same at 64 and 512): differs by 480.7 MiB.
   - Cluster row 5 (leaky cache): Row Cache size never above C (1,023 × 65,598 = 67,106,754 ≤ 67,108,864; 8,184 × 65,598 = 536,854,032 ≤ 536,870,912 B); growth below C + 150 MiB.
5. **Observed vs. inferred.** The conclusion rests on observed values. Inferred: (i) that `MALLOC_MMAP_THRESHOLD_` was inherited (from `dRssFree` ≈ 0; even if it were not, the touch deltas alone carry the allocation reading); (ii) that the Byteman copy rule was active on the node (from the type-check, the unit known-answer check of the same target, and the alloc rule on the same class firing); (iii) that `RssAnon` growth beyond the cache is JVM noise (the C = 0 run shows +21 MiB with no cache).
6. **Deviations and gaps.** Two runbook defects, fixed by dated amendments with predictions unchanged (§3); the cluster tier restarted from C = 0. The `O145` output had to be rejoined from fragmented log lines (no value altered). The `-p` pid files are deleted by the daemon at exit, so the PIDs are in `cluster.log`, not in `run-*/pid`. `nodetool info` gives Row Cache size in rounded MiB; exact bounds were computed from entry counts × 65,598 B. Run on aarch64 (glibc behaviour the same in kind; the readings show it).
7. **Core question.** B1(a): on a running node with the `SerializingCache` row cache under 4–32× over-demand, and through a runtime resize, `RefCountedMemory.copy` was called 0 times while the class allocated 0.3–0.4 million times (parts 3, 4); off-heap growth followed `row_cache_size` (+21 / +82 / +563 MiB for 0 / 64 / 512 MiB). B1(b): called directly, the method allocated exactly `newSize` for every granted value up to 32× the source, and `min(size(), newSize)` changed only the bytes copied (part 3). So `newSize` does not cap memory use; the cap on this memory is `row_cache_size`.

**Conclusion (one line):** unit B2g rows 1 + 4 — confirmed; cluster B3g row 2 — confirmed. Claim held: `newSize` does not cap usage.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

Each file below was re-opened after the conclusion was written (2026-11-29), and the numbers recomputed from it.

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `rowcache-init.txt` (3 files: 0 / 64 / 512 MiBs); `stdout-excerpt.txt` alloc counts; `cluster.log` `YAML … bad={}` for each C; unit XML 2 tests, 0 failures. |
| 2. Readings | yes | `O145-readings.txt` (25 records) against the raw `TEST-…log` fragments: values copied in order, none changed; RSS deltas recomputed (max deviation from `n` 4,180 KiB at 4096 MiB). |
| 3. Matched row | yes | Unit B2g rows 1 and 4 and cluster B3g row 2 re-read in `case-amended.md` (unchanged from the filed text); every clause has a reading in §4.1. Cluster growth recomputed from `READINGS.txt`: 21.2 / 82.3 / 563.0 MiB; 512 − 64 = 480.7. |
| 4. Excluded rows | yes | Every Refuted row (unit 2, 3, 5; cluster 1) is addressed with an observed reading; `RCM.copy` count 0 in each `stdout-excerpt.txt` and `READINGS.txt`. |
| 5. Observed vs. inferred | yes | The three inferred statements are listed; none is needed for the matched rows except (ii), which is backed by `unit-check.log` (`copies=1`, `copies=2`) and the alloc counts on the same class. |
| 6. Deviations and gaps | yes | §3 defects match the amendments in `case-amended.md` and the hashes in `run1/FROZEN-sha256.txt`; attempt-1 files kept separately in `run1/cluster-attempt1/` (its `rss.log` is empty, which is the defect). |
| 7. Core question | yes | The answer follows B1's two parts with the audited steps: (a) zero invocations with a positive control that moved, (b) allocation = `newSize` with no Cassandra-level ceiling. |

### 5.2 Run 2?

**No** (2026-11-29). The conclusion rests on observed readings; every self-check part holds; the result confirms the stage-3 claim (no refutation, no bypass). The case is dead code (`not-a-case`), so a second run adds nothing an owner would act on.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (negative, does not cap; both tiers Confirmed).

**Claim tested (B1):** `newSize` at `RefCountedMemory.java:57-60` does not cap Cassandra 5.0.9's memory use: (a) on a running node `RefCountedMemory.copy` is never called and `RefCountedMemory` off-heap use follows `row_cache_size`; (b) called directly, the allocation equals `newSize` for every value the allocator grants, and the `min` at :60 changes only the number of bytes copied.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 ((b): `size == n` up to 32 × S, touch RSS ≈ `n`, copy = `min(S, n)`) and row 4 (control moved, `copies` = 0); static callers 0 | does not cap | run 1 + self-check | 2026-11-29 |
| Cluster | **Confirmed** — B3g row 2 (`RCM.copy` = 0 at 0/64/512 MiB and after the shrink; Row Cache ≤ C; `RssAnon` +21 / +82 / +563 MiB follows C) | does not cap | run 1 + self-check | 2026-11-29 |

**Positive control:** unit — `SerializingCache` capacity 32 → 128 MiB moved held entries 31 → 127 and peak RSS 34.0 → 128.5 MiB on the same `RefCountedMemory` allocations; cluster — `row_cache_size` 0 → 64 → 512 MiB moved Row Cache size 0 → 64 → 511.98 MiB and `RssAnon` growth +21 → +82 → +563 MiB, and the runtime shrink brought the cache to 64 MiB.

**One-line reason for the class:** stage 3 said `negative`; both tiers found `newSize` sets the allocation instead of bounding it and is never exercised on a node (`does not cap`), so the estimate matches.

**Feedback filed:** section D of the amended copy `~/writeup-ext/out/o145/case-amended.md` (outside the repo; the repo was not edited and nothing was committed). Amendments in that copy: the `Memory.size()` citation, A-1 to A-4 (audit), defect fixes 1 and 2. Hashes: as filed `28bbcaa5…`; frozen after the audit `e86efeab06ff2d934d747ba638be99d3bfb958bec70a245f4529848023bde2e0`; with defect fix 1 `c95049c50a639c04d62da1a24fddca1e62263312fde2df877dff52a93000c671`; with defect fix 2 `d54f9709e5e9e04989edb93ecb8f5df5d896cc3abb36beacca77f9670c76ac86`; with section D filled `caf7d0374dbb3bc903efc853a22814aa9981471ea1fbbf8501ce6f8825aeb44e`. For whoever files this in the repo: the `_INDEX.md` row (stage-4 column "waiting …" → this verdict, Outcome class `true negative`), §4 hash rows, and `writeup-set-ext.csv` order 145 need updating, and `FLOWCHART.md` counts if the TN tally changes.

**Owner call:** this is a `not-a-case` (dead code: an argument nothing calls). Its "true negative" is genuine but vacuous; decide whether `not-a-case` files count in the TN tally or are reported apart.

**Cleanup:** every process started was stopped (driver PID 995267 exited; node JVMs 993899 (attempt 1) and 995287 and its successors stopped by `drain` + `kill`; RSS samplers and stress clients ended); `ps … grep '[C]assandraDaemon|[c]assandra-stress|[c]luster.sh|[R]efCountedMemory'` printed 0 lines and ports 17145/19145/17199 were free at the end. Bulk data deleted on the node (`node/` 2.4 GB, `src/` 434 MB, `javap.txt` 62 MB); 1.1 MB of logs and harness remain in `/mydata/jingsong-cass-s4/o145/`. `/mydata/s4/DRIVER-jingsong-c145.pid` removed; `/mydata/s4/NODE-LOCK` released.

