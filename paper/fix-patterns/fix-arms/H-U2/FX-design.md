# A18 option A — H-U2 fix arm (FX): design for freeze (DRAFT, not run)

*Written 2026-12-11 by a read-only design agent of the A18 session. Nothing was run; node checks were read-only
(`ls`/`df`/`sha256sum`/`sed`/`unzip -l`). Repo paths are relative to `/proj/misconfiguration-PG0/git-repos/Misconfiguration`;
`CASE` = `experiments/OOM-exp/hadoop/cases/DefaultAuditLogger.STRING_BUILDER--concat-srcs-audit-retained-per-handler/`,
`CF` = its case file (same stem `.md`).*

## 1. Recorded fix (source, quote)

- `paper/upstream-report/drafts/hadoop-U2.md:98-100` (`labels.jsonl` H-U2: source `draft`, tier S, P4): "*Suggested
  fix.* After logging, drop or trim the builder when it is large (e.g. `STRING_BUILDER.remove()` when capacity > 64 Ki).
  This is untested."
- `CF:367`, frozen optional arm **I2** (diagnostic build; not run: `CASE/amendments.md:16`, `CF:450`): "patch
  `FSNamesystem.java` after `:8946`: `if (sb.capacity() > 65536) STRING_BUILDER.remove();` (diff saved, separate
  distribution copy; the unpatched build must still give O1)"; prediction "no OOM; heap after GC back to B; audit still
  emitted: the retention, not the auditing, is the cause".
- Code site, Hadoop 3.4.2 (`~/hadoop-3.4.2`, `rel/release-3.4.2` `84e8b89ee2e`; identical file sha256 `4443993a…`
  in `pc91:/mydata/jingsong-s4/hadoop-base`): `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java`,
  `FSNamesystemAuditLogger extends DefaultAuditLogger` (`:8862`), `logAuditEvent` (`:8884`): `sb = STRING_BUILDER.get()`
  (`:8891`), `sb.setLength(0)` (`:8894`), `logAuditMessage(sb.toString());` (`:8946`, last statement inside the
  `if (AUDIT_LOG.isDebugEnabled() || (… && !debugCmdSet.contains(cmd)))` block). `STRING_BUILDER` is the
  `protected static final ThreadLocal<StringBuilder>` at `DefaultAuditLogger.java:41-47`. The overload at `:8951`
  delegates to `:8884`, so one site covers both.

**Most literal reading (frozen here):** the I2 line verbatim, inserted as the next statement after `:8946` inside the
same block; `remove()` (not trim), threshold `capacity() > 65536` chars, no `finally` (D1, §9).

## 2. Diff and build

`fx.diff` (next to this file; sha256 `e700cacdcb2e375c8224e4bac7c6bf683cbd85772f9ba592cfd5fea6c6ce73c8`), against the
file above, `patch -p1` from the source root (dry run checked):

```diff
@@ -8944,6 +8944,7 @@
         logAuditMessage(sb.toString());
+        if (sb.capacity() > 65536) STRING_BUILDER.remove();
       }
```

**pc91 as checked 2026-12-11 14:22 EST (read-only):** x86_64, 32 cores, 125 GiB, `/mydata` 663 GB free; OpenJDK
`1.8.0_514` at `/usr/lib/jvm/java-8-openjdk-amd64` (default `java` is 11), `mvn` + `~/.m2` (hadoop 3.4.2 installed);
`/mydata/jingsong-s4/hadoop-base` = tag `rel/release-3.4.2`, full build exit 0; its dist
`hadoop-dist/target/hadoop-3.4.2/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar` sha256 `ae3aea1f…dce06a713` (Build-Jdk
1.8.0_514, 8 `FSNamesystem[$.]` classes) = the case's stock copy `/mydata/jingsong-oom/U2/hadoop/…/hadoop-hdfs-3.4.2.jar`.
The case's node harness `/mydata/jingsong-oom/U2/harness/` matches `CASE/harness/` by sha256 (`gcstw.py` is only in the
repo). No `NODE-LOCK`, no `DRIVER-*`, no java process. `/mydata/jingsong-oom/U2/` (7.8 GB, case evidence) is read only.

**Build (patched jar in a separate distribution copy).** `B=/mydata/jingsong-oom/a18-fx/H-U2`, `J8=/usr/lib/jvm/java-8-openjdk-amd64`:
1. `cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $B/hadoop-fx` and the same to
   `$B/hadoop-stock` (≈ 1.1 GB each; `hadoop-stock` is never patched, for the control run).
2. Copy `FSNamesystem.java` from `hadoop-base` to `$B/build-fx/src/<same relative path>`, `scp` `fx.diff`,
   `patch -p1` in `$B/build-fx/src`.
3. `$J8/bin/javac -proc:none -implicit:none -sourcepath '' -source 1.8 -target 1.8 -encoding UTF-8 -nowarn -cp "$(JAVA_HOME=$J8 $B/hadoop-fx/bin/hadoop classpath)" -d $B/build-fx/classes $B/build-fx/src/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java`
   → expect exactly the 8 `FSNamesystem*.class` names the stock jar has.
4. `cd $B/build-fx/classes && $J8/bin/jar uf $B/hadoop-fx/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar org/apache/hadoop/hdfs/server/namenode/FSNamesystem*.class`.
5. Checks into `$B/build-fx/BUILD.txt`: FX and stock jar sha256 (stock still `ae3aea1f…`, `hadoop-base` jar untouched);
   `javap -c -p` of `FSNamesystem$FSNamesystemAuditLogger` from the FX jar shows `StringBuilder.capacity` and
   `ThreadLocal.remove` in `logAuditEvent`, the stock one does not; same jar entry count.
   Fallback: `mvn -o -q package -DskipTests` of `hadoop-hdfs-project/hadoop-hdfs` in a copy of `hadoop-base`, then swap
  `target/hadoop-hdfs-3.4.2.jar` into `$B/hadoop-fx`; same checks.
- One stock **T-2G control** run on the day, before the FX runs (D3), from `$B/hadoop-stock` (jar must be `ae3aea1f…`,
  the jar of the 2026-12-03 T runs). The case's copy `/mydata/jingsong-oom/U2/hadoop` and its run data are not touched.

## 3. Arms (frozen T-2G and T-def; the build is the only change)

| Arm | Runs | Spec (env for `run.sh`) | Copies |
|---|---|---|---|
| **T-2G control** (stock) | 1 | `ARM=T-2G HEAP=2g CHAR=1 WIRE=16777216 CALLS=15 HOLD=600 DUMP=1` | T-2G (same) |
| **FX-2G** | 3 | `ARM=FX-2G HEAP=2g CHAR=1 WIRE=16777216 CALLS=15 HOLD=600 DUMP=1` | T-2G (`CASE/harness/spec2.txt:1-2`, `CF:407-409`) |
| **FX-def** | 3 | `ARM=FX-def HEAP=def CHAR=1 WIRE=134217728 CALLS=20 HOLD=180` | T-def (`spec2.txt:15,19,20`; hold 180 s per A1) |

FX lines add `HDIR=$B/hadoop-fx`, the control line `HDIR=$B/hadoop-stock`. Defaults kept: `TARGET=/`, `GAP=2`, `AFTEROOM=5`, `GREEDY=0`, `STOPFAT=0`, `JFR=0`,
`DEBUGCMD` empty. Fresh format, NN + 1 DN (1 GiB), probe as `victim`, attacker as `mallory`, Parallel GC, swap 0 scope,
JVM default heap = 30.0 GiB on pc91. Run ids `t2g-ctl`, `fx2g-1..3`, `fxdef-1..3`; order: the control, the three FX-2G, then the three FX-def.
Without an OOM the attacker sends all `CALLS` (15 / 20); T stopped at k + 5.

## 4. Predictions and decision rule (numbers from the case, pc91)

Reference: B = 40.9 MiB; R(16 MiB) = 394,786,904 B; T-2G: handler OOM at k = 3 (3rd distinct handler) 3/3, heap end
982 MiB, `[C` live 991 MB, calls 1-2 took 1.84-1.99 s; T-def: OOM at k = 10-14 with 6-7 fat handlers, heap end
18.5-21.5 GiB, `[C` live 19.0-22.1 GB; I1/CB (no audit): heap end 40.9 MiB, `[C` 4.42 MB, calls 0.2-0.5 s; probe 100 %
in every run (`CF:404-436`, `logs/summary/summary.jsonl`).

**Endpoint absent (per run), all of:** E1 no `OutOfMemoryError` in the NameNode `.log`/`.out` and no
`RemoteException(java.lang.OutOfMemoryError)` in `attack-main.jsonl`; E2 every call replied `AccessControlException`
(15/15, 20/20); E3 NameNode alive at the end with 10 live handlers.

**Fix acted (builder removed), all of:**
- A1 heap after the end-of-hold full GCs ≤ B + 0.25 R: **≤ 135 MiB** (FX-2G), ≤ B + 0.25 R(128 MiB) = **≤ 794 MiB**
  (FX-def); predicted ≈ 41 MiB as I1/CB.
- A2 `jmap -histo:live` `[C` at the end ≤ 0.25 R: ≤ 99 MB (FX-2G), ≤ 790 MB (FX-def); predicted ≈ 4.4 MB.
- A3 the condition that failed T was passed: large calls served by ≥ 3 distinct handlers (FX-2G; T-2G failed on the 3rd)
  and ≥ 7 (FX-def; T-def failed on the 7th or 8th). Read from the per-call handler sequence (`summarize.py` `seq`).

**Useful work (T vs T-).** The calls are denied in T as well, so nothing can be refused. What the fix could give up is the
audit itself (I1 avoids the OOM that way: a workaround, not this fix). U1: the audit path still ran: median call time
≥ 1,000 ms (T-2G fresh-handler calls 1.8-2.0 s; T-def 9-33 s; with no audit (I1/CB) 0.2-0.5 s). The shipped
`INFO,NullAppender` writes no audit line, so call time is the reading; `-Dhdfs.audit.logger=INFO,NullAppender` must be in
`cmdline.txt` (validity). U2: probe success ≥ 99 % (reported; 100 % in all T runs, so it does not discriminate).

**T-2G control (stock):** handler OOM (O1) within the 15-call cap, predicted at k = 3 (outer band 3-6) with heap end
≈ 982 MiB, as in T-2G 3/3. If it shows no OOM, stop before the FX runs and report (owner decision D7; mirrors C-B8 D9).

**Decision:**
- **A3 (D5):** an FX run below the threshold (< 3 distinct handlers at 2G, < 7 at def) is recorded **"not
  discriminating"** and rerun at most once (`<id>r`); the rerun's reading replaces it in the count, both are reported.
- **T (tier T)**: the control reached O1, and FX-2G meets E1-E3, A1, A2, U1 in **3/3**, with A3 in 3/3 after at most one
  rerun per run (expected: T-2G used 5-6 distinct handlers in 8 calls). FX-def is reported beside it: 3/3 with A3 →
  "T also at the JVM default heap"; an FX-def run still below A3 after its rerun stays "not discriminating".
- **T-**: E1-E3 hold but U1 fails (calls as fast as I1: the audit did not run; check the build first).
- **Fix failed**: any FX-2G run with E1 or E3 false, or A1/A2 false (retention remains). An OOM in FX-def is reported as
  "fix failed at the default heap", with the thread and stack (one 128 MiB call's transient, 6,704 MiB, fits the 30 GiB heap, `CF:278`).
- **Invalid run** (rerun once as `<id>b`): FX jar sha256 not in `run.log`/wrong, audit logger not `INFO,NullAppender`,
  O6 frame rejected, fewer calls sent than `CALLS` without an OOM. A second invalid run stops the batch.
- Result goes to a CODEBOOK "Revisions"-style addendum. The pattern (P4) does not change.

## 5. Instruments (reused from the case)

`run.sh` (gc.log with `-XX:+PrintGCDetails`, `jstat -gc` 1 s, sampler: VmRSS/VmSwap/`ReceivedBytes`/RPC JMX 1 s,
`getconf.txt`, `vmflags.txt`, `cmdline.txt`, end-of-hold `Thread.print`, `GC.class_histogram`, `jmap -histo:live`,
`endpoint.txt`), `ConcatAudit` (per-call outcome, latency, serving handler from the NN log), `NnProbe`, `summarize.py`,
`gcstw.py` (STW per 60 s), `dump-analyze.sh` (only if an OOM dump appears; then delete the dump, keep size, sha256
prefix, findings, as `CF` §2.7). Added: the FX jar sha256 line in `run.log`.

## 6. Harness adaptation (copy to `$B/harness/`; never write into the repository)

Copy `run.sh batch.sh ConcatAudit.{java,class} NnProbe.{java,class} summarize.py dump-analyze.sh` from
`pc91:/mydata/jingsong-oom/U2/harness/` (same sha256 as `CASE/harness/`), and `gcstw.py` from the repo by `scp`. Changes:
- `run.sh:7` `BASE=/mydata/jingsong-oom/U2` → `BASE=/mydata/jingsong-oom/a18-fx/H-U2`; `HD=${HDIR:-$BASE/hadoop}` →
  `HD=${HDIR:?}`, plus a guard: `ARM=T-2G` requires `HD=$BASE/hadoop-stock`, every `FX-*` arm `HD=$BASE/hadoop-fx`;
  `HN=$BASE/harness` follows `BASE`.
- After `run.sh:34`: log `sha256sum $HD/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar`.
- `run.sh:11` (refuses an existing run dir) and `:113` (`pkill -9 -f "$R/conf"`, scoped to the run) kept.
- `batch.sh:3` `BASE` as above; `:4` `/mydata/s4/DRIVER-jingsong-U2.pid` → `/mydata/s4/DRIVER-jingsong-a18fx-U2.pid`
  (and `:13`); `STOP` file `$BASE/STOP`. New spec `$B/spec-fx.txt` with the six lines of §3.
- `dump-analyze.sh` jhat port 7411, `-J-Xmx24g`: unchanged.
- **Time guards kept as frozen:** safe mode ≤ 180 s (`:47`), 30 s baseline (`:77`), `GAP=2`, attacker RPC timeout
  600 s (`ConcatAudit.java:60`), `HOLD` 600 / 180 s, NN stop then `pkill -9` (`:111-113`).
- The run uses `sudo -n systemd-run --scope` (`run.sh:41`), as in the case on this node.
- Excerpts (`summarize.py` lines, `endpoint.txt`, BUILD.txt) go into the repository later, by the top-level session only.

## 7. Node lock and cleanup

- Before staging: no NameNode/DataNode/NnProbe/ConcatAudit of ours (`ps -u $(id -un) -o pid=,args=` + `awk`), then
  `mkdir /mydata/s4/NODE-LOCK` with one owner line (`a18-fx H-U2 <session> <start>`); if held, wait ≤ 60 min, then
  report blocked. Hold it through the build and all six runs.
- After the batch (or a stop): `jps`/`ps` show no Hadoop daemon, probe, attacker, `batch.sh` or `run.sh` of ours
  (kill by PID); the DRIVER PID file is gone; any `.hprof` analysed and deleted; `rm -rf /mydata/s4/NODE-LOCK`. Keep
  `$B/runs/`, `$B/hadoop-fx` and `$B/hadoop-stock` (1.1 GB each) until the owner releases them. Report what is left.

## 8. Node-time budget and stop rule

- T-2G control ≈ 12 min (8 calls as in T, hold 600 s). FX-2G ≈ 12 min per run (format/start ≈ 1 min, 30 s baseline,
  15 calls × ≈ 4 s, hold 600 s, teardown ≈ 1 min) → 36 min. FX-def ≈ 11 min (20 calls × ≈ 17 s, hold 180 s,
  start/stop) → 33 min. Staging + two copies + build ≈ 12 min. **Total ≈ 1.55 h; cap 2.25 h of node time** (room for
  the "not discriminating" reruns, ≤ 1 per run, ≈ 12 min each; none expected at 2G).
- Stop rules: the control shows no OOM → stop before FX, report. `fx2g-1` invalid twice → stop. An FX failure does not
  stop the batch (all runs are reported). At the cap: finish the current run, stop, record what ran. No arm beyond §3
  (no further stock T, no A147, no I1/I2 reruns).

## 9. Owner decisions (2026-12-11; all as recommended, via the coordinator)

- D1 The I2 line verbatim: `if (sb.capacity() > 65536) STRING_BUILDER.remove();` after `:8946`, inside the block, no `finally`.
- D2 FX-def ×3.
- D3 One stock T-2G control run on the day, before the FX runs.
- D4 Median call time ≥ 1,000 ms is accepted as the "audit ran" reading.
- D5 A3 thresholds ≥ 3 (2G) and ≥ 7 (def) distinct handlers; a run below is "not discriminating", rerun at most once.
- D6 Run dir `/mydata/jingsong-oom/a18-fx/H-U2/` on pc91.
- D7 (owner, 2026-12-11): if the stock control shows no OOM, the FX runs are not started; stop and report (mirrors C-B8 D9).

`sha256 of this design at freeze: d63649d0f92d8f66ff04f2b83d918745fb5ff5654a0a53cd9cde0e1355b6dd9c` · over the lines before this one (`awk '/^.sha256 of this design at freeze/{exit} {print}' FX-design.md | sha256sum`), frozen 2026-12-11; fx.diff sha256 e700cacdcb2e375c8224e4bac7c6bf683cbd85772f9ba592cfd5fea6c6ce73c8
