# B13 — `yarn.nodemanager.container-diagnostics-maximum-size`: a failing container's `*stderr*` file names are listed and joined whole into its exit diagnostic, and the diagnostics builder keeps the peak capacity the 10,000-character cap never sees, so files a container makes in its own log dir exhaust the NodeManager heap  <!-- file: hadoop/cases/yarn.nodemanager.container-diagnostics-maximum-size--stderr-glob-names-joined-capacity-kept/yarn.nodemanager.container-diagnostics-maximum-size--stderr-glob-names-joined-capacity-kept.md -->

| Field | Value |
|---|---|
| Case ID | `B13` = `hadoop:B13` (B = bypass case: memory outside a control's protection, here the diagnostics cap that counts characters while the heap holds the builder's never-shrunk array, with an unprotected transient name list in front of it; README "ID prefixes"; number 13 assigned by the coordinator for this wave) |
| From | `hadoop:OC-251` of the phase 1 OOM candidate list (triage rank 5 of 2026-12-06); duplicate `hadoop:OC-252` (already closed as a duplicate of OC-251, owner 2026-12-06; its raised-`stderr.tail.bytes` trigger is non-default and not designed). Supporting arm X245 uses the same files for `hadoop:OC-245` (rank 6, still `open`; §2.9) |
| Phase-1 case file | [`yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous.md) (Jingsong, order 62) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`; read-only copy `systems/hadoop/source`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-07 (nothing run on any node; JIRA JSON in `jira/`, arithmetic in `scripts/arith.py`) |
| Stage 2 (verify) | OOM-agent stage-2 session working as Jingsong, 2026-12-07, `pc72` (13:42–21:31 MST): R0 + 22 arm runs; amendment A1 and notes N1–N6 in [`amendments.md`](amendments.md); §3–§4 |
| Verdict | **true positive** — `verified-OOM · deployment` on T1 (one failing container's `*stderr*` files listed and joined: OOM 3/3 at 2 GiB, control 0/3, intervention I3 0/3); the retained-capacity bypass (T7S) is measured but stays `candidate` (I2 removed the OOM in 2/3) |
| Client type | malicious — container creates 800k empty 255-char stderr-matching files in its log dir and exits 1; deliberate volume with no ordinary purpose (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive**, `verified-OOM · deployment` (2 GiB NodeManager, all capacity settings at
  defaults). One distributed-shell container of an ordinary job submitter that makes 800,000 empty `stderr`-named files
  in its own log dir and exits 1 made the NodeManager list 589 k `FileStatus` entries (2.0 GB) for its exit diagnostic and
  run out of heap 3/3 (one caught on the launcher thread with the container left stuck holding its resources, two
  `Container Monitor` → `halt(-1)`, NM exit 255); 400k and 600k files also OOMed, 200k did not (0/3), and the pattern
  `stderr` removed the OOM at 800k (0/3). The design's second claim is measured exactly — the diagnostics builder keeps
  D + 86 then 2D + 174 characters with `count` 10,000 (U/K up to 24,672) — and seven retrying containers OOMed the NM
  3/3 at 2 GiB (and 1/1 at 4 GiB), but the trim intervention removed that OOM in only 2/3 runs (the third OOMed from two
  overlapping listings), so the bypass part stays `candidate`. Mechanism: unprotected transient (whole-directory glob +
  name join before the 10,000-character cap), plus the cap's length-only accounting.
- **Hypothesis under test (stage 1):** when a container exits non-zero, the NodeManager's launcher thread globs the
  container's own log dir with the shipped pattern `{*stderr*,*STDERR*}` (`ContainerLaunch.java:752-759`). The glob lists
  the whole directory once per brace alternative and keeps a `FileStatus` per match (`Globber.java:217-218`, `:289-341`);
  if more than one file matches, **every** matching name is joined into the exit message with no limit
  (`ContainerLaunch.java:765-780`, `StringUtils.join`). The message (D characters) is copied about six times on its way
  into `ContainerImpl.addDiagnostics` (`:1097-1110`), which appends it whole to the container's `StringBuilder` and only
  then deletes down to `yarn.nodemanager.container-diagnostics-maximum-size` = 10,000 characters. `delete` never shrinks
  the array, so the container keeps a `char[]` of **2D + 174 characters** (retry) or 2D + 54 (one failure) for as long as
  it stays in the NM context, while the cap's own count is 10,000. A container makes empty files with 255-character names
  containing both `stderr` and `STDERR` in its log dir (byte-based log limits count them 0); each file then costs ≈ 1,028 B
  per copy of the message (D = 514 N + 158…407) and ≈ 2,056 B retained per container.
- **Predicted endpoint:** **T1** (one container, one failure, N = 400,000 files, 2 GiB NM heap): `OutOfMemoryError` while
  that failure is handled — in a `ContainersLauncher` thread (caught and logged by `ExecutorHelper`, the container then
  never leaves RUNNING) or in the NM dispatcher (`Error in dispatcher thread` → `System.exit(-1)`, NM exits 255) — 3/3;
  boundary N₁(2 GiB) ∈ [156k, 342k] files. **T7S** (7 retry-forever containers, the default NM's whole capacity next to the
  AM, failures staggered): with N = 120,000 files each at 2 GiB the retained arrays (7 × 246.7 MB, K = 10,000 characters
  each, U/K ≈ 12,300 per container) plus one failure's transients exceed the heap in the 2nd or 3rd failure cycle → OOM
  3/3; the same arm with N = 60k × H/GiB at 4, 8, 16 GiB and N = 2,000,000 at the JVM-default heap (≈ 30.0 GiB) → OOM.
  Controls CA1 (N = 100k, one failure) and CB (one retry-forever container, N = 120k) do not OOM; interventions I3
  (pattern `stderr`, no glob) and I2 (`trimToSize` after the cut) remove the T1 and the T7S endpoint respectively.
- **Root cause claimed:** bypass — `diagnosticsMaxSize` bounds the builder's length, not its capacity, so U (the array)
  exceeds C (10,000 characters, 20 KB) by a factor ≈ 0.1 × N while K stays at C (accounting mismatch, U > C, K ≤ C); in
  front of it the stderr glob and the name join have no bound at all (unprotected transient). Interpretation: suspected
  implementation defect; YARN-8609 (an NM OOM from large container diagnostics) was closed as fixed by the very cap that
  this case shows to leave the array and the name list unbounded.

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-07)

> | OC-251 | 2026-12-06 | `yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous` | autonomous | Exit diagnostic 'Error files:' list (ContainerLaunch.handleContainerExitWithFailure glob of *stderr* files) and the ContainerImpl.diagnostics StringBuilder backing array that keeps its peak capacity [details](runs/p1-hadoop-2026-11-24.md#oc-251) | — | open |

> | OC-252 | 2026-12-06 | `yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous` | guided | NodeManager ContainerImpl.diagnostics StringBuilder backing array, sized by the largest exit message (stderr + prelaunch-stderr tails), never shrunk [details](runs/p1-hadoop-2026-11-24.md#oc-252) | CP-1, CP-11, CP-14, CP-16, CP-12, CP-7 | duplicate of OC-251 (triage 2026-12-06; owner 2026-12-06) |

Details (`runs/p1-hadoop-2026-11-24.md#oc-251`): "On each failed exit the NM globs the container log dir for
{*stderr*,*STDERR*} and appends every matching file name (StringUtils.join) to the diagnostic with no limit; only the file
tails are capped (ContainerLaunch.java:719-797, join :780). The container can create any number of such files in its own
log dir, and the dir is reused on relaunch (ContainerRelaunch.java:166-173). addDiagnostics appends the whole chunk before
trimming to M (ContainerImpl.java:1097-1103), and StringBuilder.delete never shrinks the array, so the builder keeps >= M +
chunk chars for the container's life (stage 4 measured capacity following the largest append, not M). 40,000 files with
255-char names: ~10.3 M-char chunk, ~150-200 MB transient per failure and 20-41 MB retained per container. 400,000 files:
~1.5 GB transient and 200-400 MB retained, which exceeds a 1-2 GB NM heap. A retry-forever container repeats this every
relaunch (~1/s)."

Triage (`runs/triage-2026-12-06.md`, rank 5): "default-reachable: yes (checked: the `*stderr*` glob and the name join have
no limit, `ContainerLaunch.java:759`, `:780`; the builder keeps its peak capacity, `ContainerImpl.java:1099-1102`); single
node (RM + NM); NM; job submitter. **Mechanism:** a container creates many files whose names match `*stderr*` in its own
log dir, then exits with a failure. The NM joins all the names into the exit diagnostic. The container's diagnostics
builder appends the whole chunk before cutting it to 10,000 characters, so it keeps the peak capacity while the container
stays in the NM context. With an app-set `ContainerRetryContext` (retry forever) the container relaunches, stays, and
repeats it on every failure. **Size:** 400k names of 255 characters are about 100M characters. That is about 1–1.5 GB
transient per failure in the NM and about 0.2–0.4 GB kept per relaunching container. A default NM runs up to 8
containers. **Run:** minutes." Note 2: "Ranks 5 and 6 use files a container writes into its own log dir, which is ordinary
container behaviour." Note 6: ranks 5 and 6 share one NM harness ("many files in a container log dir").

**Checked against the source (§2.1); corrections and additions:**
- **Each file can be listed twice.** The pattern is brace-expanded into `*stderr*` and `*STDERR*` (`Globber.java:217-218`,
  `GlobExpander.expand`), each alternative lists the directory and adds its matches to one result list with no
  de-duplication (`:223-224`, `:367-368`). A name containing both strings is matched, listed and joined twice: E = 2N + 1
  entries (the `+ 1` is the container's real `stderr`). The rows assumed one entry per file.
- **Size per file.** With 255-character names and the `", "` separator the joined list is 514 N + 6 characters; on JDK 8
  that is ≈ 1,028 B per file **per copy** (the rows' 100 M characters for 400k files is the one-pattern, 1-byte count;
  the triage noted the JDK 8 factor 2).
- **The kept capacity is 2D, not D.** A retrying container's first failure leaves the array at D + 86 characters, the
  second doubles it (`AbstractStringBuilder` growth `2 × old + 2`) to **2D + 174**, after which it is stable (§2.1 step 4;
  stage 4 measured exactly this doubling: 131,774 = 2 × 65,886 + 2). A `NEVER_RETRY` container gets the message twice
  (`ContainerImpl.java:1700` then `:1666`, also seen by stage 4), so one failure already leaves 2D + 54.
- **Transient per failure** is about six copies of D in the dispatcher (§2.1 step 5) and three to eight in the launcher
  thread, which also holds one `FileStatus` (≈ 1.2–2.0 KB with two copies of the full path) per listed entry.
- **Multiplicity.** At the shipped NM resources (8,192 MB, minimum allocation 1,024 MB) one application runs the AM and
  **7** other containers, not 8.
- **What happens on the OOM** (not in the rows): `handleContainerExitCode` runs outside `ContainerLaunch.call`'s
  `try`/`catch (Throwable)` (`:415-425`; relaunch `ContainerRelaunch.java:150-160`), so an `OutOfMemoryError` there ends
  the `FutureTask` and is only logged by `ExecutorHelper` ("Caught exception in thread ContainersLauncher #k",
  `ExecutorHelper.java:46-65`); no exit event is sent and the container stays RUNNING (the leak YARN-11457 reports for an
  exception on the same line). An OOM in the dispatcher's transitions ends the NodeManager (`AsyncDispatcher.java:274-286`,
  `:398-405`, `exitOnDispatchException` = true at `:93`); one in the heartbeat or monitor threads reaches
  `YarnUncaughtExceptionHandler` → `ExitUtil.halt(-1)` (`YarnUncaughtExceptionHandler.java:54-69`).

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-251` | the glob's `FileStatus` list, the joined name list and its copies (transient), and the builder's kept capacity (retained), from many `*stderr*` files in the container's own log dir | yes (T1, T7S, CB, CA1, I2, I3) |
| `OC-252` | the same builder sized by large stderr tails | the builder yes; its trigger (raised `yarn.nodemanager.container.stderr.tail.bytes`) **no**: a non-default constraint (scope rule). Here the tail stays 4,096 B and the files are empty |
| `OC-250` | `SlidingWindowRetryPolicy` relaunch-time list (retry-forever) | no (a few KB per container over this case's ≤ 10 cycles; it is noise here) |
| `OC-245` (+ `OC-255`, `OC-256` duplicates) | whole-directory listings of a container log dir by `GET /ws/v1/node/containers` and the log pages | **supporting arm X245 only** (same files, §2.5); it decides nothing for B13's verdict (§2.9) |
| `OC-253` | per-container trimmed copies in heartbeats, REST and the state store | no (bounded by M: 20 KB per container at the default) |

Stage 1 changes no Status except marking `OC-251` `picked: B13` (`OC-252` is already closed as its duplicate; `OC-245`
stays `open`).

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** constraint `yarn.nodemanager.container-diagnostics-maximum-size` (default 10000,
  `YarnConfiguration.java:1487-1489`, `yarn-default.xml:2548-2553`: "Maximum size of contain's diagnostics to keep for
  relaunching container case."), check `ContainerImpl.java:1101`, `if (diagnostics.length() > diagnosticsMaxSize)` then
  `delete(0, length − max)`.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous.md`,
  2026-12-05, `pc82`): **weak true positive** — unit tier Confirmed (caps: length = min(M, appended) exactly), cluster tier
  Not confirmed (K6: the frozen heap bands missed by one retained heartbeat copy per container, ≤ M). Priors used here:
  (1) the builder's capacity follows the largest append and doubles once: jhat read `value.length` **131,774** for 65,886-character
  failures at M = 10000, 2,108,414 at 1,000,000, 16,867,326 at 10,000,000, exactly the JDK 8 growth rule; (2) distributed
  shell with `-container_retry_policy 1 -container_max_retries -1` relaunched 8 containers ≈ 7 times per second for 15
  minutes on this layout, with `-shell_command "bash <script>"` (its `-shell_script` breaks with several containers on a
  local `fs.defaultFS`); (3) a `NEVER_RETRY` failure appends the message twice; (4) the NM's retained last heartbeat holds
  one ≤ M copy per running container (20 KB at the default). Stage 4 never made more than one stderr file, so the name list
  was not exercised.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-07, public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P`), requests ≥ 3 s apart. Raw JSON in `jira/` (`q1.json`–`q21.json`,
issue files `<KEY>.json`, the query lists `queries.txt`, `queries2.txt`).

| # | JQL | Hits | On point |
|---|---|---|---|
| q1 | `P AND text ~ "container-diagnostics-maximum-size"` | 8 | **YARN-8609**, YARN-3561; rest off point |
| q2 | `P AND text ~ "diagnosticsMaxSize"` | 1 | YARN-8609 |
| q3 | `P AND text ~ "stderr.pattern"` | 0 | — |
| q5 | `P AND text ~ "handleContainerExitWithFailure"` | 7 | **YARN-11457**, YARN-7737, YARN-3998; rest off point |
| q6 | `project = YARN AND text ~ "diagnostics" AND (OutOfMemoryError OR OOM) AND text ~ NodeManager` | 4 | YARN-499 (related), YARN-2934 |
| q7 | `project = YARN AND text ~ "StringBuilder" AND text ~ diagnostics` | 6 | none (YARN-3998 relaunch; logging issues) |
| q9 | `project = YARN AND text ~ "globStatus" AND text ~ NodeManager` | 4 | YARN-11457, YARN-2934, YARN-3998, YARN-4920 |
| q10 | `project = YARN AND text ~ "ContainerRetryContext" AND (memory OR OOM OR leak)` | 5 | none on memory |
| q11 | `project = YARN AND text ~ "diagnostics" AND summary ~ (too large / huge / limit / size)` | 16 | RM-side caps only (YARN-6125, YARN-6967, YARN-5006, YARN-9974) |
| q12 | `project = YARN AND text ~ "stderr" AND (OutOfMemoryError OR OOM) AND text ~ NodeManager` | 4 | YARN-2934 (origin of the pattern); rest off point |
| q13 | `project = YARN AND text ~ "ws/v1/node/containers" AND (OOM / OutOfMemoryError / slow / "many files")` | 1 | YARN-6259 (pagination, open; X245 related) |
| q14, q21 | `getContainerLogFiles`; `ContainerInfo` with OOM / log files | 8, 9 | none on memory |
| q15 | `project = YARN AND text ~ "\"Error files\""` | 3 | YARN-2934; YARN-4550, YARN-12009 off point |
| q16 | `project = YARN AND text ~ "trimToSize"` | 0 | — |
| q17 | `project = YARN AND text ~ "addDiagnostics"` | 5 | YARN-8609, YARN-5015, YARN-7607; rest off point |
| q18 | `project = YARN AND text ~ "container.stderr"` | 0 | — |
| q19 | `project = YARN AND summary ~ diagnostics AND summary ~ (memory / OOM / heap / large)` | 1 | YARN-9974 (RM recovery, ZooKeeper) |
| q4, q8, q20 | broad phrase queries (`"Error files"` unquoted, `"container log" "number of files"`, `LOG_DIRS` + many files) | 3273, 222, 114 | first 25 titles read; none on NM heap from file counts (YARN-3897 "Too many links", YARN-11057 empty log dirs: disk/inode only) |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| **YARN-8609** "NM oom because of large container statuses" (2018-08-01) | **Resolved, Duplicate** of YARN-3998 | NM OOM at recovery from 27 MB diagnostics on 5 containers; J. Lowe: "the NM could OOM just tracking container diagnostics … YARN-3998 is a complete fix" (YARN-3998 added `container-diagnostics-maximum-size`, fixed 2.9.0 / 3.0.0-alpha1, in 3.4.2) | **partial**: same holder (a container's diagnostics in NM heap) and the OOM symptom; its fix is the cap whose length-only check this case bypasses (capacity and the name list are not bounded) — a stage-3-a candidate for `known-fixed (incomplete)` |
| YARN-11457 "NodeManager Resource Leak when handling a container log with colon" (2023-03-16) | **Open** | an exception from `Globber` inside `handleContainerExitWithFailure` is caught by `ExecutorHelper` in `ContainersLauncher #k`; the container is never completed ("resource leak") | related: same line and the same thread outcome this design predicts for a launcher OOM; a different trigger (a `:` in a name), no memory |
| YARN-2934 "Improve handling of container's stderr" (2014; fixed 2.9.0 / 3.0.0-alpha1) | Resolved, Fixed | introduced the pattern glob, the tail and the "Error files:" list (commit `2c17b81569c`); V. Vavilapalli warned against reading logs unconditionally ("Containers may run for a very long time, spewing a lot of errors") | related (origin; nothing on many matching files) |
| YARN-499 "On container failure, include logs in diagnostics" (2013) | Won't Fix | S. Ryza: the then executor kept all output, "a security issue that would a allow container to force an out of memory error in the nodemanager by feeding it a ton of output" | related (an older container-driven NM OOM through diagnostics; different path) |

Git history (a `--filter=blob:none` clone of `apache/hadoop` made for this design, trunk head `19388dff38e` of 2026-12-07;
the node-side `~/jira-s3/hadoop-history.git` is not on this session machine): `rel/release-3.4.2..trunk` touches
`ContainerLaunch.java` and `ContainerImpl.java` only with thread-class and `Clock` refactors and their reverts
(`9cfbbf53172`, `b15adbcfa3b`, `49d4c734b0e`, `e73722eef08`); trunk still has the join at `ContainerLaunch.java:779-780`
and `diagnostics.delete` at `ContainerImpl.java:1102`, no `trimToSize`. The "Error files" code comes from `2c17b81569c`
(YARN-2934) and the cap from `0f25a1bb52b` (YARN-3998), both ancestors of `rel/release-3.4.2`. No upstream fix after 3.4.2.

Documented? `yarn-default.xml:2548-2553` documents the cap as the bound on diagnostics kept; `:4125-4134` says "If multiple
filenames matches the pattern, first file matching the pattern will be picked" (the code picks the newest and lists all
names); nothing documents the name list, its size or the kept capacity. Not `documented`.

**Stage-1 prior-art verdict:** no exact issue; **partial YARN-8609** (NM OOM from container diagnostics, closed as fixed by
the length cap that this case bypasses); related YARN-11457 (open, same line and thread outcome), YARN-2934, YARN-499.
Picked as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass** — accounting mismatch: the cap counts characters, the heap holds the array; with an **unprotected** transient in front of it; technique notes: [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch", and the multiplicity dial of [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) for T7S)

Source lines are `hadoop-yarn-server-nodemanager` unless a module is named.

1. **Files.** The NM exports `LOG_DIRS` (`ContainerLaunch.java:1632`) and the launch script sends stdout/stderr there. A
   container may create any files in its own log dir; the shipped log limits count bytes (the log monitor ships off), so
   empty files cost nothing against them. Relaunch reuses the log dir (`ContainerRelaunch.java:73-75`, `:166-173`; only
   the work dir is cleaned).
2. **Glob** (launcher thread, `ContainerLaunch.handleContainerExitWithFailure`, `:719-797`, called from
   `handleContainerExitCode` `:681-707` after `call()`'s `try` at `:425`, or `ContainerRelaunch.java:160`): pattern
   `{*stderr*,*STDERR*}` (`YarnConfiguration.java:2881-2885`). `Globber.doGlob` expands the braces (`Globber.java:217-218`)
   and for each alternative calls `RawLocalFileSystem.listStatus` (`RawLocalFileSystem.java:793-829`: `String[]` of all
   names, then one `DeprecatedRawLocalFileStatus` per name — `useDeprecatedFileStatus` is `true` outside tests, `:99`; four
   or five `stat` calls and a qualified `Path` each, `:974-982`, `:1005-1012`), re-sets each child's path
   (`Globber.java:337-338`, a new `Path`/`URI` holding the ≈ 370-character path twice, `Path.java:149-164`, `:258-266`) and
   keeps the matches (`:339-341`, `:367-368`); the result is sorted (`:393-394`). Every name containing both strings is in
   the result twice.
3. **Name list and message** (`ContainerLaunch.java:765-797`): for more than one match, `errorFileNames[i] =
   getPath().getName()` (a substring copy, `Path.java:417-421`), joined with `", "` by `StringUtils.join`
   (`hadoop-common` `StringUtils.java:1069-1082`, a doubling `StringBuilder` then `toString`), appended to `diagnosticInfo`
   (exact growth to the list, then doubled by the `".\n"` append), followed by the tail (4,096 B,
   `DEFAULT_NM_CONTAINER_STDERR_BYTES`, of the newest match) and `diagnosticInfo.toString()` into a
   `ContainerExitEvent` (`:794-797`). With N files of 255 characters: **D = 514 N + 158…407 characters**; one copy is
   **c = 2D ≈ 1,028 N bytes**.
4. **Retention** (dispatcher thread, `ContainerImpl`): `RetryFailureTransition` (`:1687-1731`) appends
   `"Diagnostic message from attempt : \n"` and `getDiagnosticInfo() + "\n"` (`:1698`, `:1700`); a `NEVER_RETRY`
   container then also runs `ExitedWithFailureTransition` (`:1651-1680`), which appends the message again (`:1666`).
   `addDiagnostics` (`:1097-1110`) appends `"[" + timestamp + "]" + s` and then `delete(0, length − 10000)` (`:1101-1102`);
   the state store is the null store (NM recovery ships off). Array capacity (JDK 8 `newCapacity = max(2·old + 2, needed)`):
   retry container, 1st failure **D + 86**, 2nd failure **2D + 174**, stable afterwards (the next append fits);
   `NEVER_RETRY`, one failure: **2D + 54**. **K** = `diagnostics.length()` = 10,000 after every append once D > 10,000.
   **U** per container = 2 × capacity + 16 B ≈ **2c ≈ 2,056 N bytes**, held while the container is in the NM context (a
   retry-forever container: until the application ends; a finished one: until the AM has pulled its status).
5. **Transient peaks per failure** (live at once, in units of c): launcher **a_L ∈ [3.1, 8.0]** (listing phase:
   results of the first alternative + the second listing; join/message phase: E ≈ 2N `FileStatus` at 1.2–2.0 KB =
   2.3–3.9 c if the locals stay live, the names 1.07 c, and 3 c for builder old + new or builder + `toString`);
   dispatcher **a_D = 6** for `NEVER_RETRY` (event string, `s + "\n"`, the bracketed copy, and the builder's old 1 c + new
   2 c when it doubles), **4** for a retry container in steady state (its array already 2 c, no growth).
6. **Who takes the OOM.** Launcher: caught by the executor (`ExecutorHelper.java:46-65` logs WARN "Caught exception in
   thread ContainersLauncher #k" with the error), no exit event, the container stays RUNNING and keeps its 1,024 MB of NM
   resources (YARN-11457's leak). Dispatcher: `AsyncDispatcher.dispatch` `catch (Throwable)` → FATAL "Error in dispatcher
   thread" → shutdown thread → `System.exit(-1)` (status 255). Threads without a catch for `Error` (heartbeat
   `NodeStatusUpdaterImpl.java:1437` catches `Exception` only, container monitor, …) → `YarnUncaughtExceptionHandler` →
   "Halting due to Out Of Memory Error…" → `halt(-1)`. Jetty threads (only X245 touches them) catch and log.
7. **Why it is a bypass.** The cap's contract is the diagnostics kept per container (`yarn-default.xml:2548-2553`);
   its counter is the length (K ≤ 10,000) while the memory it protects is the array (U = 2D + 174 characters). U > C with
   K ≤ C → accounting mismatch. The name list and the `FileStatus` list (steps 2–3) are under no control at all
   (unprotected transient); arm T1 isolates them, arm T7S makes the retained part dominate (14 of 18–22 c).

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 glob listing** | `String[]` names + `DeprecatedRawLocalFileStatus`/`Path`/`URI` per entry (`RawLocalFileSystem.java:793-829`; `Globber.java:289-341`); garbage after the failure is handled | **none** (pattern shipped `{*stderr*,*STDERR*}`; no count or size limit) | per failure, on a `ContainersLauncher` thread; one per concurrently failing container (≤ 7, cached pool, `ContainersLauncher.java:72-73`) | none | seconds (≈ 10–20 µs per entry, measured in R0) | NM heap |
| **D2 name list and message copies** | `errorFileNames`, `StringUtils.join` builder + string, `diagnosticInfo` (2D) + `toString` (`ContainerLaunch.java:765-797`); event string, `s + "\n"`, bracketed copy in the dispatcher (`ContainerImpl.java:1099`, `:1666`, `:1700`) | **none** (only the stderr *tail* is capped, 4,096 B) | per failure; launcher copies per failing container, dispatcher copies one event at a time | none | until the transition returns | NM heap |
| **D3 diagnostics builder** `ContainerImpl.diagnostics` | `StringBuilder` per container (`:175`, `:240`); never shrunk | **C = 10,000 characters** (`yarn.nodemanager.container-diagnostics-maximum-size`, `:235-237`); K = `length()`; trimmed after each append | one per container in the NM context; ≤ 8 running at the shipped resources (AM + 7) | none above it | the container's life in the context | NM heap |
| **D4 NM resources** `yarn.nodemanager.resource.memory-mb`, `yarn.scheduler.minimum-allocation-mb` | — | −1 → 8,192 MB; 1,024 MB | bounds running containers (AM + 7) and so D3's multiplicity | — | — | — |
| **D5 container log dir** | files made by the container | log monitor `yarn.nodemanager.container-log-monitor.enable` = false; its limits count bytes only | per container | none on file count | until log deletion (3 h after the app, `log.retain-seconds`) | disk inodes (not budgeted; ≤ 14 M files) |
| **D6 retry** `ContainerRetryContext` | app-set (`RETRY_FOREVER` = −1, interval R) | no NM-side cap | per container | — | — | — |
| **D7 error handling** | executor log; dispatcher `exit(-1)`; default handler `halt(-1)` | not a control: decides whether the OOM is local or ends the NM | per thread | — | — | — |
| **D8 other per-container copies** | heartbeat/REST/clone strings (`:866-890`) | bounded by C (20 KB each) | per running container | — | per heartbeat | NM heap (negligible) |

Existing verdicts used as leads only: phase-1 stage 4 (§1.3) measured D3's length cap and capacity doubling with one stderr
file. Every row was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's 3.4.2 distribution, copied per run (`cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
  /mydata/jingsong-oom/B13/<run>/hadoop`); no patch in test and control arms (I2 uses a separate patched copy, §2.8).
  Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show`, the NM's cgroup `memory.max` (no limit
  expected), `df -h`, `df -i` and `tune2fs -l` features of `/mydata` (ext4; `large_dir` or not), `nproc`.
- **JDK and GC:** OpenJDK `1.8.0_514`; no GC flag in the shipped env files → Parallel GC (young max H/3, old max ≈ 2H/3;
  one array must fit in one generation). Record `jcmd <nm> VM.flags` (`MaxHeapSize`, `MaxNewSize`, `OldSize`).
- **Capacity constraints (all at shipped defaults; V6):** `yarn.nodemanager.container-diagnostics-maximum-size` unset →
  10000; `yarn.nodemanager.container.stderr.pattern` unset → `{*stderr*,*STDERR*}`; `yarn.nodemanager.container.stderr.tail.bytes`
  unset → 4096 (the `yarn-default.xml:4140` key has a trailing space, so the code default applies anyway);
  `yarn.nodemanager.resource.memory-mb` = −1 → 8192 (record the NM log line), `yarn.nodemanager.resource.cpu-vcores` = −1 → 8;
  `yarn.scheduler.minimum-allocation-mb` = 1024, `maximum-allocation-mb` = 8192;
  `yarn.nodemanager.container-log-monitor.enable` = false; `yarn.log-aggregation-enable` = false;
  `yarn.nodemanager.recovery.enabled` = false; `yarn.nodemanager.log.retain-seconds` = 10800;
  `ipc.maximum.data.length` 128 MiB (heartbeats carry ≤ 20 KB per container); `hadoop.security.authentication` = `simple`;
  `yarn.acl.enable` = false; NM web `hadoop.http.authentication.simple.anonymous.allowed` = true (X245). None derives from
  the heap.
- **Bring-up settings (environment):** host names; `fs.defaultFS` on the node's HDFS (NN + DN, for the distributed-shell
  staging); `yarn.nodemanager.local-dirs`, `log-dirs`, `hadoop.tmp.dir`, conf/log/pid dirs under the run folder
  (environment.md §4 layout, daemons started one by one); `yarn.nodemanager.aux-services=mapreduce_shuffle` and its class
  (owner ruling 2026-12-03; unused by this case's workload). If the distributed-shell AM is killed by the default
  virtual-memory check (a JDK 8 artefact seen in stage 4), `yarn.nodemanager.vmem-check-enabled=false` is set and
  recorded as an environment deviation. Full `*-site.xml` diffs kept.
- **Workload settings (the submitter's own choices, not server constraints):** distributed shell (shipped
  `share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar`) with its default container and AM memory (10 and
  100 MB, normalised to 1,024 MB each); `-num_containers` 1 or 7; retry arms add `-container_retry_policy 1
  -container_max_retries -1 -container_retry_interval <R ms>` (`Client.java:394-407`, passed to the
  `ContainerRetryContext`, `ApplicationMaster.java:713-727`, `:1556-1559`); `-timeout 14400000` (the client's 600 s default
  would kill the app, `Client.java:591`).
- **Instrumentation flags (no effect before the failure):** `YARN_NODEMANAGER_OPTS="-Xloggc:<run>/gc-nm.log
  -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"`; `-XX:+HeapDumpOnOutOfMemoryError
  -XX:HeapDumpPath=<run>/` in the 2 and 4 GiB arms only; NM log4j at INFO (the launch-failed, relaunch and state-transition
  lines are INFO/WARN).
- **Budget (V7): the NodeManager Java heap**, set per arm with `YARN_NODEMANAGER_HEAPSIZE` (applied as `-Xmx` by
  `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*: **2 GiB** (the standing rule's ideal; main
  condition of T1, T7S and every control and intervention); **4, 8, 16 GiB** (upward search, T7S); **JVM default** (no heap
  variable, as shipped; ¼ of RAM, measured 30.0 GiB on these nodes by C1 — record it), the shipped deployment and the
  largest budget. Direct memory: not involved. Container/cgroup: none (the NM is not containerised). Bystanders: NN, DN, RM
  at `-Xmx2g` each, recorded.

### 2.4 Ceiling arithmetic

All numbers from `scripts/arith.py` (frozen with this design). Baseline B (fresh NM serving one application, live heap after
full GC) 40–150 MB (stage 4: ≈ 4 MB of `char[]`; B10: ≈ 40 MB live), measured in R0. Effective capacity for these
multi-hundred-MB arrays: between the old generation (2H/3) and the whole heap H.

- **C (contract):** 10,000 characters = 20 KB per container; × 8 containers = 160 KB. Nothing else in the domain map has a
  contract. Legitimate ceiling at defaults: a container with a few stderr files and a 4,096-B tail keeps ≈ 2 × (10,000 +
  4,500) characters ≈ 60 KB; harmless.
- **Per file** (255-character names with both strings; E = 2N + 1): D = 514 N + 158…407 characters; c ≈ 1,028 N B; U per
  container ≈ 2c ≈ 2,056 N B.
- **Needs** (peak live bytes = B + multiples of c, §2.1 step 5):
  - **T1** (one `NEVER_RETRY` container, one failure): a = max(a_L, a_D) ∈ [6, 8] c.
  - **CB** (one retry-forever container, steady state or the doubling failure): 2c + max(a_L, 4c), or the doubling moment
    6c → [6, 10] c.
  - **T7S** (7 retry-forever containers, failures staggered so one is handled at a time): retained 7 × 2c = 14c plus one
    failure's max(a_L, a_D = 4c) → [18, 22] c (cycle 2's doubling moments give 18–21 c; overlap of handling windows, if any,
    only raises it).
  - **I2** (T7S load, array trimmed to the length after each cut): retained ≈ 0, one failure [4, 8] c.
- **Boundaries** N₁(H) = [(2H/3 − B_hi)/(a_hi · 1,028), (H − B_lo)/(a_lo · 1,028)] files per container:

  | H | T1 N₁ | T7S N₁ |
  |---|---|---|
  | 2 GiB | [155.8k, 341.7k] | [56.7k, 113.9k] |
  | 4 GiB | [329.9k, 689.8k] | [120.0k, 229.9k] |
  | 8 GiB | [678.1k, 1,386k] | [246.6k, 462.1k] |
  | 16 GiB | [1,374k, 2,779k] | [499.8k, 926.3k] |
  | 30.0 GiB (JVM default) | [2,593k, 5,216k] — beyond the 2 M-per-dir limit below | [942.9k, 1,738.7k] |

- **Arms** (need [lo, hi] against old gen / heap, GB; capacity per container; U/K per container in characters):

  | Arm | N per container | H | c (MB) | need (GB) | old / heap (GB) | kept capacity (chars) | U/K |
  |---|---|---|---|---|---|---|---|
  | CA1 | 100k | 2 GiB | 102.8 | [0.66, 0.97] | 1.43 / 2.15 | 102,800,988 (NEVER_RETRY: −120) | 10,280 |
  | T1 boundary | 200k / 300k | 2 GiB | 205.6 / 308.4 | [1.27, 1.79] / [1.89, 2.62] | 1.43 / 2.15 | — | — |
  | **T1** | 400k | 2 GiB | 411.2 | **[2.51, 3.44]** | 1.43 / 2.15 | 411,200,868 | 41,120 |
  | **T7S** | 120k | 2 GiB | 123.4 | **[2.26, 2.86]** | 1.43 / 2.15 | 123,360,988 | 12,336 |
  | CB | 120k (1 container) | 2 GiB | 123.4 | [0.78, 1.38] | 1.43 / 2.15 | 123,360,988 | 12,336 |
  | I2 | 120k | 2 GiB | 123.4 | [0.53, 1.14] | 1.43 / 2.15 | ≈ 10,000 | 1 |
  | T7S | 240k | 4 GiB | 246.7 | [4.48, 5.58] | 2.86 / 4.29 | 246,720,988 | 24,672 |
  | T7S | 480k | 8 GiB | 493.4 | [8.92, 11.01] | 5.73 / 8.59 | 493,440,988 | 49,344 |
  | T7S | 960k | 16 GiB | 986.9 | [17.80, 21.86] | 11.45 / 17.18 | 986,880,988 | 98,688 |
  | **T7S-def** | 2,000k | 30.0 GiB | 2,056.0 | **[37.05, 45.38]** | 21.47 / 32.21 | 2,056,000,988 | 205,600 |

  Margins: T1 and T7S needs exceed the whole heap at the band's low corner (T1 +17 %, T7S-2G +5 %, T7S-4/8/16G +3.5–4 %,
  T7S-def +15 %); CA1, CB and I2 stay below the old generation at the high corner (CA1 −32 %, CB −3.5 %, I2 −20 %). CB's
  margin is thin only at the band's worst joint corner (all `FileStatus` live, old generation only, B = 150 MB).
- **Limits checked:** the largest array (2D + 174 at N = 2 M, 2,056,000,988 characters) is below JDK 8's
  `MAX_ARRAY_SIZE` (2,147,483,639), so no "Requested array size exceeds VM limit" is expected; the join builder's
  doubling stays at 1,207,959,550 characters. An ext4 directory without `large_dir` holds ≈ 2.9–3.9 M entries of this
  length (2-level htree, 15 entries per 4 KiB leaf), so **N ≤ 2,000,000 per directory**; 7 × 2 M = 14 M inodes and ≈ 5 GB
  of directory blocks at the default heap.

### 2.5 Workload and environment

- **Node:** one free x86 stage-4 node (`pc91`, `pc82`, `pc72`, `pc75` or `pc99`) with the built distribution; take
  `/mydata/s4/NODE-LOCK` (HANDOFF rules); no other case's daemons. Pseudo-distributed (environment.md §4): NN, DN, RM, NM,
  daemons started one by one; the NM in the foreground under a wrapper so its exit status is recorded (`setsid bash -c 'yarn
  nodemanager > <run>/nm.out 2>&1; echo "exit=$? $(date +%s%3N)" > <run>/nm.exit' &`; record the `ps` line). Run data
  under `/mydata/jingsong-oom/B13/<run>/`, never `/proj`. Fresh configuration, HDFS format, NM local and log dirs for every
  run. **Pre-checks:** `python3` present; `df -i /mydata` ≥ 16 M free inodes; `tune2fs -l` features.
- **Container script** `harness/b13-container.sh <N> <D_s> <mode>` (run by distributed shell as `-shell_command "bash
  /mydata/jingsong-oom/B13/harness/b13-container.sh …"`; writes only to stdout, never to stderr): `d=${LOG_DIRS%%,*}`;
  index `i = (container sequence − 2) mod 7` from `CONTAINER_ID`; if `$d/.b13-made` is absent: `python3
  harness/mkfiles.py "$d" N` creates N empty files named `stderr.STDERR.<7-digit i>.` + `x` to 255 characters (`os.open(…,
  O_CREAT|O_EXCL)`, close; no `:`), prints `B13 MADE <count> <seconds>`, touches `.b13-made` (a name the pattern does not
  match), then sleeps `i × D_s` seconds (stagger, first launch only). Then by mode: `fail` → `exit 1`; `idle` (X245) →
  `sleep 3600; exit 0`. A creation error (ENOSPC, htree full) prints `B13 MAKE-FAILED` and exits 3 (the run is invalid, O8).
- **Submitter** `harness/submit.sh` (as user `mallory`, `HADOOP_USER_NAME`): `yarn jar <dshell jar>
  org.apache.hadoop.yarn.applications.distributedshell.Client -jar <dshell jar> -shell_command "bash …/b13-container.sh N D
  mode" -num_containers k -timeout 14400000 [retry options]`.
- **Arms' workloads:**
  - **T1, CA1, T1 boundary, I3:** k = 1, `NEVER_RETRY` (no retry options), mode `fail`, no stagger.
  - **T7S, I2:** k = 7, retry `-container_retry_policy 1 -container_max_retries -1 -container_retry_interval R`, mode
    `fail`, stagger D_s and R = 7·D_s: **D_s = 20 s** for N ≤ 240k, **40 s** for 480k, **60 s** for 960k, **90 s** for 2 M
    (R = 140, 280, 420, 630 s). If R0's handling time h at the arm's N (scaled linearly from R0) exceeds D_s / 2, D_s is
    raised to the next listed value (rule fixed now; overlap of handling windows is recorded, not required to be zero).
  - **CB:** k = 1, retry as T7S with R = 140 s, no stagger.
  - **X245** (supporting, §2.8): k = 7, mode `idle`, N = 100k each (700k files), no failures.
- **Sequence per run:** configure → start NN, DN, RM, NM → baseline 30 s (sampler, probe) → submit → wait for `B13 MADE` in
  every container's stdout (read from the file, not through the NM web) → run until the endpoint or the stopping budget →
  if the NM is up: kill the attacker app (`yarn application -kill`), 60 s, **victim check** (user `victim` submits a
  1-container distributed shell `echo ok`; record success and time, limit 180 s), NM metrics → stop everything → copy small
  logs → delete the run's NM log dirs (`find … -delete`, timed) and data.
- **Steps before the arms:**
  - **R0a (calibration, no NM):** `harness/GlobProbe.java` (compiled against `$(hadoop classpath)`) runs, in a separate
    `-Xmx8g` JVM, the same calls on a directory of 50,000 such files: `FileSystem.getLocal(conf).getRaw().globStatus(new
    Path(dir, "{*stderr*,*STDERR*}"))`, then the names and `StringUtils.join(", ", names)`, holding each result while the
    driver takes `jcmd GC.class_histogram`. Records E (expected 2N, plus `stderr` if present), bytes per `FileStatus`
    entry f, the joined length (`Σ len + 2(E − 1)`: 514 N − 2 for a directory holding only these files), and the listing time per entry.
  - **R0b (calibration, NM, 2 GiB):** k = 1 retry container, N = 20,000, R = 10 s, 6 failures, then `jcmd
    GC.class_histogram` and one `jmap -dump:live`; jhat OQL reads the container's `ContainerImpl.diagnostics` `count` (K,
    expected 10,000) and `value.length` (expected 2D + 174 with D = 514 N + 6 + the fixed exit text of 152–401 characters, R0a's list length checking the 514 N); also
    B, the handling time h per failure (NM log: "Container launch failed" WARN → "Relaunching Container" INFO), and the
    creation rate. Predicted need [0.16, 0.36] GB: no OOM.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, transient** (D1, D2) | `jstat -gc <nm pid> 250` (EU, OU, FGC, FGCT); `gc-nm.log` (full GCs and their before/after at each failure) | 250 ms / each GC | yes |
| **U, retained** (D3) | heap dump at the first OOM (2/4 GiB arms; `-XX:+HeapDumpOnOutOfMemoryError`) and in R0b/CB at the end (`jmap -dump:live`): per `ContainerImpl` the `diagnostics.value.length` and `count`, all `char[]` ≥ 1 M characters and their referrers (JDK 8 `jhat -J-Xmx16g` OQL, as stage 4's `jhat-query.sh`); `jcmd GC.class_histogram` (`[C` bytes) in R0b, CB and I2 between failure windows only (it forces a full GC) | at OOM / end | yes |
| **K** | `count` in the same dumps (= 10,000 expected); the RM's container diagnostics length via `yarn container -status` (RM side, no NM listing) once per cycle in T7S/CB/I2 | per cycle | the counted side |
| **Failure timeline** | NM log: WARN "Container launch failed : Container exited with a non-zero exit code 1." (start of D1/D2), INFO "Relaunching Container" / state transitions (end), per container → handling time h and overlap of windows; per-container failure count | each failure | — |
| **Files** | container stdout `B13 MADE <count> <s>`; `ls -f <dir> \| wc -l` once per container after the run | once | — |
| **Endpoint** | NM `.log`/`nm.out`: WARN "Caught exception in thread ContainersLauncher #k" + `java.lang.OutOfMemoryError` (caught launcher OOM; frames in `Globber`/`RawLocalFileSystem`/`Path`/`StringUtils.join`/`AbstractStringBuilder` ← `handleContainerExitWithFailure`), FATAL "Error in dispatcher thread" + "Exiting, bbye.." (dispatcher; frames in `ContainerImpl$RetryFailureTransition`/`ExitedWithFailureTransition`/`addDiagnostics`), FATAL "Thread … threw an Error" / "Halting due to Out Of Memory Error…" (default handler); `nm.exit`; pid gone; `dmesg` (no kernel OOM-kill expected) | after the run | — |
| **Service** | NM probe `http://<host>:8042/ws/v1/node/info` every 1 s; RM `yarn node -list -all` every 10 s; NM JMX `NodeManagerMetrics` (`ContainersRunning`, `AllocatedGB`) every 10 s (stuck containers); GC time share over 60 s windows (service-loss criterion ≥ 90 %); the victim check | 1 s / 10 s | — |

**No instrument may call the NM's container REST endpoints or container web pages** (`/ws/v1/node/containers…`,
`/node/containerlogs/…`, `/node/container/…`) outside arm X245: they list every container log dir (OC-245's holder).

Clocks: one node; daemon logs UTC and shell logs local — sampler, submitter and probes write epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).**
- **R0b:** no OOM; `count` = 10,000 and `value.length` = 2D + 174 ± 200 after ≥ 2 failures; h ≈ 0.5–2 s at 20k files.
- **T1 at 2 GiB, N = 400k:** the container makes 400k files and exits 1; within one failure's handling (seconds after the
  "Container launch failed" WARN) an `OutOfMemoryError: Java heap space` — most likely in `ContainersLauncher #k`
  (caught: the WARN with the error, no `EXITED_WITH_FAILURE` transition, the container stays RUNNING in NM metrics and the
  app never finishes) or in the dispatcher (NM exits 255) — 3/3. The 2 GiB dump shows the live set dominated by the glob's
  `FileStatus`/`URI`/`String` objects and/or the multi-hundred-MB `char[]` copies of the message. After the attacker app
  is killed, a container whose launcher died is expected to clean up (kill path) or stay stuck; the victim check records
  which.
- **T1 boundary at 2 GiB:** N₁ ∈ [156k, 342k]; the 200k and 300k runs are inside the band (either outcome allowed; they
  locate N₁).
- **CA1 (N = 100k):** no OOM; the container ends `EXITED_WITH_FAILURE`, the app FAILED, the RM diagnostics end with the
  last ≈ 10,000 characters of the name list; NM up; victim OK.
- **T7S at 2 GiB, N = 120k:** the 7 containers fail 20 s apart; the 1st cycle leaves ≈ 123 MB per container, the 2nd
  ≈ 247 MB; an OOM during cycle 2 or 3 (≤ 7 + 2 × 7 failures), in a launcher (caught; that container stuck), the dispatcher
  (NM exits) or another thread (halt) — 3/3. The dump at the first OOM shows ≥ 5 `ContainerImpl.diagnostics` arrays of
  123,360,988 characters (± 200) with `count` = 10,000 each, together ≥ 60 % of the live heap.
- **T7S upward (1 run each):** 4 GiB / 240k, 8 GiB / 480k, 16 GiB / 960k: the same endpoint (needs 3.5–4 % above the whole
  heap at the band's low corner).
- **T7S-def (JVM default heap ≈ 30.0 GiB, N = 2 M):** the same endpoint 3/3 within the first two cycles (≤ 7 × 90 s + 630 s
  after the files are made); full-GC thrash may precede it (service loss recorded with the default criterion).
- **CB (one container, N = 120k):** no OOM over 3 cycles; the kept capacity 123,360,988 characters with K = 10,000.
- **I2 (T7S load, trimmed):** no OOM; every container's array ≤ 10,000 + 2·(D + 26) only transiently, ≈ 10,000 after each
  cut; `jstat` OU returns to ≈ B between failures.
- **I3 (pattern `stderr`, T1 load N = 400k):** no listing and no name list (the glob has no wildcard, one `getFileStatus`);
  the diagnostics hold the exit line and the 4,096-B tail of `stderr`; no OOM; the app FAILED normally.

| # | Observation | Reading |
|---|---|---|
| O1 | T7S: per-container arrays ≈ 2D + 174 characters with `count` 10,000 (U ≫ C, K ≤ C) dominate the heap, and an `OutOfMemoryError` occurs (any NM thread) — caught launcher OOM with the container stuck, or the NM exits (dispatcher `exit(-1)` / `halt(-1)`) | **bypass confirmed with an OOM endpoint** (a caught OOM counts, owner 2026-12-06; an exit is the stronger endpoint) → if V1–V7: `verified-OOM · deployment` → true positive |
| O2 | T1: an `OutOfMemoryError` while one failure is handled (launcher or dispatcher), the dump/stack in D1/D2 | **unprotected transient confirmed with an OOM endpoint** (supports the verdict; I3 is its intervention) |
| O3 | T7S: retention measured (O1's arrays) but no OOM within the budget | `verified-gap` (bypass, retained U > C), the needs over-estimated → retry with larger N (bounded by 2 M per dir) |
| O4 | the kept capacity ≈ 10,000–20,000 characters after ≥ 2 failures (the array shrinks) | retention refuted (JDK assumption wrong) → T7S false positive; T1 stands alone |
| O5 | E = N + 1 (one pattern only) or the name list absent | the doubling or the list refuted: recompute with the measured E (R0a) — the needs halve; invalid if no list at all |
| O6 | first OOM in another thread (heartbeat, monitor, RPC, Jetty) or NM exit in any arm | record the thread and exit status; an endpoint beyond O1/O2 |
| O7 | N₁ or the OOM cycle outside the predicted band, O1/O2 otherwise holding | O1/O2 with the arithmetic corrected from R0a's f and R0b's B (record `VM.flags`) |
| O8 | file creation fails (`B13 MAKE-FAILED`), fewer than N files, or the containers never fail as planned | invalid run; at 2 M: rerun with N = 1.75 M (need [32.4, 39.7] GB by the same formula) if the directory is full |
| O9 | CA1 or CB reaches an OOM | the matched control fails: the contrast is not shown → retry (smaller control N) unless O1/O2 explain it |
| O10 | kernel OOM-kill, node trouble, or another tenant's process on the node | invalid run |

**Stopping budget.** Per run: the endpoint; or T1/CA1/I3: 120 s after the first failure is handled; T7S/I2 at 2–8 GiB:
3 cycles after the last stagger offset (≤ 9–21 min after the files are made); T7S-16G/def: 3 cycles or 35 min; CB: 3
cycles (≈ 8 min). Whole stage 2: **≤ 36 runs, ≈ 6 h of node time** (cap 8 h): prep and I2 build 45 min; R0a/R0b 20 min;
T1, boundary, CA1, I3 (12 runs) 50 min; T7S-2G, CB, I2 (10 runs) 90 min; T7S upward (3 runs) 45 min; T7S-def (3 runs) ≤ 100
min; X245 (4 runs) 20 min, run only if ≥ 30 min remain under the cap. No escalation beyond the listed budgets after an OOM;
the JVM-default heap is the last budget. After every run: no Hadoop daemon or YARN container left (`ps -eo pid,cmd | grep
-E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[A]pplicationMaster|b13-container'`), probes stopped, the run's
log dirs and their files deleted (record the deletion time), heap dumps analysed then deleted (keep size, sha256 prefix,
findings).

### 2.8 Controls and intervention

Same build and flags, fresh state, probes running.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T1-2G** test (transient) | 3 | defaults, H = 2 GiB | k = 1 `NEVER_RETRY`, N = 400k | O2 in 3/3 |
| **T1 boundary** | 1 each | as T1-2G | N = 200k, 300k | inside [156k, 342k]; locates N₁(2 GiB) |
| **CA1** fewer files (V2 for T1) | 3 | as T1-2G | N = 100k | no OOM; container `EXITED_WITH_FAILURE`; victim OK |
| **I3** no wildcard (V4 for T1) | 3 + 1 | `yarn.nodemanager.container.stderr.pattern=stderr` (intervention arm; an operator setting) | T1-2G load (3), T7S-2G load (1) | no OOM; diagnostics = exit line + 4,096-B tail; app FAILED normally (T1 load) / containers relaunch normally (T7S load) |
| **T7S-2G** test (retained × 7) | 3 | defaults, H = 2 GiB | k = 7 retry-forever, N = 120k, D_s = 20 s, R = 140 s | O1 in 3/3 (cycle 2–3) |
| **T7S-4G, -8G, -16G** upward | 1 each | defaults | N = 240k / 480k / 960k, D_s per §2.5 | O1 |
| **T7S-def** shipped heap | 3 | no heap variable (≈ 30.0 GiB) | N = 2,000k, D_s = 90 s, R = 630 s | O1 in 3/3 — the largest budget |
| **CB** one container (V2 for T7S) | 3 | as T7S-2G | k = 1 retry-forever, N = 120k, R = 140 s | no OOM over 3 cycles; kept capacity 123,360,988 ± 200 with K = 10,000 (dump at the end) |
| **I2** trim the array (V4 for T7S) | 3 + 1 | diagnostic build: in `ContainerImpl.addDiagnostics` after the `delete`, `if (diagnostics.capacity() > 2 * diagnosticsMaxSize + 1024) diagnostics.trimToSize();` nothing else; diff `harness/i2/containerimpl-trim.diff`; `mvn -o -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager package -DskipTests` on a `copy-source.sh` copy, the jar replaces `share/hadoop/yarn/hadoop-yarn-server-nodemanager-3.4.2.jar` in a separate distribution copy; the unmodified build must still give O1 | T7S-2G load (3), T1-2G load (1: still O2 — the transient is not touched) | T7S load: no OOM over 3 cycles, `count` = capacity ≈ 10,000 per container, diagnostics text identical to the unmodified build's (same last 10,000 characters) |
| **X245** supporting: whole-dir listing per GET (OC-245) | 3 + 1 | defaults, H = 2 GiB | k = 7 `idle`, N = 100k each; then g = 8 concurrent anonymous `curl http://<host>:8042/ws/v1/node/containers` in a closed loop for 120 s (3 runs), g = 1 (1 run, control) | per GET ≈ 0.45–0.8 GB live (700k names at ≈ 552 B + one directory's `File[]` ≈ 81 MB, `ContainerInfo.java:157-177`, `NMWebServices.java:220-249`): g = 8 → caught OOMs in Jetty threads (HTTP 500 / reset), NM up unless another thread takes it (O6); g = 1 no OOM |

V-mapping: V1 = T1-2G, T7S-2G and T7S-def (3/3 each); V2 = CA1 (T1), CB (T7S); V3 = the dumps' per-container
`value.length` against `count` (U vs K), `jstat`/GC-log steps at each failure, R0a's per-entry bytes; V4 = I3 (T1, 3 runs),
I2 (T7S, 3 runs), each with the unmodified build's O1/O2 as reference; V5 = the NM log stack with thread name + the 2/4 GiB
dumps (+ `nm.exit` and GC log where the NM exits); V6 = every capacity setting at its default in test arms (§2.3; the retry
context is the application's own choice); V7 = 2 GiB, upward to the JVM-default heap.

### 2.9 Owner calls and open points

**Blocking: none.** The design rests on rulings already made: a caught OOM counts as an OOM endpoint (2026-12-06); files a
job's own task writes into its own directories are a job-submitter capability (2026-12-06, B10) — here the container's own
log dir, which the NM exports to it for its logs; the MapReduce shuffle aux service is bring-up (2026-12-03). The
`ContainerRetryContext` (retry forever) is set by the application in its launch context; no NM setting bounds it, so it is
workload, not a constraint.

Open point (not blocking; for the coordinator): **arm X245 and `OC-245`.** X245 reuses this case's files to measure OC-245's
holder (an unauthenticated `GET /ws/v1/node/containers` lists every container log dir whole). It is supporting and decides
nothing for B13; `OC-245` stays `open`. The coordinator may mark `OC-245` `picked: B13 (arm X245)` and have stage 2 report
its result there, or leave it for its own case.

`sha256 of §1–§2 at freeze: 86eadb0b11f78b46ed0ce78cc614e23273b647bdcb9c86dc0dcfaaf7b8adf175` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-07 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 was run by a fresh OOM-agent session working as Jingsong on **2026-12-07** on `pc72`. Times are pc72's clock (MST);
daemon logs are UTC. The session checked the freeze first (sha256 of §1–§2 = `86eadb0b…`, the stated hash), took the node
lock `/mydata/s4/NODE-LOCK` at 13:42, ran R0a at 13:49 and R0b at 13:51, and the batch from 13:57 to 21:18 (the last OOM dump analysed by 21:30; node clean and lock released at 21:31): **2 calibration runs and 22 arm runs runs,
≈ 7.8 h of node time**, within the 8 h cap of §2.7. Amendment **A1** (files per container doubled after R0 showed one
listed entry per file, D_s from the measured h, count-based stop, run order) and implementation notes N1–N6 are in
[`amendments.md`](amendments.md); every A1 change was recorded before any test, control or intervention reading.

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom/B13/harness/`): `mkfiles.py` + `b13-container.sh`
(§2.5: N empty files `stderr.STDERR.<7 digits>.x…` of 255 characters in the container's own log dir, `.b13-made`, stagger
`i × D_s` on the first launch, then `exit 1`), `GlobProbe.java` + `r0a.sh` (R0a), `run.sh` (one run: fresh format, NN/DN/RM at
2 GiB, the victim NodeManager in the foreground under an exit-status wrapper in a swap-off user scope with the arm's heap,
GC-log and heap-dump flags; `jstat -gc` every 250 ms, RSS 1 s, NM `/ws/v1/node/info` probe 1 s, RM node state and NM JMX
`NodeManagerMetrics` 10 s; submit as `mallory` with distributed shell; wait for every `B13 MADE` read from the log dirs; stop
rule; end histogram/dump; app kill, victim check as `victim`; endpoint extraction; file count and timed deletion),
`batch.sh` + `spec-r0.txt`/`spec-main.txt` (sequential driver, PID in `/mydata/s4/DRIVER-jingsong-B13.pid`), `analyzer.sh`
(N4) + `dump-analyze.sh` (JDK 8 `jhat` OQL), `summarize.py` (one JSON line per run: [`logs/summary-all.jsonl`](logs/summary-all.jsonl)),
`stw.py` (worst-60-s stop-the-world share from the GC log), `excerpt.sh`, and `i2/` (I2 build script, diff, build log).
Excerpts per run in [`logs/`](logs/)`<run>/` (`run.log`, `endpoint.txt`, `nm-markers.txt`, `dump-analysis.txt`,
`getconf.txt`, `env.txt`, `vmflags.txt`, `made.txt`, `files-count.txt`, `jstat-every5s.txt`, probe tails, histogram tops).

**Environment (recorded per run).** `pc72` (`node2.jason92-326665`, 40 cores, Ubuntu 22.04, kernel `5.15.0-203-generic`,
125.8 GiB RAM, 8 GiB swap partition with ≈ 1 MB used; the NM's scope `memory.max = max`, `memory.swap.max = 0`). `/mydata`
ext4 without `large_dir`, 703 GiB and 50.0 M inodes free at the start. The node's 3.4.2 distribution copied to
`/mydata/jingsong-oom/B13/hadoop`, unpatched; I2 used the copy `hadoop-i2` (N2). OpenJDK `1.8.0_514`, Parallel GC; at 2 GiB
`MaxHeapSize` 2,147,483,648, `MaxNewSize` 715,653,120, `OldSize` 1,408,237,568 (old generation capacity 1,365.5 MB in
`jstat`). `getconf.txt` in every run shows every §2.3 capacity setting at its shipped default
(`container-diagnostics-maximum-size` 10000, `container.stderr.pattern` `{*stderr*,*STDERR*}`, `stderr.tail.bytes` 4096,
`resource.memory-mb` −1 / `cpu-vcores` −1 → logged `<memory:8192, vCores:8>`, minimum allocation 1024, log monitor off, log
aggregation off, recovery off, `simple` auth, `yarn.acl.enable` false, vmem/pmem checks on), except the pattern = `stderr`
in the I3 arms; `conf-diff.txt` shows only the bring-up settings of §2.3 (`vmem-check-enabled` was not needed).
**B** (NM heap after full GC, fresh NM, before the attacker) = **26.8–26.9 MB** in every run.

### 3.1 Calibration (R0)

| Run | What | Readings |
|---|---|---|
| R0a | `GlobProbe` on 50,000 files + `stderr`, separate `-Xmx8g` JVM, no NM | **E = 50,001** (one entry per file: `GlobExpander` keeps brace groups without `/` inside one pattern — row **O5**); joined length 12,850,006 = 257 N + 6; listing 8.5 s (170 µs per entry); live heap +104.7 MB for the `FileStatus[]` (**f = 2,094 B per entry** with a 49-character path), +27.7 MB names (554 B each), +25.7 MB joined string ([`logs/r0a/`](logs/r0a/)) |
| R0b | NM 2 GiB, 1 retry-forever container, N = 20,000, R = 10 s, 6 failures, then histogram and `jmap -dump:live` | no OOM; dump: the container's `diagnostics` **count = 10,000, `value.length` = 10,281,238** = 2D + 174 with D = 5,140,532 = 257 N + 526 (U/K = 1,028; the design's 2D + 174 rule holds exactly); h = 3.9, 3.6, 3.3, 3.6, 3.3, 3.3 s (0.175 ms per file); B = 26.8 MB, 46.1 MB after the 6 failures; victim OK ([`logs/r0b/`](logs/r0b/)) |

In the NodeManager each listed entry costs more than in R0a because the container log dir's path is longer: the T1 OOM
dumps hold ≈ 3.39 KB per `DeprecatedRawLocalFileStatus` with its `Path`, `URI`, `FsPermission` and strings (2.00 GB / 589 k).

### 3.2 Runs and readings

N = files per container (A1: twice the frozen value). **h** = handling time of one failure (NM log: "Container launch
failed" WARN → `RUNNING → EXITED_WITH_FAILURE / RELAUNCHING`). **t_OOM** = time from the failure's WARN to the first
`OutOfMemoryError` line. **K / capacity** = `ContainerImpl.diagnostics` `count` / `value.length` (characters) read from the
heap dump with `jhat` OQL. **STW** = largest stop-the-world share over 60 s in `gc-nm.log` (`stw.py`). **Victim** = a
1-container distributed shell `echo ok` as user `victim` after the attacker app was killed (limit 180 s). Old generation
capacity at 2 GiB: 1,365.5 MB (`jstat` OC).

| Run | Arm | Heap | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| t1-1 | **T1-2G** | 2 GiB | k = 1 `NEVER_RETRY`, N = 800k (made in 43 s) | **OOM** `GC overhead limit exceeded` on `ContainersLauncher #1` in the listing (`DeprecatedRawLocalFileStatus.<init>` ← `RawLocalFileSystem.listStatus:809` ← `Globber.doGlob:291` ← `FileSystem.globStatus` ← `handleContainerExitWithFailure:759`), **caught** by `ExecutorHelper`; NM up | t_OOM 137.7 s; dump (2.16 GB): **589,063** `DeprecatedRawLocalFileStatus` (+ as many `URI`, `Path`, `FsPermission`), `FileStatus[800007]`, `[C` 1.78 GB = 2.00 GB live ≈ 93 % of the heap; no diagnostics yet (`count` 0); STW 1.00; the container never left RUNNING; after the app kill it stayed in KILLING with its 1 GB allocated and the app in `FINISHING_CONTAINERS_WAIT` (YARN-11457's leak); victim OK (9.6 s) |
| t1-2 | T1-2G | 2 GiB | as t1-1 (46 s) | **OOM** `GC overhead limit exceeded` in `Container Monitor` (`ProcfsBasedProcessTree.constructProcessInfo` ← `ContainersMonitorImpl$MonitoringThread.run:539`) → `YarnUncaughtExceptionHandler` → `ExitUtil.halt(-1)`, "Halting due to Out Of Memory Error..."; **NM exit 255** | t_OOM 127.9 s, during the listing; dump: 589,224 statuses, `FileStatus[800007]`, 2.00 GB live; STW 0.99 |
| t1-3 | T1-2G | 2 GiB | as t1-1 (99 s) | **OOM** as t1-2 (`Container Monitor` → `halt(-1)`); **NM exit 255** | t_OOM 147.2 s; dump: 589,762 statuses, `FileStatus[800007]`; STW 1.00 |
| tb-400k | **T1 boundary** | 2 GiB | k = 1, N = 400k | **OOM** `Java heap space` on `ContainersLauncher #1` in the name join (`AbstractStringBuilder` growth ← `StringUtils.join:1079` ← `handleContainerExitWithFailure:780`), caught; NM up | t_OOM 77.7 s (after the whole listing); dump: all **400,001** statuses live (`FileStatus[400001]`, `[C` 1.28 GB) while the join's builder (69,468,158 characters) doubled; STW 0.19; container stuck in KILLING after the kill (as t1-1); victim OK |
| tb-600k | T1 boundary | 2 GiB | k = 1, N = 600k | **OOM** `Container Monitor` → `halt(-1)`; **NM exit 255** | t_OOM 120.9 s (listing); STW 0.98 |
| ca1-1..3 | **CA1** fewer files (V2 for T1) | 2 GiB | k = 1, N = 200k | **none** 3/3 | h = 37.4 / 36.8 / 35.4 s; `EXITED_WITH_FAILURE`, app FAILED normally (the AM's container report carries ≤ 10,000 characters ending `…, stderr.STDERR.0199999.xxx….`); peak OU 1,253 / 1,306 / 1,278 MB of 1,365.5 MB, 5–6 full GCs, STW ≤ 0.04; live 29.4 MB after the victim; victim OK 3/3 |
| i3-1..3 | **I3** pattern `stderr` (V4 for T1) | 2 GiB | T1 load: k = 1, N = 800k | **none** 3/3 | h = 0.0 / 0.1 / 0.1 s (one `getFileStatus`, no listing); diagnostics = exit line + `Error file: prelaunch.err.` + the (empty) 4,096-B tail of `stderr`; peak OU 26 MB; app FAILED normally; victim OK 3/3 — the unmodified build gives the OOM 3/3 at the same load (T1-2G) |
| t7s-1 | **T7S-2G** | 2 GiB | k = 7 retry-forever, N = 240k each (made in 85–219 s, so the stagger stretched to ≈ 95–135 s between failures), D_s 90 s, R 630 s | **OOM** `GC overhead limit exceeded` in `Container Monitor` → `halt(-1)`; **NM exit 255** | in cycle 1: 6 failures handled (h = 59, 43, 41, 43, 43, 44 s), then container 8's first failure and container 2's second (630 s after its relaunch) **overlapped** (WARN 10 s apart); t_OOM 34 s after the 2nd; dump (1.75 GB): **6 × `ContainerImpl.diagnostics` count = 10,000, capacity = 61,680,618** (= D + 86, D = 61,680,532: the first failure's capacity; U/K = 6,168; 6 × 123.4 MB = 740 MB = 44 % of the dump) + two listings in flight (`FileStatus[240007]` × 2, 242,980 statuses); STW 0.55 |
| t7s-2 | T7S-2G | 2 GiB | as t7s-1 (made 95–286 s) | **OOM** first `GC overhead limit exceeded` on `ContainersLauncher #7` (caught), then **`Java heap space` in the dispatcher** at `ContainerImpl.addDiagnostics:1099` (`AbstractStringBuilder.ensureCapacityInternal` ← `ExitedWithFailureTransition:1666`) → "Error in dispatcher thread" → "Exiting, bbye.."; **NM exit 255** | first OOM after 6 handled + 2 overlapping failures (as t7s-1); dump at the first OOM: **6 × count 10,000 / capacity 61,680,618**, 2 listings; NM web probe failed 184 times (≈ 3 min) before the exit; victim check timed out (180 s); STW 1.00 |
| t7s-3 | T7S-2G | 2 GiB | as t7s-1 (made 193–313 s) | **OOM** `GC overhead limit exceeded` on `ContainersLauncher #6` (caught); NM up | after 5 handled + 2 overlapping failures; dump: **5 × count 10,000 / capacity 61,680,618**, 340,349 statuses in 2 listings; STW 1.00; after the app kill 6 attacker containers stayed in KILLING (RELAUNCHING → KILLING waits for the pending relaunch; the launcher-OOM one never completes), **NM `AllocatedGB` = 6 and live heap 765.2 MB (`[C` 745 MB) after full GC**, 70 s after the kill; victim OK (9.7 s, it fitted in the 2 free GB) |
| cb-1..3 | **CB** one retry-forever container (V2 for T7S) | 2 GiB | k = 1, N = 240k, R = 140 s, 4 failures | **none** 3/3 | h = 41–44 s; end dump: **count = 10,000, capacity = 123,361,238** = 2D + 174 (U/K = 12,336) in each; live (histogram) **272.7 / 272.8 / 272.8 MB** = B + one 246.7-MB array, still 272.6–273.0 MB 70 s after the app kill (container in KILLING until its relaunch timer); peak OU 1,324–1,352 MB; STW ≤ 0.06; victim OK 3/3 |
| i2-1 | **I2** trim build (V4 for T7S) | 2 GiB | T7S load (k = 7, N = 240k each, made in 80–185 s), `hadoop-i2` (N2) | **OOM** `Java heap space` on `ContainersLauncher #1` in the name join's `toString` (`StringUtils.join:1081` ← `:780`), caught; NM up | **before any failure was handled** (`count` 0 in every `ContainerImpl`, nothing retained): container 2's first handling took > 110 s while five containers were still making files, and container 3's failure overlapped it (2 in flight, `logs/inflight.txt`); dump (1.55 GB): **480,008** statuses in `FileStatus[240001]` + `FileStatus[240007]`; STW 1.00; live 27.0 MB after the app kill; victim OK (N5) |
| i2-2 | I2 | 2 GiB | as i2-1 (made 9–177 s) | **none** | all **28** failures handled (4 per container), h = 82 (first), then 40.5–46.0 s; 2 handlings in flight **4 times** (after 4, 11, 18, 25 handled; 120 s in all) without OOM; end dump: **7 × `count` 10,000 / capacity 10,000** (the trim works: nothing kept beyond the cap); peak OU 1,365.5 MB (old generation full at the overlaps), 117 full GCs, STW 0.70; live 24.4 MB at the end; victim OK (112 s: the attacker's 7 GB stayed allocated in KILLING until the relaunch timers) |
| i2-3 | I2 | 2 GiB | as i2-1 (made 89–150 s) | **none** | all **28** failures handled, h = 72 (first), then 41.3–43.7 s; never 2 in flight; end dump 7 × `count` 10,000 / capacity 10,000; peak OU 1,351 MB, STW 0.50; victim OK |
| i2t1-1 | I2 at T1 load | 2 GiB | k = 1 `NEVER_RETRY`, N = 800k, `hadoop-i2` | **OOM** `GC overhead limit exceeded` in `Container Monitor` → `halt(-1)`; **NM exit 255** | t_OOM 140.1 s, in the listing; dump: **586,005** statuses, `FileStatus[800007]`, `[C` 1.78 GB = 2.00 GB live — the trim does not touch the transient (as the design expects: T1's OOM is the listing/join, not the kept capacity); STW 0.99 |
| t7s4g-1 | **T7S-4G** (upward point, V7) | 4 GiB (old gen 2,731 MB) | k = 7 retry-forever, N = 480k each (made in 1,711–2,578 s under journal I/O contention, so the `MADE` wait expired and the stagger collapsed, N6), D_s 90 s, R 630 s | **OOM** `Java heap space`: `Container Monitor` → `halt(-1)`, **NM exit 255**; also caught on `ContainersLauncher #6`, in an IPC reader and in Jetty | 10 failures, 6 handled (h = 90–120 s), up to **4 handlings in flight** at the OOM (`logs/inflight.txt`), OOM 304 s after the last failure; dump (3.33 GB): **4 × `count` 10,000 with capacity 123,360,618 (D + 86) ×2 and 246,721,238 (2D + 174) ×2** = 740 M characters = 1.48 GB kept (44 % of the dump; U/K up to 24,672) + 3 listings in flight (`FileStatus[480007]` × 3, 492,491 statuses); STW 1.00; victim timed out (NM gone) |

**Handling windows in flight at once** (`harness/inflight.py`, [`logs/inflight.txt`](logs/inflight.txt); N6): every T7S
OOM came at the first moment two handlings overlapped **with 5–6 kept arrays** (t7s-1 after 6 handled, t7s-2 after 6,
t7s-3 after 5; t7s-3 had survived an earlier overlap with 0 kept arrays). With the trim build, overlaps with nothing kept
were survived 4/4 times in i2-2 and OOMed once, in i2-1, where the overlap came during the other containers' file
creation with no failure handled yet (h > 110 s). CB and CA1 never had two in flight.

### 3.3 Deviations from the design (each also in [`amendments.md`](amendments.md))

- **O5 (row of §2.6), recorded before any test reading:** E = N + 1, not 2N + 1 — `GlobExpander` does not split a brace
  group without `/`, so each file is listed and named once (N3). Amendment **A1** doubled N in every arm to restore the
  designed bytes per container; T7S-def stayed at the 2 M ceiling.
- **h ≈ 10× the design's estimate** (0.175 ms per file in R0b, ≈ 42 s at 240k): A1 raised D_s to 90 s and R to 630 s and
  replaced the time-based stop by a count of handled failures; the stagger still did not keep handlings apart (above),
  because the containers' file creation (85–313 s at 7 × 240k, 29–43 min at 7 × 480k) overlapped the first failures.
- **Endpoint shape (O7-type, not a design change):** the T7S OOMs came in cycle 1–2 at the first two-handling overlap,
  not in cycle 2–3 by retained growth alone as A1 predicted; the first error was `GC overhead limit exceeded` in 8 of the
  10 OOM runs at 2 GiB (`Java heap space` in tb-400k and i2-1, both in the name join) and in different threads (launcher, `Container Monitor`, dispatcher, IPC reader). Per listed entry the
  NodeManager holds ≈ 3.4 KB (longer path than R0a's 2.1 KB), so the T1 need at 800k was ≈ 2.7 GB against the 2 GiB heap.
- **Tail dropped for the 8 h cap:** T7S-def (17:53), X245 (19:50) and I3 at T7S load (gate at 20:55; T7S-4G's 3.36 M
  files took until ≈ 21:10 to make and delete). OC-245 therefore has no B13 reading and stays `open`.
- **T7S-4G** ran with the `MADE` wait expired (N6): the run's window started before the files were made, so it reached 10
  failures (6 handled) instead of 28 and up to 4 handlings in flight; it is reported as one upward point, not a clean
  retained-only test.
- **Analysis (N4):** from `t1-3` on, OOM dumps were analysed by a separate niced `jhat` loop and then deleted
  (`deleted-dumps.txt` in each run's excerpt).
- **No `harness/submit.sh`:** the submission (§2.5 "Submitter") is inside `run.sh` (same command line, as `mallory`).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)), on the T1 condition (the
  stderr glob and the name join, an unprotected transient). The design's main claim, the retained-array bypass (T7S),
  is measured (U > C with K ≤ C in every T7S, CB and T7S-4G dump) and the trim intervention removed the OOM in 2 of 3
  runs, short of V4's ≥ 3, so the T7S condition stays a candidate (see below).
- **Per-condition status (detail):**

  | Condition | Status | V1 | V2 | V3 | V4 | V5 | V6 | V7 |
  |---|---|---|---|---|---|---|---|---|
  | **T1** one failing container, N = 800k files, NM heap 2 GiB | **`verified-OOM · deployment`** (unprotected transient) | 3/3 (t1-1 caught launcher OOM, NM up; t1-2, t1-3 NM exit 255) | CA1 (200k) 0/3 | dumps: 589,063 / 589,224 / 589,762 listed entries = 2.00 GB live (93 % of the heap); R0a per-entry bytes; no control counts this memory | I3 (pattern `stderr`) 0/3 at the same load | first error + stack in every run; 3 OOM dumps | all capacity settings at defaults (`getconf.txt`) | 2 GiB (standing rule) |
  | **T7S** 7 retry-forever containers, 240k files each, 2 GiB | `candidate` (V4 not met: I2 removed the OOM in 2/3); the bypass is measured, its OOM share is not shown to the protocol's bar | 3/3 (t7s-1, t7s-2 NM exit 255; t7s-3 caught, NM up with 6 containers stuck and 745 MB pinned) | CB (1 container) 0/3 | **U > C, K ≤ C**: 5–6 arrays of 61,680,618 characters with `count` 10,000 at each OOM (U/K 6,168); CB 123,361,238 (U/K 12,336) | **I2 (trim) removed the OOM in 2/3, not ≥ 3**: i2-2 and i2-3 handled all 28 failures with capacity 10,000 (i2-2 through four two-handling overlaps); i2-1 OOMed in the name join before any failure was handled (two overlapping handlings during the file creation, nothing kept). Every T7S OOM came at the first overlap with 5–6 kept arrays | stacks + 3 dumps; t7s-2's dispatcher OOM in `addDiagnostics:1099` | defaults | 2 GiB; upward 4 GiB (480k each): OOM 1/1 with 4 kept arrays (1.48 GB, 2 at 2D + 174) and up to 4 handlings in flight (N6), so not a clean retained-only point; T7S-def not run (cap) |

- **Reason:** when a container exits non-zero, the NodeManager's launcher thread globs the container's own log dir with
  the shipped pattern `{*stderr*,*STDERR*}` and keeps one `FileStatus` (with its `Path`, `URI`, `FsPermission` and two
  copies of the full path, ≈ 3.4 KB here) for every matching file (`ContainerLaunch.java:759`; `RawLocalFileSystem.listStatus`
  builds the whole array), then joins every matching name into the exit diagnostic (`:780`). Nothing bounds the number of
  files: the container makes them itself in the directory the NM gives it for its logs, empty files cost nothing against
  the byte-based log limits, and `yarn.nodemanager.container-diagnostics-maximum-size` (10,000 characters) is applied
  only afterwards, in `ContainerImpl.addDiagnostics`. One job submitter's container with 800,000 such files therefore made
  the 2 GiB NodeManager list 589 k entries (2.0 GB) and run out of heap within 2.5 min of its failure, 3/3: in one run the
  `OutOfMemoryError` was caught on the launcher thread (NM up, the container stuck in RUNNING/KILLING with its 1 GB
  allocated, YARN-11457's leak), in two the `Container Monitor` thread hit it and `halt(-1)` ended the NodeManager (exit
  255), killing every container on the node. 400,000 files OOMed in the name join (caught), 200,000 did not (0/3), and the
  pattern `stderr` (no wildcard, no listing) removed the OOM at 800,000 (0/3). The design's second mechanism is real as
  measured: `addDiagnostics` appends the whole message before cutting to 10,000 characters and `StringBuilder.delete`
  never shrinks the array, so each container keeps D + 86 characters after one failure and 2D + 174 after two (R0b, CB, the
  T7S dumps; K = 10,000 every time, U/K up to 12,336 here), and that memory stays after the application is killed until
  the container leaves the NM context. With 7 retry-forever containers (240k files each) the NodeManager ran out of heap
  3/3 at 2 GiB, each time at the first overlap of two handlings once 5–6 such arrays (0.62–0.74 GB) were kept; with the
  trim build (I2: capacity cut back to the cap after each failure) two runs handled all 28 failures (one through four
  such overlaps) and one OOMed from two overlapping handlings during the file creation with nothing kept. The kept
  arrays' share of the OOM is therefore supported (2/3) but not shown to the protocol's ≥ 3 intervention runs, and at
  4 GiB (480k files each) the OOM came with 4 kept arrays (1.48 GB) and up to 4 handlings in flight. Interpretation: unprotected amplification (the whole directory listed and every
  name joined for an exit message whose kept size is capped at 10,000 characters) — suspected implementation defect;
  the cap's length-only check (bypass, accounting mismatch) adds a retained copy per container.
- **For retry:** not applicable to the verdict. For the bypass claim alone (owner note b), a better design would make the
  handlings strictly sequential (containers create their files before any fails, e.g. a shared start barrier, and D_s
  ≥ 2 h_max measured under no I/O contention) so that I2 can isolate the retained share, or use fewer files per container
  and more failures per container to let the kept 2D arrays dominate.
- **Owner notes:** (a) **A caught launcher OOM leaves the container stuck:** in t1-1, tb-400k and t7s-3 the `OutOfMemoryError` was caught by
  `ExecutorHelper` on the launcher thread, the NM stayed up, and the container never left RUNNING/KILLING, its 1 GB (6 GB in
  t7s-3) staying allocated after the app kill (the YARN-11457 leak shape); the NM's own exit (`Container Monitor` →
  `halt(-1)`, or the dispatcher's `System.exit` in t7s-2) took every container on the node down instead. (b) **The kept
  arrays outlive the application:** after the kill a retrying container waits in KILLING for its relaunch timer, so CB's
  247-MB array and t7s-3's 745 MB stayed live 70 s later. (c) **O5:** the shipped pattern lists each file once (E = N + 1),
  half the design's estimate; the NodeManager pays ≈ 3.4 KB per listed entry with its own path, so ≈ 400k–600k files in
  one container log dir are enough at a 2 GiB heap (≈ 200k are not). (d) **Not run (8 h cap):** T7S-def (2 M files per
  container at the default heap; predicted no OOM), I3 at T7S load and X245 (OC-245 stays `open`). (e) **New holder:** none
  proposed — every OOM stack ran through the two claimed holders (the glob/join at `ContainerLaunch.java:759/780` and
  `ContainerImpl.addDiagnostics`); the `Container Monitor`, IPC-reader and Jetty OOMs are victims of the same heap.
- **Node state:** `pc72`: no Hadoop daemon, YARN container, driver or `jhat` left (checked 21:31); node lock removed at 21:31; every made
  file deleted after its arm (inodes back to 0.15 M used), the OOM dumps deleted after analysis, the run copies
  `hadoop`, `hadoop-i2`, `i2-src` and the emptied container log dirs removed; **79 MB** left under
  `/mydata/jingsong-oom/B13/` (run logs, GC logs, `jstat`, consoles and harness).
