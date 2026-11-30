#!/usr/bin/env python3
"""Stage-4 audit amendments S4-A1..S4-A10 (2026-11-29, before any reading; A1-A8 first drafted 2026-11-25 before any reading and re-adopted after a fresh check) for order 70.
Usage: amend.py <case-original.md> <case-amended.md>"""
import sys
src, dst = sys.argv[1], sys.argv[2]
t = open(src).read()

def ins_before(anchor, block):
    global t
    assert t.count(anchor) == 1, anchor
    t = t.replace(anchor, block + "\n\n" + anchor)

def ins_after(anchor, block):
    global t
    assert t.count(anchor) == 1, anchor
    t = t.replace(anchor, anchor + "\n\n" + block)

H = "(2026-11-29, stage-4 audit, before any reading)"

A1 = f"""> **S4-A1 {H}. Node and paths (B2a, B3a, B4).** Run node `ms0640` (Utah m400, aarch64, 8 cores, 62 GiB, JDK 11.0.33, Ant 1.10.12). `$S4` = `/mydata/jingsong-cass-s4/o70` (local disk, not `/local/<you>/s4-crl`); `$S4/src` is a `cp -a` of the node's built tree `/mydata/s4/cassandra-base` (cassandra-5.0.9; `src/java`, `test/unit`, `test/conf` and `conf` md5-checked against the repo's `systems/cassandra/source/` at repo commit `20a31663b`: identical except the generated `conf/hotspot_compiler`), not an `rsync` of the shared tree; `ant realclean` is not run (it would discard the verified build), `ant jar build-test` runs incrementally. Byteman is `$S4/src/build/lib/jars/byteman-4.0.20.jar` (B3a's `build/test/lib/jars/` path does not exist). Every yaml path `/local/<you>/s4-crl/run/...` reads `$S4/run/...`. Leftover checks use `ps -u $(id -un) -o pid=,args= | awk` instead of `pgrep -f`. A run stops if `/mydata` has < 3 GiB free. `JVM_EXTRA_OPTS` is passed only to the `bin/cassandra` command."""

A7 = f"""> **S4-A7 {H}. Unit test details (B2c, B2e).** Each test records every observable with `System.out.printf` before any assertion and asserts at the end (a mismatch still leaves all readings in the XML), and always runs its cleanup. In `anchorKeepsCap`, generations 2 and 3 expect `tryAllocate(L) == INSUFFICIENT_ENDPOINT` (not B2c step 2's `SUCCESS`), have no in-generation `tryAllocate(1)` step, and the cleanup is `anchor.release(L)` then `anchor.release()`. In `globalStillBinds`, generation 2 has no `tryAllocate(1)` step and its cleanup releases `L/2`. `reconnectGenerations` runs k = 3 once per L and records after each generation g = 1, 2, 3 (these are B2f's rows k = 1, 2, 3)."""

A2 = f"""> **S4-A2 {H}. When `getCurrentIpUsage().getMax()` is read, and its tolerance (B2f; also B3f).** B2f's `getMax()` column is internally inconsistent as filed (k = 1 "≈ L" but k = 2, 3 "0 / empty", while every generation ends with `release()`). It is read twice per generation: (i) **live**, after step 3 (before `release()`), predicted ≈ L for every g; (ii) **after release**, after step 4, predicted 0 (empty snapshot) for every g. In `anchorKeepsCap` both readings are ≈ L (the anchor stays live). "≈ L" means within [0.8·L, 1.25·L] (the histogram reports bucket bounds that grow by ×1.2); in B3f "`ByIp.Max` ≤ L" means ≤ 1.25·L for the same reason. The other B2f cells are unchanged."""

A3 = f"""> **S4-A3 {H}. Sampling instruments (B3d).** On the m400 each `nodetool`/`jcmd` call starts a JVM (≈ 1–3 s), so five observables at 1 s cannot be sampled serially as written. `RequestsSize` (`Value`), `RequestsSizeByIpDistribution` (`Max`) and `ConnectedNativeClients` (`Value`, standing in for `clientstats`/`Connections` during a run) are read every 0.25 s by one JMX client JVM (`harness/JmxPoll.java`, the same MBeans and attributes as the `sjk mx` commands; it also logs heap used and the `direct` buffer pool, extras not used in any B3f relation). One `nodetool sjk mx` read of `RequestsSize` and of the two limits at baseline cross-checks the poller and the knob values. NMT `Other` committed (`jcmd VM.native_memory summary`) and `GC.heap_info` are sampled by two separate loops as fast as attach allows (≈ 1–2 s). "Wait until no connection from 127.0.0.1" (B3e 4.ii) uses the poller's `ConnectedNativeClients` (= 0, or 1 with the anchor), up to 2 s."""

A4 = f"""> **S4-A4 {H}. When "heap after GC at peak" is taken (B3d, B3f).** B3d takes the one `GC.run` at t ≈ 9.5 s, which is the predicted peak only for k = 3 (for k = 1 the peak is at t ≈ 0–1 s and 9.5 s is ≈ 18 drained messages later). In every run the `GC.run` + `GC.heap_info` pair is taken at **last generation start + 1.5 s** (k = 3: t ≈ 9.5 s, unchanged; k = 1: t ≈ 1.5 s). Baselines (heap after `GC.run`, NMT `Other`) are taken after the schema is created and before generation 1. "NMT `Other` peak − baseline" = the largest NMT sample in the run minus the baseline."""

A5 = f"""> **S4-A5 {H}. Third knob value: the default (B3b, B3e, B3f).** The audit asks for ≥ 3 values including the default; B3 has 32 and 64 MiB only. **Run 7** is added after the six runs: the key `native_transport_max_request_data_in_flight_per_ip` left **unset** (default `maxMemory()/40`), G = 1 GiB, k = 3, no anchor. Its value Ld is read from JMX (`StorageService` `NativeTransportMaxConcurrentRequestsInBytesPerIp`) at baseline (expected 53 687 091 B at `-Xmx2G`, G1). Predictions by B3f's own relations: per-generation admits n = floor(Ld / 1 048 638) (= 51 at the expected Ld); `RequestsSize` peak **≥ 2·Ld**, expected ≈ (3n − 18) msg (≈ 135 MiB); `ByIp.Max` ≤ Ld (S4-A2 tolerance); NMT `Other` and heap after GC track `RequestsSize` (≥ 0.8 × its peak). Run 7 is read with the k = 3 rows of B3g."""

A6 = f"""> **S4-A6 {H}. Missing outcome row (B3g).** Added row: **a k = 3 run without an anchor whose `RequestsSize` peak is > L + 1 msg but < 2·L, while generations 2–3 each admit the full per-generation count** (63 / 31 / n) → the per-IP counter did reset on reconnect (admits show it) but the frozen numeric prediction (≥ 2·L) was missed (drain faster than assumed): **Not confirmed (prediction missed)**; the overshoot is recorded. "Admitted" for a generation = N − (ERROR frames it received); OverloadedException replies arrive at once, so a killed generation's count is complete when it is killed."""

A8 = f"""> **S4-A8 {H}. Procedure details (B3a, B3e).** Ports 17000/19042/17199 and Byteman's default listener port 9091 are checked free before each start and after each stop. Start = `bin/cassandra -p $S4/run/pid` then wait (≤ 300 s) for `nodetool status` `UN` and `nodetool statusbinary` `running`, failing at once if the JVM dies. The Byteman rule is parse-checked once with `org.jboss.byteman.check.TestScript` against the built classes. One driver script per run logs every command; the generation schedule is timed from t0 = gen 1 start (gens at t0, t0+4 s, t0+8 s; kills at +3 s). Drain wait: until the poller's `RequestsSize` = 0, at most 240 s. Stop: `kill` the pid, wait ≤ 90 s, then `kill -9`. The seven runs run in this order: L = 64 MiB {{k = 1, k = 3, anchor, global control}}, L = 32 MiB {{k = 1, k = 3}}, default L k = 3 (run 7). Data directories are emptied between runs; `$S4` keeps only logs at the end."""


A9 = f"""> **S4-A9 {H}. Memory rising but below B3f's 0.8 relation (B3g).** B3g row 1 needs "memory rising with it", which B3f states as NMT `Other` peak − baseline **and** heap after GC at peak − baseline each ≥ 0.8 × the `RequestsSize` peak. A k = 3 run (no anchor) whose accounting overshoot holds (`RequestsSize` peak ≥ 2·L, `ByIp.Max` ≤ L) but where either memory column is below 0.8 × the `RequestsSize` peak while above the same column of the k = 1 run at that L is read with **row 3 (partial)**: the accounting overshoot is shown, the memory part of the prediction is missed; both numbers are recorded. Row 3 as filed (neither column above the k = 1 run) is unchanged."""

A10 = f"""> **S4-A10 {H}. Effect field for each B2g / B3g row (README "Verdict wording").** Fixed before any reading. Claim tested (B1): per-IP in-flight request data is **not** held to L across reconnect generations. Row 1 of B2g / B3g (Confirmed) → Effect `caps only on some paths (bypass)`: the same tier's controls (in-generation `tryAllocate(1)`, `anchorKeepsCap`; k = 1 and anchor runs) show the per-IP cap binding on the normal path, and the reconnect path is a bypass of it, bounded only by the global limit. Row 2 (Refuted) → `caps`. Rows 3–6 (mechanism mis-traced, positive control failed, partial, limit never reset) → `undetermined`. The README's outcome class counts a recorded bypass as `caps`, so a Confirmed file with this negative estimate is classed **false negative** by that rule; that mapping is the README's, not a reading."""

ins_after("- JVM options: the `ant testsome` defaults (test `cassandra.yaml` from `test/conf`).", A1)
ins_before("**B2f. Predictions**", A7)
ins_before("**B2g. Readings.**", A2)
ins_before("**B3e. Procedure**", A3 + "\n\n" + A4)
ins_before("**B3g. Readings.**", A5)
ins_before("**B3h. Controls.**", A6 + "\n\n" + A9 + "\n\n" + A10)
ins_before("**B4. Risks and cleanup.**", A8)
open(dst, "w").write(t)
