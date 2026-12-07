#!/usr/bin/env python3
# Writes the dated stage-4 amendments A1-A9 (2026-12-05, before any reading) into the o58 working case file.
import sys
p = sys.argv[1]
t = open(p, encoding='utf-8').read()
R = '/mydata/jingsong-s4/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit-run1'

def ins_before(anchor, block):
    global t
    i = t.index(anchor)
    assert t.count(anchor) == 1, anchor
    t = t[:i] + block + '\n' + t[i:]

def ins_after_line(anchor, block):
    global t
    assert t.count(anchor) == 1, anchor
    i = t.index(anchor)
    j = t.index('\n', i) + 1
    t = t[:j] + '\n' + block + t[j:]

A1 = """> **A1 (stage 4, 2026-12-05, before any reading; audit finding from the source) — B1 (ii) and section A3 widened.** The finished
> attempt keeps a second full-size copy of the message: `rememberTargetTransitions` stores the triggering event in
> `eventCausingFinalSaving` (`RMAppAttemptImpl.java:199, 1351-1356`), which is never reset, and for an unregistering AM that
> event is the `RMAppAttemptUnregistrationEvent` built from `request.getDiagnostics()` (`DefaultAMSProcessor.java:459-462`; the
> string is the event's `diagnosticMsg`, `RMAppAttemptEvent.java:27, 38`). For an unmanaged AM the same event is also held by
> `AMFinishedAfterFinalSavingTransition` (`:2164-2170`) in `transitionTodo` (`:203, 1353`). **Claim (ii) now reads:** the RM
> heap retained per finished attempt follows the message size `M`, not the key: about `2·M` characters (the builder's
> backing array, capacity ≥ `M`, plus the event's string of `M` characters; `4·M` bytes of `char[]` on JDK 8) at every L, plus,
> when the cap does not bind, the app-level copy in `RMAppImpl.diagnostics` (`RMAppImpl.java:1379-1381`, about `M` more).
> Claim (i) is unchanged. The B2/B3 predictions and readings below are amended to match (A4, A5, A8, A9).
"""

A2 = """> **A2 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node.** Source copy with
> `copy-source.sh %s/src` (not `rsync`). **No `-am install`**: it would overwrite the shared `~/.m2`, which already holds every
> 3.4.2 module. The test runs with `mvn -B test -Dtest=TestDiagLimitProbe` inside the ResourceManager module of the copy
> (`JAVA_HOME` = JDK 8), wall-clock cap 30 min (`timeout 1800`). The test prints `java.version` and the max heap (`DIAG-JVM`).
""" % R

A3 = """> **A3 (stage 4, 2026-12-05, before any reading) — B2b–B2e made decidable.**
> - **(a)** The 1,000 follow-up messages are 1,000 characters each (`'0' + i % 10`). Capacity is read right after the first
>   append (`capFirst`) and at the end (`capEnd`). `T = M + 1,000,000` is the total appended. The control L = 2,097,151 runs
>   in (a) too.
> - **(b)** `M ∈ {0, 512, 1024, 65,536, 1,048,576}` (M = 0 added: it is the baseline record of B2h) for L ∈ {1, 64, 1024} and the
>   control L = 2,097,151, a fresh `MockRM` per (L, M): `MemoryRMStateStore store = new MemoryRMStateStore(); store.init(conf);
>   MockRM rm = new MockRM(conf, store)`. `MockAM` has no `waitForState`: wait with
>   `rm.waitForState(am.getApplicationAttemptId(), RMAppAttemptState.FINISHING)`. The attempt is
>   `rm.getRMContext().getRMApps().get(appId).getCurrentAppAttempt()`.
> - **Extra observable (A1):** reflect on `RMAppAttemptImpl.eventCausingFinalSaving`; print its class and
>   `getDiagnosticMsg().length()` (`evLen`).
> - One surefire JVM for the whole tier (no heap reading here; every case reads lengths and capacities from its own fresh
>   objects). Output lines: `DIAG-A,L,M,T,opLen,strLen,capFirst,capEnd` and
>   `DIAG-B,L,M,liveLen,liveCap,attemptDiagLen,storedLen,storedTail,storedBytes,evClass,evLen`.
"""

A4 = """> **A4 (stage 4, 2026-12-05, before any reading) — B2f as exact values.** `Lc = L·1024`; `d(x)` = number of decimal digits.
> - **(a)** `opLen = min(T, Lc)`; `strLen = opLen` if `T ≤ Lc`, else `opLen + 63 + d(opLen) + d(T)` (the header counts the
>   **total** `T`, not `M`). The filed parenthetical "(for L = 1024, opLen = 1,048,576)" holds only for `M ≥ 48,577` (a
>   wording error, not a reading): at L = 1024, M = 512 and 1024 give `T ≤ Lc`, nothing is cut, `opLen = strLen = T`
>   (1,000,512 and 1,001,024). `capFirst ≥ M` (JDK 8 growth from 16 gives `max(34, M)`); `capEnd ≥ capFirst`. Control:
>   `opLen = strLen = T`.
> - **(b)** `storedLen = M` if `M ≤ Lc` (equality does not cut: the check is `>`), else `Lc + 63 + d(Lc) + d(M)`; exactly:
>
> | L \\ M | 0 | 512 | 1024 | 65,536 | 1,048,576 |
> |---|---|---|---|---|---|
> | 1 | 0 | 512 | 1024 | 1096 | 1098 |
> | 64 | 0 | 512 | 1024 | 65,536 | 65,611 |
> | 1024 | 0 | 512 | 1024 | 65,536 | 1,048,576 |
> | 2,097,151 (control) | 0 | 512 | 1024 | 65,536 | 1,048,576 |
>
> - `attemptDiagLen = storedLen`; `liveLen = min(M, Lc)`; `storedTail` true for every M ≥ 8;
>   `storedBytes − storedBytes(M = 0, same L) − storedLen ∈ [−8, +8]` (protobuf length varint).
> - Claim (ii) (A1), every case with M ≥ 8: `liveCap ≥ M` and `evLen = M`, at every L.
"""

A5 = """> **A5 (stage 4, 2026-12-05, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
> "Cut cases" are the (b) cases with `M > Lc` (L=1: M = 65,536, 1,048,576; L=64: M = 1,048,576).
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | the test errored or a `DIAG-A`/`DIAG-B` line is missing; the control (L = 2,097,151) has `storedLen ≠ M` or `opLen ≠ T` | Invalid — fix and re-run the tier |
> | U1 | any `opLen > Lc`, or in a cut case `storedLen` or `attemptDiagLen > Lc + 80` | Refuted — does not cap (enforcement broken) |
> | U2 | every A4 length is exact (opLen, strLen, storedLen, attemptDiagLen, liveLen, storedTail, storedBytes band) **and** in every cut case `liveCap ≥ M` and `evLen = M` | **Confirmed — caps only on some paths (bypass)** (stored record capped; RM heap follows M) |
> | U3 | A4 lengths exact; in every cut case at least one of `liveCap ≥ M`, `evLen = M` holds, but not both | Confirmed — caps only on some paths (bypass); claim (ii) holds in part (to section D) |
> | U4 | A4 lengths exact; in some cut case `liveCap < M` and `evLen < M` | Confirmed — caps (claim (ii) refuted; to section D) |
> | U5 | anything else | Not confirmed — undetermined |
>
> `caps only on some paths (bypass)` counts as `caps` for the outcome class (README "Outcome class"): the key caps the
> stored attempt record (its declared purpose, `yarn-default.xml:4317-4330`) but not the RM heap the message occupies.
"""

A6 = """> **A6 (stage 4, 2026-12-05, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution is a copy of
> the node's built `hadoop-base` (`cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 %s/hadoop`);
> configuration in `%s/conf` (`cp -r etc/hadoop`), `HADOOP_CONF_DIR`, `HADOOP_LOG_DIR`, `HADOOP_PID_DIR` and all
> data/local/log dirs under the run folder; `JAVA_HOME` = JDK 8 in the run's `hadoop-env.sh`. The RM heap is set with
> `YARN_RESOURCEMANAGER_OPTS="-Xms2g -Xmx2g -XX:+UseSerialGC"` in the run's `yarn-env.sh` and checked with
> `jcmd <pid> VM.flags`. Added: `yarn.nodemanager.vmem-check-enabled=false`. The AM runs on JDK 8 by absolute path
> (`$JAVA_HOME/bin/java`; the node's default `java` is JDK 11); `jmap`/`jcmd` are JDK 8's. Daemons start and stop with
> `yarn --daemon …` only (no SSH to localhost on the nodes).
""" % (R, R)

A7 = """> **A7 (stage 4, 2026-12-05, before any reading) — B3c–B3e made decidable.**
> - **Classpath:** `CP=<run>/am:$(yarn classpath)` (the wildcard form, not `--glob`: Linux limits one argument to 128 KiB and
>   `-cmd` carries CP). `BigDiagAM` is compiled with JDK 8 `javac -cp "$CP"`.
> - **Launch:** `timeout 300 yarn jar $HADOOP_HOME/share/hadoop/yarn/hadoop-yarn-applications-unmanaged-am-launcher-3.4.2.jar
>   -appname <name> -classpath "$CP" -cmd "$JAVA_HOME/bin/java -Xmx512m -cp $CP BigDiagAM <M>"` (no `Client`: the jar's
>   manifest names `UnmanagedAMLauncher` as its main class, `pom.xml:95-101`). Names `diag-L<L>-M<M>` (disk part) and
>   `heap-<arm>-<i>` (heap part). After the launcher exits, the app is looked up by name in REST `/ws/v1/cluster/apps`;
>   `state` must be `FINISHED` and `finalStatus` `SUCCEEDED`.
> - **Readings per disk app:** `S = stat -c %s <run>/rmstore/FSRMStateRoot/RMAppRoot/<appId>/<attemptId>`; `grep -ac TAIL-END`
>   and the header text `showing last <k> chars out of <n>` from the record; the length of the app-level REST `diagnostics`
>   (`/ws/v1/cluster/apps/<appId>`). The attempt REST view has no diagnostics field (`webapp/dao/AppAttemptInfo.java`), so
>   B3d's `appattempts` reading is dropped.
> - **Disk order:** L = 64, 1, 1024, 16384; at each L, M = 0, 32,768, 1,048,576, 8,388,608 (M = 0 is that L's `S0`). Between L
>   values: stop the RM, set L, start it, wait ≤ 120 s for REST `cluster/info` and one RUNNING node.
> - **Heap arms (step 5), in order A (L = 1, M = 1,048,576), B (L = 16384, M = 1,048,576), C (L = 1, M = 1,024):** stop the RM,
>   `rm -rf <run>/rmstore`, set L, start, wait for one RUNNING node, then 30 s; **H0** = JDK 8
>   `jmap -histo:live <pid>` (`[C` bytes, histogram `Total`, instance counts of `RMAppImpl`, `RMAppAttemptImpl`,
>   `BoundedAppender`, `RMAppAttemptUnregistrationEvent`) plus `jcmd GC.heap_info`; 40 apps one after another; all
>   FINISHED; 10 s; **H1** the same. `D = [C(H1) − [C(H0)`.
> - **Step 6:** stop NM and RM; no `ResourceManager`, `NodeManager`, `BigDiagAM` or `UnmanagedAMLauncher` process left.
> - The whole tier runs from one logged script; every wait has a timeout.
"""

A8 = """> **A8 (stage 4, 2026-12-05, before any reading) — B3f as bands.**
> - **Disk:** `ΔS = S(L, M) − S(L, 0)` (same L) within ±32 B of `n + v(n) − 1`, where `n` = `M` if `M ≤ Lc`, else
>   `Lc + 63 + d(Lc) + d(M)`, and `v(n)` the protobuf varint length of `n`:
>
> | L \\ M | 32,768 | 1,048,576 | 8,388,608 |
> |---|---|---|---|
> | 1 | 1097 | 1099 | 1099 |
> | 64 | 32,770 | 65,613 | 65,613 |
> | 1024 | 32,770 | 1,048,578 | 1,048,655 |
> | 16384 (control) | 32,770 | 1,048,578 | 8,388,611 |
>
> - Every record with M ≥ 8 contains `TAIL-END`; the header `showing last Lc chars out of M` is present exactly when `M > Lc`.
>   The REST app `diagnostics` length is in `[n, n + 200]`.
> - **Heap (claim ii as A1):** `D_A` (L = 1, M = 1,048,576) ∈ [126, 210] MB (40 × 2 × 2,097,168 B = 167.8 MB, ±25 %);
>   `D_B / D_A` ∈ [1.3, 1.7] (L = 16384 adds the app-level copy, expected 1.5); `D_C` (M = 1,024) < 5 MB. Live `RMAppImpl` and
>   `RMAppAttemptImpl` counts rise by 40 in every arm.
"""

A9 = """> **A9 (stage 4, 2026-12-05, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | an app not `FINISHED`/`SUCCEEDED`, a record missing, the RM did not start, a heap reading missing, or a live `RMAppImpl` delta ≠ 40 | Invalid — fix and re-run the tier |
> | K1 | positive control failed: L = 16384, M = 8,388,608 outside its A8 band | Invalid — lower M (runbook defect) and re-run the tier |
> | K2 | at L = 1 or 64, `ΔS` for some `M > Lc` exceeds `Lc + 80 + 3 + 32` | Refuted — does not cap |
> | K3 | every A8 disk, content and REST band holds **and** `D_A`, `D_B/D_A`, `D_C` in their A8 bands | **Confirmed — caps only on some paths (bypass)** |
> | K4 | disk bands hold, `D_C` < 5 MB, `D_A` ≥ 30 MB, but `D_A` or `D_B/D_A` outside its band | Confirmed — caps only on some paths (bypass); claim (ii)'s size missed (to section D) |
> | K5 | disk bands hold, `D_A` < 10 MB | Confirmed — caps (claim (ii) refuted; to section D) |
> | K6 | anything else | Not confirmed — undetermined |
"""

# A1 after the B1 paragraph (ends before '### B2. Unit tier')
ins_before('### B2. Unit tier', A1)
ins_after_line('JVM options: the surefire default is fine', A2)
ins_before('**B2f. Predictions.**', A3)
ins_before('**B2g. Readings.**', A4)
ins_before('**B2h. Controls.**', A5)
ins_before('**B3b. Knobs.**', A6)
ins_before('**B3f. Predictions.**', A7)
ins_before('**B3g. Readings.**', A8)
ins_before('**B3h. Controls.**', A9)
open(p, 'w', encoding='utf-8').write(t)
print('ok')
