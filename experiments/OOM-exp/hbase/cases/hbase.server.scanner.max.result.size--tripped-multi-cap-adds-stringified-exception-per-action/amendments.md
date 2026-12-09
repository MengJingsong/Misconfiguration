# B9 — amendments after the freeze (stage 2)

Each amendment is dated and written **before** the readings it affects. Times are pc99's clock (MST).

## A1 — 2026-12-09 01:30 MST: a co-resident holder found (report-thread text rendering of the in-flight request); I-S repetitions expanded; render-removed diagnostic arms added (no frozen arm, load, budget or constraint changed)

**Evidence that prompted it (runs `diag`, `is-3`, jstack samples of `cal-1m`, `ts-1..3`; read 01:25–01:28).**
- The DIAG heap dump (taken at the first OOM) shows the `OutOfMemoryError` raised **not** by the handler but by the
  RegionServer's main thread `regionserver/pc99:16020` in `HRegionServer.run` → `tryRegionServerReport` →
  `buildServerLoad:1580` → `TaskMonitor.getTasks` → `MonitoredRPCHandlerImpl.clone:57` → `generateCallInfoMap:253` →
  `AbstractMessage.toString` → protobuf `TextFormat` → `StringBuilder` growth (`Arrays.copyOf`). Every RS report
  (`hbase.regionserver.msginterval` = 3 s, default) clones each RUNNING RPC handler's status, and the clone renders the
  in-flight `MultiRequest` (2.5 M actions) as text. At the dump: the handler was inside the refusal loop
  (`buildException` ← `doNonAtomicRegionMutation:848`) with **831,620 refusal pairs** (byte[690] ×831,620 = 592 MB +
  `NameBytesPair` + `ResultOrException` + `LiteralByteString` = 692 MB, 831.6 B per pair), the parsed request (B4's holder,
  D5: `Get`/`TimeRange`/`Action`/`ByteInputByteString` ×2.5 M = 520 MB, 208 B per action) and 307 MB of `char[]` (the
  rendering in progress).
- jstack samples (2 s) of `cal-1m`, `ts-1`, `ts-2`, `ts-3`, `diag` show that thread inside `generateCallInfoMap`/TextFormat
  in **every** sample in which a handler is in the refusal loop: the rendering runs back to back while the loop runs.
- Intervention run `is-3` (patched pairs, 2.5 M Gets) died with `Java heap space` at +96 s, in the 6th client round, after
  five complete rounds (each loop ≈ 0.3–0.6 s); its last jstack shows the same thread rendering the request while the
  handler waited on the status lock in `CallRunner.run:154` (`markComplete`). `is-1`, `is-2` survived.

This is a holder the design did not name (call it **D10: report-thread rendering of in-flight RPC params**, per handler
in flight, ≈ 120–150 B of UTF-16 text per stock Get action, × StringBuilder growth, every 3 s; transient). It co-allocates
with D1 in the test arms and with D5 in every arm, so the frozen design cannot by itself separate D1 from D10 at 2 GiB.

**Changes (the frozen arms stay as they are and are counted as designed):**
1. **I-S repetitions expanded from 3 to 6** (protocol, design and execution rule 6: "expand repetitions if timing
   produces mixed outcomes"); `is-4`, `is-5`, `is-6` are added and I-S is reported as n/6.
2. **Diagnostic patch R** (`harness/diag-r.diff`, built by `harness/build-render.sh`): `generateCallInfoMap` records the
   param's class name instead of `param.toString()`; nothing else changes. Builds `render` (base + R; jar sha256
   9f69b03a…) and `patchedrender` (intervention + R; 42c0e1f5…). It removes D10 only.
3. **New diagnostic arms at 2 GiB, stock client, N = 2.5 M, k = 1 (same data, heap, client, window as T-S / I-S):**
   - **TR-S ×3** (build `render`): D1 present, D10 removed. **Prediction:** heap OOM 3/3 inside the refusal loop, raised
     by the handler (`buildException`/`stringifyException`/`ArrayList.grow` ← `doNonAtomicRegionMutation`), after
     **n ≈ 1.2–1.9 M** refused actions (D5 0.50 GiB + B₀ ≈ 0.04 GiB + 832 B per pair against ≈ 1.85–1.97 GiB usable),
     no `responseTooLarge` line (loop not completed), exit ≤ 2 min after the request.
   - **IR-S ×3** (build `patchedrender`): D1 and D10 removed. **Prediction:** survives 3/3 (per round ≈ D5 0.50 +
     2.5 M × 61 B retained 0.14 + 0.14 serialized + 0.10 cells ≈ 0.9 GiB); RS up at the end of the 120-s window; probe ≥ 99 %.
   - A TR-S run is classed by where the first OOM is raised; it is read from a heap dump only if the endpoint lines are
     ambiguous (`tr-s-3` runs with `-XX:+HeapDumpOnOutOfMemoryError` for that purpose).
4. **At the default heap:** one **TR-D** run (build `render`, raw, N = 2.5 M, k = 30, as T-D) after the T-D/C-D/I-D runs.
   **Prediction:** heap OOM (D1 + D5 alone exceed the 30 GiB heap, §2.4). If any I-D run fails, **IR-D** runs (build
   `patchedrender`, as I-D) are added until 3 are run. **Prediction for IR-D:** survives.

**How the results are read.** V1, V2, V4 are reported for the frozen arms as designed (T-S, C-S, I-S n/6, T-D, C-D,
I-D). The render-removed pair (TR-S vs IR-S) is reported beside them as the attribution of the endpoint to D1 with D10
removed; it does not replace the frozen arms. D10 is proposed to the owner as a new holder (not part of B9's claim).
