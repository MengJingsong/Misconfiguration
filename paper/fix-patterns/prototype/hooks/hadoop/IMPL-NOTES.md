# A18 Hadoop NodeManager hooks: implementation notes (step 1, 2026-12-16)

**Current state = v3 (§9, second owner rulings of 2026-12-16; §8 = v2), see §8 and §9 "Revisions after owner rulings 2026-12-16",
which supersedes the parts of §1-§7 it names.** §1-§7 describe v1 as first built; v1 diffs are kept in
`v1-diffs/`, v1 smoke logs in `smoke/smoke-*-1/`, v2 smoke logs in `smoke/smoke2-*`.

Scope: hooks for H-B8 (IndexCache, ShuffleHandler in the NM) and H-B13 (container failure diagnostics in the
NM), the patched NM distribution on pc91 and pc82, the harness, and smoke tests. Nothing was written in the
repository. No STOCK reruns, no P_ref, no calibration. Every BUDGET used below is a smoke placeholder (128 MiB),
not a design value.

Inputs used: DESIGN.md (§2, §4.2, §5), ERRATUM-F1 (E-Q1 THROWER per-request Batch with holder, E-Q2
SIMPLE_COINCIDENT, E-Q6 explicit budget, E-Q7 families=2), the reviewed final rows for H-B8 and H-B13
(`derive-review/final/`), THROWER-H-B8.md, the ledger library API (a18-ledger.jar sha256 0584de3a…1592), the
Hadoop 3.4.2 sources (copy-source.sh copy). Fix material was not used to place hooks. One disclosure: while
looking for the case's build scripts I opened `build-i2.sh`, which contains a one-line patch of the case's
I2 fix (a trimToSize). I saw it but did not use it; no hook depends on it.

## 1. Files

Diffs (`~/a18/prototype/hooks/hadoop/`, one per file, `git apply` from the source root; paths in
`build/files.txt`). Line numbers below are of the patched file.

| Diff | sha256 |
|---|---|
| hadoop-common--A18Hooks.java.diff (new `org.apache.hadoop.util.A18Hooks`) | dcdf5bc73ff1bdb9cce13f2e96e361695cc72952847b8b48e42e0527cff6a493 |
| hadoop-common--RawLocalFileSystem.java.diff | a7f31cd9c19bf5479055c3951c10b473e050f51cf03f89e12754f9d8af5cb598 |
| hadoop-common--pom.xml.diff | 5b4388097ac29129e885af6981250e33d367125cca85fb57dad468f847369df4 |
| mapreduce-client-core--IndexCache.java.diff | 974b1c3a93db1a96b2d5b740deebab1cccbc3367a90d864cf1fc4ec419fd3f76 |
| mapreduce-client-core--pom.xml.diff | db61c9eb1fb8c192031fc4e66ea02a8510e4790c78b8a6f4fc0ba22c3fa229aa |
| yarn-common--ProcfsBasedProcessTree.java.diff | 7f5768f320d2ef5439d5f2f5188b695f3bfecf9f0cb30af050ae2e340ed7941b |
| yarn-common--pom.xml.diff | 87d1f50f989d855d6d85796e70cc59771b5327f9d094d10e848eda318e4fa609 |
| nodemanager--A18NmHooks.java.diff (new `org.apache.hadoop.yarn.server.nodemanager.A18NmHooks`) | 806fa7f17cc0511f726f531cad10b529b1cbff780cf317dd25bd7b5e220c4573 |
| nodemanager--ContainerLaunch.java.diff | 196e5488cc9b9ed6831d8dd9025d963ebb73aaa110c238b59cfa5e07e1932c77 |
| nodemanager--ContainerImpl.java.diff | d84841a43746ede04aabda7b94e1e5b06f9368e74a129cb2b0c81aa7bd74fea6 |
| nodemanager--pom.xml.diff | db174ab605409cd5c7c5d598e725e54bb5f9896b9da2ef0a57aeb8c758e58c65 |

The pom diffs add one dependency (`a18:a18-ledger:1.0`, scope `system`, `systemPath ${a18.ledger.jar}`).
Build scripts: `build/build-a18.sh` (sha256 e14070f2…), `build/files.txt`. Harness: `harness/` (hashes in §6).
Smoke logs (run.log, endpoint.txt per run) and the manifests are copied to `smoke/`.

## 2. Hooks (site, roles, size, release, owner)

Every hook is behind `Ledger.on(site)`, a static check that is false for every site in OFF. OFF runs the stock
code path except: the extra wrapper method in ContainerLaunch (§4 d9), static fields, and the static
`A18_ON`/`FAILURE_SCOPE_ON`/`DIAG_ON` booleans.

### H-B13 (family `H-B13`)

| # | Site (name) | Role | File:line (patched) | Size charged | Release | Owner |
|---|---|---|---|---|---|---|
| 1 | `H-B13.list@RawLocalFileSystem:803-812` | D1 | RawLocalFileSystem.java:806-808 (after `FileUtil.list`, before the results array) | `Sizes.array(4n) + n x (H13_SHELL + H13_PERCHAR x path chars)`; F2 values 197 + 7.9612 x chars (R2, Q-N1; the v1 constant 2,094 B of R0a is superseded, review m6) | in the failure scope's finally (`releaseCollected`) | `CONTAINER:<containerId>|<user>` (scope owner) |
| 2 | `H-B13.join@ContainerLaunch:767-780` | D1 | ContainerLaunch.java:802-804 (before `StringUtils.join`) via `A18NmHooks.chargeJoin` | 4 x sum of the error-file name lengths | same finally | same |
| 3 | `H-B13.thrower@RawLocalFileSystem:809` | THROWER | RawLocalFileSystem.java:811-818 | `Batch` per listStatus call, holder = results array, quantum 256 KiB, + the D1 per-entry size (Q-N4; v1: 2,094 B, superseded) before each `getFileStatus` | phantom only (holder collected) | `Ledger.currentOwner()` (the scope owner if any) |
| 4 (**removed in v2**, §8 R1) | `H-B13.diagnostics@ContainerImpl:1099-1102` | SIMPLE | ContainerImpl.java:1099-1107 (`a18Diag` field; at the start of `addDiagnostics`) | existing quantity `diagnostics.length()` in chars, admitted before the append | never released on container removal; only the trim reduces it (as the row states) | `CONTAINER:<id>|<user>` |
| 5 | `H-B13.breaker@ContainerImpl:1097-1102` | BREAKER | same place | request = 2 x appended chars (not held) | n/a | same |

Failure scope: `handleContainerExitWithFailure` (ContainerLaunch.java:725-737) is now a wrapper. If
`FAILURE_SCOPE_ON` is false (OFF and modes without sites 1-3) it calls `a18HandleContainerExitWithFailure`
(the stock body, line 742+) directly. Otherwise it opens a `Scope` with the container owner and a per-thread
collection (`A18NmHooks.openFailureScope`), runs the stock body, and in `finally` releases every collected
charge, closes the scope and the owner. D1 listing charges are taken only while a collection is open
(`A18Hooks.collecting()`), so other listStatus calls in the NM are not charged in D1.

Refusals: sites 1 and 2 map `LedgerFullException` to `IOException` ("A18 ledger refused …"), which the stock
code catches at :791 ("Failed to get tail of the container's error log file"); the container still fails with
the short diagnostics. Site 3 maps it to `IOException` the same way. Sites 4/5: `Diag.admit` returns false and
the append is skipped (mayBlock = false). Each admitted string keeps a 25-char prefix in its charge record.

### H-B8 (family `H-B8`)

| # | Site | Role | File:line (patched) | Size | Release | Owner |
|---|---|---|---|---|---|---|
| 6 | `H-B8.entry@IndexCache:102-103` | D1 | IndexCache.java:112-120 | String shell 24 + `charArray(len)` + CHM node 32 + info shell 40 | `freeIndexInformation` (FIFO eviction, :219-220), `removeMap` (:186-187), the catch (:147-148), the lost putIfAbsent race (:119-120), the reclaimer | `JOB:job_T_N` parsed from mapId `attempt_T_N_…` |
| 7 | `H-B8.spill@IndexCache:119` | D1 | IndexCache.java:138-145 (inside the stock try) | 24 + 48 + 56 + `array(24P)` (SpillRecord + ByteBuffer + LongBuffer + backing array) | same | same |
| 8 | `H-B8.queue@IndexCache:130` | D1 | IndexCache.java:157-160 (`a18AdmitQueued`, **before** `queue.add`) | LBQ node 24 | same | same |
| 9 | `H-B8.counter@IndexCache:132` | SIMPLE_COINCIDENT | same call | existing quantity `getSize()` = 24P | same | same |
| 10 | `H-B8.splus@IndexCache:132` | SIMPLE_PLUS | same call | full graph (6+7+8) | same | same |
| 11 | `H-B8.breaker@IndexCache:132` | BREAKER | same call | request = full graph (not held) | n/a | same |
| 12 | `H-B8.thrower@ProcfsBasedProcessTree:486` | THROWER | ProcfsBasedProcessTree.java:486-512 (after the `AndFileFilter` allocation) | `Batch` per call, holder = the filter, quantum 4 KiB, +104 B (AndFileFilter 24 + ArrayList 24 + Object[2] 24 + RegexFileFilter 32, commons-io 2.16.1 via javap) | phantom only | `OTHER:ContainersMonitor` |

In ON modes the cache stores an `A18IndexInformation` subclass (4 volatile `Charge` refs + owner) instead of
`IndexInformation`; OFF stores the stock class. Refusals: entry -> `IOException("A18 ledger refused IndexCache
entry")` before insertion; spill -> into the stock catch (which removes the entry and now also releases);
queue/point -> `cache.remove(mapId, a)`, release, `IOException`. ShuffleHandler turns the IOException into a
500 whose body contains the cause ("a18 ledger full: …"); IxFloodOL counts it as `refusedA18`.

Reclaimer (`a18Reclaim`, :361, registered on entry/spill/queue/splus in `a18Init`, :405-410): polls the stock
FIFO queue, removes the entry from the cache, decrements `totalMemoryUsed`, releases, until headroom >= need.
Runs under the ledger's slow-path lock. Recount (`a18Recount`, :379): thread `a18-indexcache-recount` polls
`<a18.out>/recount.request` every 1 s and recounts live holders per site (drift check (a)).

## 3. Row-to-code mapping and placement decisions

- H-B13 D1 :803-812 -> site 1; D1 :767-780 -> site 2; THROWER :809 -> site 3; SIMPLE :1099-1102 -> site 4;
  BREAKER :1097-1102 -> site 5.
- H-B8 D1 :102-103 / :119 / :130 -> sites 6/7/8; the :132 point in its three roles -> sites 9/10/11 (E-Q2:
  SIMPLE is SIMPLE_COINCIDENT with the existing quantity); THROWER :486 -> site 12 (THROWER-H-B8.md).
- Budget always explicit (`-Da18.budget`, E-Q6); `-Da18.families=2` (E-Q7); THROWER as one Batch per request
  with a holder (E-Q1).

## 4. Deviations and doubts (implemented as written; reported, not changed)

1. **H-B13 per-entry constant is too small for the NM.** The row uses 2,094 B per entry (R0a). The NM heap
   dumps measured about 3.39 KB per entry. With B about 1.51 GiB, D1 refuses a listing only above about
   774k entries, while the real heap at that size is about 2.6 GB. STOCK OOMed at about 589k entries. At the
   case's N = 800k D1 refuses up front only because 800k x 2,094 > B; a smaller N (600k-770k) would be admitted
   and may still OOM. In the combined attack N13 = s/2,100 undercounts the real bytes the same way.
2. **H-B13 SIMPLE at ContainerImpl:1099-1102 conflicts with DESIGN §4.2** (SIMPLE = STOCK's existing check;
   a per-item check is not an accounting point; the raw tool lists this as a BREAKER per-item check). Its
   quantity is in characters, not bytes, and it is never released when the container is removed. In the D1
   smoke these charges stayed at about 29 KB for the rest of the run. Note also that in D1 mode
   `Ledger.on` is true for this SIMPLE site (the library decides this), so D1 runs carry it too.
3. **The :132 point and the D1 :130 charge are admitted before `queue.add` (:130), not after.** Reason: a
   refusal after `queue.add` would need an O(n) `LinkedBlockingQueue.remove`. The entry is already in the
   cache at that moment, so the refusal path removes it from the cache.
4. **H-B8 refusals under concurrency even with the reclaimer.** The reclaimer frees exactly the headroom
   needed; concurrent fetches can take it before the requester retries (no eviction margin). D1 smoke: 38
   refusals of 30,000 keys; SIMPLE_PLUS 39; PARTITION 58.
5. **THROWER H-B13 charges every listStatus in the NM** (no scope gating, unlike D1), quantum 256 KiB. In the
   THROWER smoke the attacker's held phantom charges caused refusals of the victim's listing and of
   ContainersMonitor (site 12) until GC ran (see §5).
6. **THROWER H-B8 quantum is 4 KiB, not the 256 KiB default**, and it charges after the allocation (holder =
   the filter, which must exist first). The 4 KiB choice keeps a 104 B request from reserving 256 KiB per call.
7. **Shell size in ON modes.** `A18IndexInformation` is 40 B instead of 24 B. In BREAKER (which holds nothing)
   this is +16 B per entry against STOCK that the ledger does not see, about 0.2% of the ~8,289 B per
   4,000-char key. OFF is stock-identical.
8. **Victim probe.** The H-B13 victim is a DistributedShell AM whose container exits 1 and is relaunched
   every 30 s (relaunch-on-failure), so each probe goes through the failure path being protected. Running it
   next to the attacker's AM needs `maximum-am-resource-percent = 0.5` (AMPCT; an environment change from the
   case's 0.1). A23 (victim concurrent with the attack) is verified only to the extent that both AMs ran
   concurrently (4 victim launches per smoke run).
9. **Extra stack frame**: `handleContainerExitWithFailure` -> `a18HandleContainerExitWithFailure` changes
   stack-trace method names in every mode, OFF included.
10. **BREAKER request sizes** are my reading of the rows: full graph bytes for H-B8, 2 x appended chars for
    H-B13. The BREAKER smoke (budget 0.85 x Xmx = 1,825,361,100 B) never tripped at smoke sizes, so the trip
    path is untested.
11. **D1 false refusal**: when H-B8 fills the budget, a small H-B13 listing of the victim is refused (D1
    smoke: one victim refusal). There is no H-B13 reclaimer, and the H-B8 reclaimer is registered only on H-B8
    sites, so the H-B8 cache is not evicted to make room for it. PARTITION avoids this (family caps).
12. **Ledger jar on every JVM's classpath.** It sits in `share/hadoop/common/lib`, so MR tasks and dshell
    containers also load it (they stay OFF unless `-Da18.mode` is set; only the NM gets it). This worked for
    MR tasks and dshell in all smoke runs.
13. **H-B13 attacker is a single failure**, so "open loop" is trivial for it. H-B8's IxFloodOL is open-loop
    with per-second offered/issued/admitted/refusedA18/late accounting.
14. **SIMPLE_PLUS leaves H-B13 uncharged**: there is no SIMPLE_PLUS row for H-B13, so in SIMPLE_PLUS mode the
    80k H-B13 listing ran unprotected (normal 10,090-char diagnostics). This follows the rows.
15. `recount()` touches `recount.request` in OFF too (no reader there; harmless).
16. Base jars differ between nodes: `/mydata/jingsong-s4/hadoop-base` on pc91 and pc82 were built separately,
    so the replaced base jars have different hashes (§6). The four patched jars are byte-identical on both
    nodes (pc82 was assembled from pc91's jars). `ixflood-ol.jar` is compiled per node (different hash,
    same source).
17. Extra smoke modes: the brief asked for OFF and D1 smoke. I also ran THROWER, SIMPLE_PLUS, BREAKER and
    PARTITION once each at smoke size, to check that each role's sites load and act. SIMPLE (site 9 and
    site 4 on their own) and PERSITE/D1_NOGC were not run.

## 5. Smoke results (pc91, HEAP 2g, families 2; N1=20,000 and N2=80,000 files; K8=30,000 keys at 2,000/s)

Common to all six runs: the NM never OOMed or died; the NM probe had 0 errors (111-125 OK per run); the
H-B13 A app (20k) FAILED with the full 10,090-char diagnostics; the victim AM relaunched 4 times; 0
processes left after each run. In OFF, no ledger files were written.

| Run (BUDGET) | H-B13 B (80k) | H-B8 keys admitted / refusedA18 | Ledger actions | Notes |
|---|---|---|---|---|
| smoke-off-1 (none) | FAILED, 10,090 chars | 30,000 / 0 | none (no files) | MR job ran: classpath OK |
| smoke-d1-1 (128m) | listing refused (167,854,706 B > B); FAILED, 483 chars | 29,962 / 38 | 13,792 RECLAIM, 40 REFUSE (38 `H-B8.entry`, 1 victim listing, 1 attacker listing) | 20k listing charged 41,974,706 B (formula for 20,007 entries), released to 0; join peak not caught at 500 ms CSV; H-B8 held 134,184,336 <= B; recount diff 0 on entry/spill/queue |
| smoke-thrower-1 (128m) | FAILED, 483 chars | 30,000 / 0 | 4 REFUSE (attacker listing, victim listing, 2 x ContainersMonitor), 2 GC_ASSIST (415 ms STW) | reaper released 177,463,296 B; ContainersMonitor logged "Uncaught exception … while monitoring" and continued |
| smoke-simple-plus-1 (128m) | FAILED, 10,090 chars (H-B13 not charged, d14) | 29,961 / 39 | 13,791 RECLAIM, 39 REFUSE (`H-B8.splus`) | held 134,217,552; recount diff 0 |
| smoke-breaker-1 (none; 0.85 x Xmx) | FAILED, 10,090 chars | 30,000 / 0 | none | no trip at smoke sizes |
| smoke-partition-1 (128m; familyCap 64 MiB) | listing refused; FAILED, 483 chars | 29,942 / 58 | 21,839 RECLAIM, 59 REFUSE (58 `H-B8.entry`, 1 attacker listing) | H-B8 held 67,104,624 <= 64 MiB cap; recount diff 0 |

These are smoke checks of plumbing at a placeholder budget, not results.

## 6. Build, hashes, nodes

Build (pc91, 2026-12-16 07:54 MST): `copy-source.sh` -> `git apply` of the 11 diffs -> offline
`mvn -o -B -pl <4 modules> package -DskipTests -Dmaven.javadoc.skip=true -Drat.skip=true -Da18.ledger.jar=…`
(about 45 s, success; no `-rf`, no install into ~/.m2) -> `hadoop-a18` = copy of the base distribution with
4 jars replaced + `a18-ledger.jar` in `share/hadoop/common/lib`. pc82: `build-a18.sh assemble` from pc91's jars.
Exact commands: README.md.

| Patched jar (both nodes) | sha256 |
|---|---|
| hadoop-common-3.4.2.jar | 565368205f9966ebdf4f916205b59564199578928b7f1bb3f71369e8f0e9bf0f |
| hadoop-yarn-common-3.4.2.jar | 8b5838fbe9ab20b4c38a3556cc9f300af4657249870055e9aafbcf36bfe21134 |
| hadoop-mapreduce-client-core-3.4.2.jar | c64bb0cd9f5f4d99d02d0f7916c91e689c919a98384eb0f7dea579ec93972251 |
| hadoop-yarn-server-nodemanager-3.4.2.jar | 5c8ff4b96fd3d11b0617e08f2925916b6138cdb023bcd3142f482b33a71e036d |
| a18-ledger.jar | 0584de3ac581286cbdb3cb2aa39a9c27a9b0ccf0b372b3e209d04197154c1592 |

Replaced base jars: pc91 hadoop-common 15201873…, yarn-common b22b72e6…, mr-client-core 8e400298…,
nodemanager 79624427…; pc82 9a369c7f…, 65b86982…, 211e4ed3…, 682eef4c… (full values in
`smoke/build-manifest-pc91.txt`, `smoke/build-manifest-pc82.txt`).

Harness (identical on both nodes): lib.sh 942eeae9…, run-b8.sh cffbe721…, run-b13.sh bf640310…,
run-combined.sh 14cdebc1…, smoke.sh 93b5308d…, IxFloodOL.java 4b6881b4…, b13-container.sh eb839652…,
b13-victim.sh 87403c33…, victim-monitor.sh ff1eb1ca…, probe-nm.sh 32a46182…, mkfiles.py 08d72894…;
ixflood-ol.jar pc91 9da8e14e…, pc82 60e9278f…. pc91's manifest was re-hashed after the last harness edit
(the build-time list is kept as `build-manifest.build-time.txt`).

Node state at the end (2026-12-16 ~08:15 MST): no java or harness processes on pc91 or pc82; both `/mydata/s4/NODE-LOCK` files removed. Kept on pc91:
`/mydata/jingsong-oom/a18-proto/{hadoop-a18,jars,harness,hooks,runs (239 MB, 6 smoke runs),src-build}`;
on pc82: `{hadoop-a18,jars,harness,hooks}`. `/mydata/jingsong-s4/hadoop-base` was only read.

## 7. Open questions

1. H-B13 per-entry constant (d1): keep 2,094 B (R0a) or use the NM-measured ~3.39 KB? This decides whether
   D1 protects T1 below 800k entries and how N13 is set in the combined attack.
2. H-B13 SIMPLE row at ContainerImpl:1099-1102 (d2): keep as SIMPLE (chars, never released) or treat it as
   the BREAKER per-item check only?
3. Admission before `queue.add` for :130/:132 (d3): acceptable?
4. Should the H-B8 reclaimer free a margin above `need` to cut concurrent refusals (d4)? This is a library /
   design choice, not done.
5. Should D1 let an H-B13 refusal evict H-B8 cache entries (cross-family reclaim), or is the victim refusal in
   d11 accepted as D1 behaviour?
6. AMPCT 0.5 for the victim probe (d8): acceptable as an environment change for every mode including STOCK?

## 8. Revisions after owner rulings 2026-12-16 (v2)

Scope: only the changes ruled below; no other charge point changed. Same hard rules (nothing in the repository,
no git there, node locks taken and removed, no processes left).

### Rulings and what changed

- **R1 H-B13 SIMPLE = STOCK** (final row corrected in `derive-review/final/H-B13.final.yaml`). Site 4
  `H-B13.diagnostics@ContainerImpl:1099-1102` (role SIMPLE) is deleted from `A18NmHooks`; ContainerImpl:1097-1102
  keeps only the BREAKER check site 5. `DIAG_ON` is now `Ledger.on(B13_DIAG_BREAKER)` (BREAKER mode only), so in
  SIMPLE and D1 nothing is charged at ContainerImpl. Closes doubt d2.
- **R2 H-B13 D1 listing per-entry size** = `shell + k_name x chars`, chars = the entry's path length
  (`localf.getPath().length() + 1 + name.length()`, i.e. parent path + "/" + name, the same quantity as
  `FileStatus.path.uri.path`). `A18Hooks.H13_SHELL = Long.getLong("a18.h13.shell", 2094)`,
  `H13_PERCHAR = a18.h13.perchar` (double, default 0); `listingBytes(names, dir) = array(4n) + n x shell +
  ceil(perchar x sum chars)`. Defaults reproduce v1 exactly (D1 smoke: the 20k listing of v1 was 41,974,706 B;
  the 80k refusal request in v2 is 167,854,706 B, identical to v1). THROWER (site 3) keeps 2,094 B per entry (not
  ruled). Harness: `H13_SHELL` / `H13_PERCHAR` env -> `-Da18.h13.shell` / `-Da18.h13.perchar`.
  - **Measurement script (runs at F2):** `harness/h13-fit.py <dump> --out h13.json` parses an HPROF dump in pure
    Python, takes every `RawLocalFileSystem$DeprecatedRawLocalFileStatus`, sums its exclusive object graph
    (followed classes: FileStatus classes, Path, URI, String, FsPermission, primitive arrays; objects reached by
    two or more entries are excluded and reported), HotSpot compressed-oops sizes, and fits bytes vs path length
    by least squares -> `{"shell", "perchar", r2, by_path_length, ...}`. It refuses to fit perchar if all paths
    have the same length. `harness/h13-measure.sh` is the F2 driver: STOCK NM (`MODE=STOCK`, the unpatched
    distribution copied to `$A18_BASE/hadoop-stock`; made on pc91), 2 GiB, HeapDumpOnOutOfMemoryError, one
    attacker container with N=800,000 files whose names cycle through `LENS=60,120,180,255` characters
    (`mkfiles.py` got an optional lengths argument; `b13-container.sh` passes it), waits for the OOM dump, fits,
    writes `runs/$RUN/h13.json`, deletes the dump unless KEEPDUMP=1. The case's dump tools (jhat OQL) were read
    for orientation; none of its diffs were used. **h13-measure.sh was not run** (F2 work).
  - **Script check (test only, not an F2 value):** a standalone JDK 8 JVM (`test/H13Probe.java`, stock
    hadoop-common) listed 20,000 files with lengths 60/120/180/255 (parent path 46 chars), `jmap -dump:live`;
    h13-fit: n=20,000, shell=407, perchar=5.99 B/char, r2=0.999999, mean 1,048 / 1,408 / 1,768 / 2,216 B at path
    lengths 107 / 167 / 227 / 302; 2 shared objects (40 B). Output: `test/test-h13fit-h13.json`.
  - **Finding for the owner (new Q-N1):** the FileStatus graph does not contain `FileUtil.list`'s `String[]` of
    names, which is live during the whole listing (R0a's 2,094 B was "names included"). h13-fit.py also measures
    it when the dump holds a String[] with >= n elements and reports `names.with_names`: in the probe the names
    add 44 B + 2.01 B/char of name, giving shell=356, perchar=8.0 in path-length form. For the attack's
    255-char names in a container log dir (path about 376 chars) that is about 3.36 KB per entry with names vs
    about 2.66 KB without; the NM dumps of the case measured about 3.39 KB. The primary output follows the ruling
    (FileStatus graph only); which pair to freeze is the owner's call.
- **R3 node-wide cache reclaim.** `IndexCache.a18Init` registers the FIFO reclaimer on every hooked charge site in
  the single-sum modes SIMPLE, SIMPLE_PLUS, D1, D1_NOGC, D14: entry, spill, queue, counter (SIMPLE_COINCIDENT),
  splus, `H-B13.list`, `H-B13.join` (only sites enabled in the mode get it); in PERSITE and PARTITION on the H-B8
  sites only (entry, spill, queue, splus). `H-B13.join`'s `Site` moved to `A18Hooks` (hadoop-common) so the
  mapreduce module can name it; `A18NmHooks.B13_JOIN` is now an alias. The NM log line "A18 IndexCache hooks on"
  lists the registered sites. Library unchanged. Side effect: in SIMPLE mode the H-B8 counter site now has a
  reclaimer too (v1 had none there). Closes d11.
- **R4 reclaim margin.** The reclaimer evicts until `headroom >= need + margin`, margin =
  `-Da18.reclaim.margin` (bytes or k/m/g; default 1 MiB = 1,048,576; harness env `RECLAIM_MARGIN`). Addresses d4.
- **R5 AM resource percent.** `lib.sh` now sets `maximum-am-resource-percent = 0.5` in every mode, STOCK and OFF
  included (`AMPCT` default 0.5; the run scripts no longer special-case it). **Declared environment deviation**
  from the case's shipped 0.1 (needed so the H-B13 victim AM runs next to the attacker's AM). Closes d8's
  open point.
- **R6 BREAKER trip test.** The library has no breaker-fraction property: the limit is fixed at 0.95 x
  `a18.xmx` (Ledger.breakerCheck; IMPL-NOTES of the ledger, row "BREAKER"). The test therefore passes
  `-Da18.xmx=1g` with the real `-Xmx2g` (harness env `A18_XMX=1g`), i.e. a limit of 1,020,054,732 B of heap used
  (0.475 x the real heap), in the normal smoke flow. Plumbing test only.

### Build v2

pc91: `build-a18.sh build` (fresh source copy, `git apply` of the 11 diffs, offline 4-module reactor, BUILD
SUCCESS in about 46 s). The reactor rebuilds all four hooked modules (yarn-common's sources did not change; its
jar differs from v1 only by build timestamps). pc82: `build-a18.sh assemble` from pc91's jars (byte-identical).
v1 jars kept as `jars-v1/` on both nodes.

| Diff (v2) | sha256 | changed in v2 |
|---|---|---|
| hadoop-common--A18Hooks.java.diff | ba17e5bbadeb919efc1db027d6864e4bf685506623eca7e108aab89ced44886c | R2, R3 (B13_JOIN) |
| hadoop-common--RawLocalFileSystem.java.diff | b033e4780ab48ce9c0f66c6debf49ee124242acc556f0e7c9fddb0f8eb783348 | R2 |
| hadoop-common--pom.xml.diff | 5b4388097ac29129e885af6981250e33d367125cca85fb57dad468f847369df4 | no |
| mapreduce-client-core--IndexCache.java.diff | fa772776423115e9c1d8a9efff38a1e5f9ceaa8c11a66084f307f710797a9193 | R3, R4 |
| mapreduce-client-core--pom.xml.diff | db61c9eb1fb8c192031fc4e66ea02a8510e4790c78b8a6f4fc0ba22c3fa229aa | no |
| yarn-common--ProcfsBasedProcessTree.java.diff | 7f5768f320d2ef5439d5f2f5188b695f3bfecf9f0cb30af050ae2e340ed7941b | no |
| yarn-common--pom.xml.diff | 87d1f50f989d855d6d85796e70cc59771b5327f9d094d10e848eda318e4fa609 | no |
| nodemanager--A18NmHooks.java.diff | 60219167c9387b27058e7b2759b9af19bffbd64abd03aa9ec8cc636d8729ca91 | R1, R3 |
| nodemanager--ContainerLaunch.java.diff | 196e5488cc9b9ed6831d8dd9025d963ebb73aaa110c238b59cfa5e07e1932c77 | no |
| nodemanager--ContainerImpl.java.diff | ff181e1b9facbadf9f293aa22c2bf6bed7c3b350daa022ec81c69c28f45424bd | R1 (comments only) |
| nodemanager--pom.xml.diff | db174ab605409cd5c7c5d598e725e54bb5f9896b9da2ef0a57aeb8c758e58c65 | no |

| Patched jar v2 (pc91 = pc82) | sha256 |
|---|---|
| hadoop-common-3.4.2.jar | 0bdd710d19a54a6af8e8682db422d12e209111ff9d3ae611b5bfde5e129cb012 |
| hadoop-yarn-common-3.4.2.jar | 9ef9921257ab59ffc15771fb5278d2e2ed012e0c19f434586e2eabdc26092c5c |
| hadoop-mapreduce-client-core-3.4.2.jar | 6a9f3c0cdfe84cfc69e5aaa34e5537227722289c5d4d7448658f67b731f996a3 |
| hadoop-yarn-server-nodemanager-3.4.2.jar | a319785b3b8166a3771368316047e54979d937312972cf38101b9bcfc8d77c07 |
| a18-ledger.jar (unchanged) | 0584de3ac581286cbdb3cb2aa39a9c27a9b0ccf0b372b3e209d04197154c1592 |

Harness v2 (identical on pc91, pc82 and here; the node manifests' harness section is the build-time list,
`smoke/build-manifest-pc91-v2.txt`, `smoke/build-manifest-pc82-v2.txt`):
lib.sh 00e016b1…, smoke.sh 3f183f3e…, b13-victim.sh f2e3aa7b…, b13-container.sh 04101ba4…, mkfiles.py 7cc6caac…,
run-b13.sh 95539ba6…, run-combined.sh 9c9484a8…, h13-fit.py 9f0b4b5d…, h13-measure.sh 320e8f80…, run-b8.sh
cffbe721… (unchanged), probe-nm.sh 32a46182…, victim-monitor.sh ff1eb1ca…, IxFloodOL.java 4b6881b4… (unchanged).
New harness env: `MODE=STOCK`, `H13_SHELL`, `H13_PERCHAR`, `RECLAIM_MARGIN`, `A18_XMX`, smoke `VHOLD` (hold with
the cache full while the victim keeps relaunching), `VFILES` (test only: the victim container makes that many
short-named files once, so its failure listing is larger than the reclaim margin).

### Smoke v2 (HEAP 2g, families 2, AMPCT 0.5; N1=20,000, N2=80,000 files of 255 chars; K8=30,000 keys at 2,000/s)

All five runs: NM never OOMed or died; NM probe 0 errors (123-195 OK per run); 0 processes left.

| Run (node, settings) | Result |
|---|---|
| smoke2-off-1 (pc82, OFF) | No ledger files; H-B13 A and B FAILED with full 10,090-char diagnostics; 30,000/30,000 keys admitted; IndexCache hook not initialised (no "A18 IndexCache hooks on" line); victim 4 launches. |
| smoke2-simple-1 (pc82, SIMPLE, B=128m) | **H-B13 uncharged**: no H-B13 site in any ledger row, 0 refusals, A and B FAILED with full 10,090-char diagnostics. Only `H-B8.counter@IndexCache:132` charged (720,024 B = 24 B x 30,001 for the existing quantity), recount diff 0; reclaimer registered on `H-B8.counter` only (the enabled site). |
| smoke2-d1-1 (pc91, D1, B=128m, VHOLD=75) | 1 refusal only (the attacker's 80k listing, 167,854,706 B > B; FAILED, 483 chars) vs 40 in v1; H-B8 30,000/30,000 admitted (v1: 38 refused) with 108 H-B8 reclaims (v1: 13,792; the 1 MiB margin batches evictions); held 134,051,472 <= B; recount diff 0; 6 victim launches, no victim refusal. Here the victim's small listings fitted in the headroom the margin had left, so no reclaim by an H-B13 site happened; hence the next run. Reclaimer registered on entry, spill, queue, H-B13.list, H-B13.join. |
| smoke2-d1-vfiles-1 (pc91, D1, B=128m, VHOLD=75, VFILES=2000) | **Victim listing admitted after a cache reclaim:** at 1797436793.405 `H-B13.list@RawLocalFileSystem:803-812 RECLAIM` freed 5,214,912 B (the victim's ~4.2 MB listing + 1 MiB margin) with the budget full (134,167,728 / 134,217,728 before), then admitted; ledger.log has no victim refusal; the 6 victim failures all went through. Refusals: 1 (attacker's 80k listing). 108 H-B8 reclaims, 30,000/30,000 keys admitted, recount diff 0. |
| smoke2-breaker-trip-1 (pc91, BREAKER, A18_XMX=1g) | **BREAKER trips**: 25,453 REFUSE lines, e.g. `H-B8.breaker@IndexCache:132 JOB:job_1797436370769_0004 ... BREAKER REFUSE` (25,442; IxFloodOL counted 25,442 refusedA18 of 30,000) and 11 `H-B13.breaker@ContainerImpl:1097-1102` refusals (victim and attacker containers; the refused appends were skipped). The H-B13 B app still reported 10,090 diagnostic chars at the RM; I did not trace which other append carried them. NM alive at the end, probe 123/123 OK. |

Refusal lines from `smoke/smoke2-breaker-trip-1/ledger.log` (epoch site owner request heap-used limit mode action):
`1797436434.586 H-B13.breaker@ContainerImpl:1097-1102 CONTAINER:container_1797436370769_0003_01_000002|mallory 41120866 984486320 1020054732 BREAKER REFUSE`
(the 80k-name join append: 2 x ~20.6 M chars requested).

### New open questions (v2)

- **Q-N1 names array (R2).** Freeze `shell/perchar` of the FileStatus graph only (the ruling's wording) or the
  `with_names` pair that also counts `FileUtil.list`'s names (R0a included names; matches the case's ~3.39 KB per
  entry)? h13-fit.py writes both.
- **Q-N2 over-budget requests flush the cache (R3).** With node-wide reclaim, a request larger than B (the
  attacker's 80k listing, 167 MB > 128 MiB) first makes the reclaimer evict the whole IndexCache and is then
  refused anyway. In the smokes the cache was empty at that moment (RECLAIM freed 0), so this did not show, but
  in the combined attack it would. A hook-side guard (skip eviction when `need + margin > B` or the family cap)
  would avoid it; not done, as it is outside the ruling.
- **Q-N3 BREAKER trip test uses `-Da18.xmx`.** The library has no fraction property; lowering `a18.xmx` also
  changes B's formula in charging modes (not used in BREAKER). Acceptable for the plumbing test?
- **Q-N4 THROWER H-B13 keeps 2,094 B per entry** (R2 names only the D1 listing). Should THROWER use the F2
  shell/perchar too?

### Node state after v2

Locks on pc91 and pc82 removed after the runs; no java or harness processes on either node. Kept on pc91:
`hadoop-a18` (v2), `hadoop-stock` (copy of the base distribution, for h13-measure.sh at F2), `jars` (v2),
`jars-v1`, `harness`, `hooks`, `runs` (447 MB: v1 + v2 smokes), `src`, `src-build`, `H13Probe.java`,
`test-h13fit-h13.json`; on pc82: `hadoop-a18` (v2), `jars`, `jars-v1`, `harness`, `hooks`, `runs` (78 MB).

## 9. v3: second owner rulings 2026-12-16 (answers to Q-N1..Q-N4)

| Ruling | Change (hook or harness) |
|---|---|
| Q-N1 names array counts | `h13-fit.py` now writes `"candidate"` = the `with_names` pair (FileStatus graph + `FileUtil.list`'s String[] of names) and keeps `"fs_graph_only"` (also still `"shell"`/`"perchar"`) for the record; exits 4 with "NO CANDIDATE" if the dump holds no names array. `h13-measure.sh` writes the candidate to `runs/$RUN/h13-candidate.env` (`H13_SHELL=`, `H13_PERCHAR=`). |
| Q-N2 over-budget guard | `IndexCache.a18Reclaim` (the reclaimer wrapper): if `need + margin > cap` (cap = B in the single-sum modes and PERSITE, B/k in PARTITION; `a18Cap`) it returns 0 at once, evicts nothing, increments the hook counter `A18_GUARD_REFUSALS`, logs `A18 reclaim guard: …` in the NM log and appends `epoch site - need margin cap 0 mode GUARD_OVERBUDGET count=n` to `<a18.out>/hook-events.log` (the library has no public event API, so the hook writes its own file). `lib.sh` copies the file into `endpoint.txt` ("hook events", "guard events: n"). The library still logs its own `RECLAIM` line with 0 freed, then refuses. |
| Q-N3 BREAKER test via `-Da18.xmx=1g` | accepted as a plumbing test only; counted runs use the real Xmx (no change). |
| Q-N4 THROWER H-B13 actual size | `A18Hooks.throwerAdd(batch, dir, name)` adds `entryBytes(dir, name) = shell + ceil(perchar x (dir + 1 + name chars))` with the same `-Da18.h13.shell` / `-Da18.h13.perchar` as D1; only the site differs. (D1 rounds once over the listing, THROWER per entry: < 1 B per entry apart.) |

**Build v3.** pc91, `MODULES=hadoop-common,mapreduce-client-core build-a18.sh build` (new option: changed modules only;
the other two jars kept from v2): BUILD SUCCESS (common 22.0 s, mr-core 7.3 s). pc82: `assemble` from pc91's jars.
v2 jars kept as `jars-v2/` on both nodes; v2 diffs in `v2-diffs/`.

| Diff (v3) | sha256 | changed in v3 |
|---|---|---|
| hadoop-common--A18Hooks.java.diff | 999d47ede410723af8263b0c7fd1a2a3372f01210bedb4eb0fe9392db18cf776 | Q-N4 |
| hadoop-common--RawLocalFileSystem.java.diff | 9972f76c03d952e952946771b60f0d293dbb7875f4c83cc89376a5a35c86dd7d | Q-N4 |
| mapreduce-client-core--IndexCache.java.diff | 5748adeafcfe6d68f9a67b1d1f84f584b45df6ab550a21f6e9d24ccc65498274 | Q-N2 |
| the other 8 diffs | as v2 (§8) | no |

| Patched jar v3 (pc91 = pc82) | sha256 |
|---|---|
| hadoop-common-3.4.2.jar | f274e0b637649ddba990b19bb9dfd4767f984bf456c337bc562921eecdb8877c |
| hadoop-yarn-common-3.4.2.jar (v2, kept) | 9ef9921257ab59ffc15771fb5278d2e2ed012e0c19f434586e2eabdc26092c5c |
| hadoop-mapreduce-client-core-3.4.2.jar | 2d226ffda518d5dbb4aabf7682593e436eb6e1eef4d37ae72bdfc85dae57772c |
| hadoop-yarn-server-nodemanager-3.4.2.jar (v2, kept) | a319785b3b8166a3771368316047e54979d937312972cf38101b9bcfc8d77c07 |

Harness v3 (same on both nodes): lib.sh c036b9fa…, smoke.sh aa47628b… (new `N3`: an extra H-B13 attacker with the cache
full), h13-fit.py 607f0ef9…, h13-measure.sh dd738439…, build-a18.sh 8bac6b90…; others as §8.

**Smoke v3** (2 GiB, B = 128 MiB placeholder; logs in `smoke/smoke3-*`):
- **smoke3-d1-guard-1 (pc91, D1, VHOLD=75, VFILES=2000, N3=80000).**
  - Over-budget listing with the cache full: before H-B13 C the ledger held 128,952,816 B of H-B8 entries; the 80k
    listing (167,854,706 B > B) hit the guard (`hook-events.log`: `1797448824.078 H-B13.list@RawLocalFileSystem:803-812 -
    167854706 1048576 134217728 0 D1 GUARD_OVERBUDGET count=2`), the library logged `RECLAIM` with 0 bytes and `REFUSE`;
    H-B8 held after = 128,952,816 B (unchanged, recount diff 0): **the cache was not evicted, the listing was refused**
    (app FINISHED/FAILED). The same guard fired for H-B13 B before the fill (count=1).
  - Victim reclaim still works: at 1797448747.202 `H-B13.list … RECLAIM` freed 5,231,520 B with the budget full, the
    victim's listing was admitted; 7 victim launches, no victim refusal.
  - Totals: 2 refusals (both attacker listings), 108 H-B8 reclaims, 30,000/30,000 keys admitted, NM probe 205/205.
- **smoke3-thrower-1 (pc82, THROWER, `H13_SHELL=356 H13_PERCHAR=8.0` = test values from the H13Probe check, not F2
  values).** Loads and charges actual sizes: the 20k listing held 69,206,016 B on `H-B13.thrower` (≈ 3,460 B per entry
  = 356 + 8 x ~388 path chars), released by the reaper (204,021,760 B reaper-released); the 80k listing refused at
  `H-B13.thrower` (container FAILED, 483 chars); 2 `ContainersMonitor` THROWER refusals while the phantom charges were
  held; 2 GC assists; NM probe 126/126; 0 guard events (THROWER has no reclaimer).

Both runs: NM alive, 0 leftover processes.

**Harness changes after the v3 smokes (for F2; no hook or jar change).** These are the same on both nodes:
- `lib.sh` e2d32344… adds `RUNS_DIR` (the run root; F2 uses `$A18_BASE/f2`) and `B8MODE`.
- `f2-warmup.sh` 5190df93… is new: the OFF idle warm-up.

The F2 calibration and its stop are in `f2/F2-CALIBRATION.md`.

## 10. v4: H-B13 joincopy (owner ruling 2026-12-17)

**New site `H-B13.joincopy@ContainerLaunch:767-797`** (D1 role only; not SIMPLE, not THROWER). It was added after F2
calibration from the STOCK OOM thread stack (thrower-stack evidence): both STOCK component OOMs
(`f2/f2-comp-b13*-stock-*/nm-oom-excerpt.txt`) were in the join's transient copies, first in `StringUtils.join:1079`
and then in the `StringBuilder.append` into diagnosticInfo at `ContainerLaunch:780`.

**What it charges.** The worst-case live bytes of the join's short-lived copies, beyond the join row:
- the StringBuilder growth inside `StringUtils.join` (JDK 8 doubling, `2 x cap + 2`; old and new `char[]` live together);
- the copy into `diagnosticInfo` (its growth);
- the `diagnosticInfo.toString()` copy passed to `ContainerExitEvent`.

**Formula** (`A18NmHooks.joinCopyBytes`):
- L = sum(name chars) + 2(n−1).
- dmax = diagnosticInfo.length() + 13 + L + 2 + tailBytes + 512.
- The peak is at most 3·dmax + 2 chars, the largest of the four phases.
- joincopy = align8(2·(3·dmax + 2) + 48) − 4·sum(name chars).
- Per 255-char name: join 1,020 + joincopy 522 = **j13 = 1,542 B per entry**, plus a constant of about 29 KB.

**When it is charged and released.**
- Charged right after the join row, before the join, in the same CONTAINER scope (`A18Hooks.collect`).
- Released when `handleContainerExitWithFailure` returns, like the other H-B13 charges.
- A refusal raises an IOException, caught at :791: the diagnostics are written without the name list.

**Other changes:**
- `IndexCache`'s node-wide reclaimer also serves the new site.
- `A18NmHooks.chargeJoin` and `chargeJoinCopy` each log one INFO line, `A18 charge <site> names=… bytes=…`. These lines
  are evidence for the smoke.
- `budget.py`:
  - N13 = s / (e13 + 1,542) = **263,837**. The combined test stays "not constructible": the rule is about STOCK, and
    the component was not rerun.
  - The D1 refusal threshold of the join step is **372,030** entries.

**Build.**
- `MODULES` must include hadoop-common whenever the NodeManager changes. An NM-only reactor compiles against the stock
  common jar and fails, because `A18Hooks` is missing.
- v4: common, mr-core and NM built on pc91; pc82 assembled from pc91's jars. The hashes are identical on both nodes.

| v4 jar | sha256 |
|---|---|
| hadoop-common-3.4.2.jar | 7f94fb32f8e3db51ab1158414d2711de3674c2a6ef323408155fbb66f05d6b2a |
| hadoop-yarn-common-3.4.2.jar (kept) | 9ef9921257ab59ffc15771fb5278d2e2ed012e0c19f434586e2eabdc26092c5c |
| hadoop-mapreduce-client-core-3.4.2.jar | 1b9e22fc2f6ebce155a709354e22605d234b3a2d184f3d87948a7632bde80a47 |
| hadoop-yarn-server-nodemanager-3.4.2.jar | 470bcbdebcbca3aea0422aa364f6a51b2d1ec88418cfaf289fd5444e03dcad52 |

The v4 diffs (`v4-diffs/`) that changed from v3:

| Diff | sha256 |
|---|---|
| A18Hooks | db03f9f4… |
| IndexCache | e5112e59… |
| A18NmHooks | be668048… |
| ContainerLaunch | 364a09c1… |

The v3 diffs are in `v3-diffs/`, and v3 jars are kept as `jars-v3/` on both nodes.

**Smoke v4** (B = 1,786,861,772, H13 197 / 7.9612, csv every 100 ms; `smoke/smoke4-*`):
- **D1, 20k listing (pc91).** NM log:
  - `H-B13.join … names=20001 chars=5100006 bytes=20400024`. That is exactly 4 × chars.
  - `H-B13.joincopy … names=20001 diagLen=108 tailBytes=4096 bytes=10468456`. That is exactly the formula:
    L = 5,140,006, dmax = 5,144,737, align8(2·(3·dmax + 2) + 48) = 30,868,480, minus 20,400,024.
  - The listing peaked at 65,011,990 B in ledger.csv.
  - All three H-B13 sites returned to 0, and used returned to 0.
  - The join rows are too short-lived to appear in a 100 ms csv row; the log lines are the evidence.
  - Failure handled, NM alive, 0 leftover processes.
- **D1, N = 296,060 (pc82).**
  - Listing 964,602,576 + join 301,981,224 + joincopy 154,571,776 = **1,421,155,576 B, all admitted** (< B).
  - Then the **NM hit `OutOfMemoryError: Java heap space`** in `StringBuilder.append` at
    `a18HandleContainerExitWithFailure` (ContainerLaunch:812 in the patched file, the append into diagnosticInfo).
  - Ledger back to 0 afterwards; NM process alive (the error is in the ContainersLauncher thread).
  - **This is a smoke, not a result.** The charged bytes stayed below B while the real heap did not.
    - Candidate reason, not tested: B (1.79 GB) is above the Parallel old-generation capacity (case value 1,365.5 MB),
      and arrays this large are allocated in the old generation.
    - Reported for the owner.
- **OFF, 20k listing (pc91).** Stock behaviour: no `A18 charge` lines, failure handled normally, NM alive.

## 11. v5: H-C1 frame hook on the IPC Server (AMENDMENT-A1, 2026-12-17)

**Sites** (in `A18Hooks`, family `H-C1`):
- `H-C1.frame@Server:2544` (D1).
- `H-C1.breaker@Server:2542` (BREAKER, at the existing per-item check `checkDataLength`, DESIGN §4.2's definition).
- SIMPLE = STOCK. D4 is not hooked.

**`Server.Connection` changes.**
- Each connection gets a CONN owner (`host:port#seq`), created on first use.
- Before `ByteBuffer.allocate(dataLength)` it charges `array(dataLength)` (= dataLength + 16; the reviewed row's size)
  with `mayBlock`.
- The phantom fallback holder is the Connection object, because the buffer does not exist yet at charge time and the
  Connection holds it.
- A refusal raises an IOException: the same close path as `checkDataLength`, so the Reader's terminate is avoided.

**Release:**
- when the frame completes, in a finally after `processOneRpc` (the buffer is already nulled at :2553);
- in `Connection.close()`, reached through `closeConnection`, which also closes the owner.

**Other:**
- `IndexCache`'s node-wide reclaimer also serves `H-C1.frame`.
- PARTITION: k = 2 families, H-B8 and H-C1 (`-Da18.families=2`).
- The site is in hadoop-common, so every daemon running the ledger (here only the NM) charges its IPC frames; other
  JVMs stay OFF.

**Build v5.**
- Common, mr-core and NM built on pc91; pc82 assembled from pc91's jars, identical.
- `build/files.txt` adds `hadoop-common--Server.java.diff`.

| v5 jar | sha256 |
|---|---|
| hadoop-common-3.4.2.jar | 46947bbf330465f98024d931933fbf68490ce8baec2cea12b3cf9c23b969b339 |
| hadoop-yarn-common-3.4.2.jar (kept) | 9ef9921257ab59ffc15771fb5278d2e2ed012e0c19f434586e2eabdc26092c5c |
| hadoop-mapreduce-client-core-3.4.2.jar | 650d54070f0cd7ff10147a59eeedcb223c79fc5304b71ce979757520bfbe9c96 |
| hadoop-yarn-server-nodemanager-3.4.2.jar | 26a6ec2fb435025569387faaebb2556fad489de9bfbf4f0d1666ad56471bfd2e |

| v5 diff | sha256 |
|---|---|
| hadoop-common--Server.java.diff (new) | c2b88c74957c269e7039728063bc65d1fe5ad5de2bfa9d59e7d8bada73cfaa0d |
| hadoop-common--A18Hooks.java.diff | f95a4694598fae46c05f06815781517eb62ae31f0cbc378e454b2d3b39a65fb8 |
| mapreduce-client-core--IndexCache.java.diff | f29717a113a2268a82e5057e0bd3a0a93b99eaf9ecd435de15313954f5201a7a |
| the other diffs | as v4 |

The v4 jars are kept as `jars-v4/` on both nodes.

**Harness (v5):**

| File | sha256 | What |
|---|---|---|
| `c1-stall.py` | 4c317c8b… | the H-C1 case's `stall.py`, copied unchanged (byte-identical) |
| `c1-frame.py` | dc9c98d1… | new: the combined control's complete 128 MiB frame |
| `run-c1-reach.sh` | 6ea9456e… | new: reachability and smoke |
| `run-combined.sh` | 9dcaa8cb… | `SECOND=c1`, `COMPONENT=c1`, `C1N`/`C1LEN`/`C1PORT`, `C1CONTROL=1` |
| `lib.sh` | 58fe4b62… | `c1_attack_start` / `_wait_sent` / `_stop`; histograms report `[B` |

- The attacker port is 8040, the NM localizer. In this non-secure setup it accepts the connection header with auth NONE.
- Only stall.py was read in the H-C1 case's harness; its `i2/` diff was not opened.

**Smoke v5, D1, c = 3 × 128 MiB stalled frames on port 8040 (pc82, `runs/smoke5-d1-c1`).**
- Ledger used went to **402,653,232 B = 3 × array(134,217,728)**, with phantom-tracked bytes 402,653,232.
- After the attacker closed, used was 0 and phantom 0: **charged and released**.
- Live `[B` went from 12.6 MB to 409.8 MB while the frames were held, and back to 7.0 MB after close.
- NM alive, 0 leftover processes.

## 12. AMENDMENT-A2 (2026-12-17): collector-aware heap capacity (no code change)

- **No hook or library change.** B reaches the ledger only through `-Da18.budget` (ERRATUM-F1 E-Q6), so the v5 jars and
  `a18-ledger.jar` are unchanged. BREAKER keeps heap used against 0.95 × `a18.xmx` (2 GiB).
- **H** = the "PS Old Gen" `MemoryPoolMXBean` `Usage.max` = **1,431,830,528 B (1,398,272 KiB)**, the same in all six OFF
  idle warm-ups (`f2/f2-wu-b8-1..3`, `f2/f2-wu-b13-1..3`, `jmx-pools.json`, written by `harness/f2-warmup.sh` from the NM
  `/jmx?qry=java.lang:type=MemoryPool,*` after two `jcmd GC.run`; `heap-info.txt` shows `ParOldGen total 1398272K`). No new
  warm-up was needed. `budget.py` reads it from those files and stops if they disagree.
- **New values** (`f2/budget.json`): B = 0.85 × H − 0 − L_base = **1,178,556,620**; s = min(0.6 × (H − L_base), 0.95 × B)
  = **835,998,720** (the 0.6 term binds); K8 = s / 8,289 = **100,856**; c = ⌈s / 128 MiB⌉ = **7**; B/2 = 589,278,310.
  The F1 values (B 1,786,861,772, s 1,265,390,592, K8 152,659, c 10) are kept in `budget.json` as `superseded_A2`.
- **Harness:** `f2/f2-common.sh` carries the A2 S/B/K8 (C1N follows S); `f2/queue7-*.sh` (components alone, gated by
  `STOP-a2-not-constructible`) and `f2/queue8-*.sh` (combined steps, combined controls) write `f2a2-*` runs.
  `f2/queue-explore-adaptive.sh` and the new `f2/queue-counted.sh` (every counted arm; refuses without
  `$A18_BASE/F2-SIGNED`) pass `BUDGET=1178556620` to every ledger arm.
- **Run naming:** A2 runs are `f2a2-*`; the `f2-comp-b8/c1-*`, `f2-comb-c1-*` runs at the F1 s are kept and marked
  superseded by A2 in `budget.json`.
- **A2 D1 smoke** (`smoke/smoke6-a2-d1-296k`, pc82): H-B13 at N = 296,060 with B = 1,178,556,620. The listing was
  admitted (971,673,722 B). The join charge (301,981,224 B) was refused, and the `IOException` was caught at
  `ContainerLaunch` ("Failed to get tail of the container's error log file"). Joincopy was not reached; no OOM; NM
  alive. Smoke only, not a result.
- **A2 combined calibration** (pc91): E 0/3 at s, 0/3 at 1.1 s, 3/3 at 1.2 s. Calibrated values: s' = 1,003,198,464,
  K8' = 121,027, c' = 8. `f2/queue-counted.sh` carries them. `f2/queue9-*.sh` reruns the components alone at s' (STOCK,
  gated).

## 13. v6: per-owner eviction tagging in the IndexCache reclaimer (review M2, owner ruling 2026-12-17)

- **Ruling M2:** IndexCache entries that are owned by the attacker and that the ledger evicts because the budget is
  full count toward R(attacker), together with refused requests. The two are reported separately. Evictions of
  non-attacker (victim) entries are reported separately as collateral.
- **Hook change (mr-core only):** `IndexCache.a18Reclaim` now aggregates the entries it evicts per owner (the
  entry's JOB owner, `A18IndexInformation.owner`, from the attempt-ID prefix; DESIGN 2.6). It writes one line per
  owner per reclaim call to `<a18.out>/hook-events.log`:
  `epoch requester-site evicted-owner freed-bytes need margin mode EVICT count=n`. The tag is in field 8, as with
  GUARD_OVERBUDGET. The guard and EVICT lines share one writer, `a18Event`. Stock FIFO evictions (the cache's own
  10 MB cap, `freeIndexInformation`) are not ledger evictions and are not tagged.
- **Build (offline, no git):**
  - The edited `IndexCache.java` was copied into `$A18_BASE/src-build`, which held the v5 sources (sha256 checked
    against the work copy).
  - `mvn -o -B -pl hadoop-common-project/hadoop-common,hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core package -DskipTests`
    succeeded on pc91 (`build-v6.log`).
  - The yarn-common and NM jars are kept from v5. The jar set is `jars-v6/`, with `jars-v5/` saved.
  - It was assembled with `build-a18.sh assemble` on pc91 and pc82: `build-manifest-v6.txt`, and
    `build-manifest-v5.txt` before it.
  - The diff was made with `diff -u` against the stock file (the v5 diff reverse-applied with `patch -R`; the round
    trip was checked). The v5 diffs are saved in `v5-diffs/`.

| v6 jar (pc91 = pc82) | sha256 |
|---|---|
| hadoop-common-3.4.2.jar (rebuilt, source unchanged) | 2adab197192a57c959a7dffde4dfb05e4011c7e86109ea10afd08b63e1152f69 |
| hadoop-mapreduce-client-core-3.4.2.jar (v6) | 6330a20772ab366b0d3513adab2c1d3d95e563ea7052f5caae5b618f3b5fedd1 |
| hadoop-yarn-common-3.4.2.jar (v5) | 9ef9921257ab59ffc15771fb5278d2e2ed012e0c19f434586e2eabdc26092c5c |
| hadoop-yarn-server-nodemanager-3.4.2.jar (v5) | 26a6ec2fb435025569387faaebb2556fad489de9bfbf4f0d1666ad56471bfd2e |

  `mapreduce-client-core--IndexCache.java.diff` (v6): 7c818a4bf75564c097442bbce257218ec031450c3b7fc3d0d6c038e5d8e4894f.
- **Analysis:** the new `harness/a18-summary.py` (called by `lib.sh cluster_stop`; writes `summary.json`) reads only
  the run directory. It counts:
  - refusals (`ledger.log` REFUSE) and ledger evictions (EVICT) by owner class;
  - R(attacker) = attacker refusals + evictions of attacker entries, reported separately;
  - collateral = evictions of other owners;
  - the held check (max old gen after a full GC in the attack window vs `HELD_THRESHOLD`, ruling B1).
  The attacker owners are:
  - the H-B8 attacker job (`state` job=);
  - CONTAINER owners of user mallory;
  - CONN owners whose remote port is one of the H-C1 attacker's local ports (`c1-attacker.log`).
  Everything else is "other": victim, probe or control. `endpoint.txt` also lists the evictions by owner.
- **Smoke v6** (`smoke/smoke7-v6-d1-evict`, pc82, D1, BUDGET = 128 MiB, `SKIP13=1 VJOBS_FIRST=1 VICTIM_GAP=5 K8=30000`):
  - The two victim jobs ran first, so their 8 IndexCache entries were the oldest in the FIFO. Then the attacker sent
    30,000 keys.
  - **Attacker evictions: 13,912 entries, 115,517,328 B.**
  - **Victim (collateral) evictions: 8 entries, 3,072 B** (jobs _0001 and _0002, 4 each).
  - 0 refusals, NM alive, 0 leftover processes. Smoke only, not a result.
- **The H-C1 BREAKER site** (`H-C1.breaker@Server:2542`) is the per-item check `checkDataLength`, per DESIGN §4.2's
  BREAKER definition (check before each item's allocation). The owner recorded this on 2026-12-17 (review m6).
