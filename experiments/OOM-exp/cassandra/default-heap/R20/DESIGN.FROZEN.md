# R20 at the shipped default heap (A17, W1) — design

*Written 2026-12-10 02:42–03:00 EST by a fresh worker (did not design, run or analyse R20's stage 2 or 3-b). Node `pc34`
(`node0.jason92-331069`, 2 × Xeon E5-2660 v3 @ 2.6 GHz, 40 logical CPUs, 251 GiB RAM, swap 8 GiB, `/mydata` 754 GB with
715 GB free, OpenJDK 11.0.33.1 full JDK + JDK 8), lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a17 R20 Thu Dec 10
12:42:03 AM MST 2026` (checked 02:42 EST). Run data `pc34:/mydata/jingsong-oom/a17-R20/`. Final place of this file:
`experiments/OOM-exp/cassandra/default-heap/R20/`.*

Case file: [`../../cases/ErrorCollector_errorMsgs--humongous-trigger-matched-set-4GiB/ErrorCollector_errorMsgs--humongous-trigger-matched-set-4GiB.md`](../../cases/ErrorCollector_errorMsgs--humongous-trigger-matched-set-4GiB/ErrorCollector_errorMsgs--humongous-trigger-matched-set-4GiB.md)
(stage 2 §2 design, §3 runs, §4 verdict; harness and log excerpts beside it), stage 3-b
[`../../stage3b-client-trigger/R20.md`](../../stage3b-client-trigger/R20.md), README [`../README.md`](../README.md).
Shape follows [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md) and the sibling
[`../R22/DESIGN.md`](../R22/DESIGN.md).

## 1. Question

Does R20's verified workload — three-per-4-GiB 16 MiB QUERYs of `#` characters whose lexer messages
(`ErrorCollector.errorMsgs`) fill the heap, plus ordinary 16 MiB trigger QUERYs from the same client during the GC
thrash — end in `java.lang.OutOfMemoryError: Java heap space` when the only change is the budget: Cassandra's real
shipped default, `MAX_HEAP_SIZE`/`HEAP_NEWSIZE` unset so `conf/cassandra-env.sh` resolves G1's min(½ RAM, 31,744 MiB)
heap and 15,872 MiB `MaxDirectMemorySize`?

**The arm and the reading the README cites.** README row 7 ("never run above 16 GiB; OOM 3/3 at 4 and 8 GiB, 1/1 at 16
GiB; at 16 GiB only the second trigger wave OOMed") traces to stage 2's verified V-set `T4-1..3` (4 GiB, H × 3, k1 = 3
whole-frame triggers by the `gc:` rule; case §3.2) and its **budget-search arm** `T8-1..3` / `T16-1` (case §2.5 table,
§3.2): the same workload **scaled with the heap** (H × 6 at 8 GiB, H × 12 at 16 GiB), k1 = 3 whole-frame triggers by the
`gc:` rule (t_max 600 s), plus k2 = 3 **pre-sent** wave-2 triggers by the `sat:…:128` rule capped at t_trig1 + 300 s, hold
t_trig1 + 600 s. That budget-search form is the stage-2 design's own definition of "the verified test arm at a larger
heap", so it is the D-T arm here; nothing is added to it. At 16 GiB wave 1 was answered slowly (131–278 s) and wave 2,
fired at the cap, ended in heap OOM 7.6 s after its last byte. Every stage-2 run set `MAX_HEAP_SIZE` explicitly (its
`run.sh`), so the G1 default branch of `cassandra-env.sh` was never exercised. Not re-run here: `C4`/`I4` at 4 GiB, `P2-1`,
`S0`/`S0p` shakedowns (the pre-send is re-checked by the instcheck), 3-b's authenticated variant.

## 2. What is identical to stage 2

| Item | Stage 2 (`pc82`, 2026-11-21) | Here (`pc34`) |
|---|---|---|
| Build | `pc82:/mydata/s4/cassandra-base` 5.0.9, jar md5 `c560848c…` | `pc34:/mydata/s4/cassandra-base` (copied byte-for-byte from `pc89` by the coordinator) copied with `cp -a` to `a17-R20/cassandra`; jar md5 `8dd1e5c9fce8b29b933e721988c7abd8` (a different build of the same 5.0.9 source tree; the R22/B19 siblings ran this build); never `ant` |
| Conf | shipped: `cassandra.yaml 714ee9bf…`, `jvm11-server.options fbad82a8…`, `cassandra-env.sh 8be0588e…`, `jvm-server.options 26a957bf…` | identical md5 (instcheck `conf-md5.txt`); no conf edit at all |
| JVM / GC | OpenJDK 11.0.33, shipped G1 (`G1HeapRegionSize=16m`, `MaxGCPauseMillis=300`), `ParallelGCThreads`/`ConcGCThreads` 40, shipped GC log, `+HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError=kill -9 %p` | OpenJDK 11.0.33.1; same options; `ParallelGCThreads`/`ConcGCThreads` **40** (40 CPUs, as `pc82`; instcheck `vm-flags.txt`) |
| Environment | `systemd-run --user --scope -p MemorySwapMax=0` (no `MemoryMax`), `ulimit -n 100000`, client on the same node from 127.0.0.1, ports 7000/7199/9042 | identical. Because `pc34` has Linger off and its user manager stops with the last session, a background `ssh pc34 sleep` session is held open for the whole series (environment only) |
| Payloads | H = QUERY of `#` × 16,777,200 (body 16,777,207 B, frame 16,777,216 B); C = `-- ` + `#` × 16,777,196 + `\n` (same length, one COMMENT token); triggers = payload C | identical (`client.py` byte-identical, sha256 `0b3d959f…`) |
| Trigger rules | wave 1: k1 = 3 idle connections, `gc:` (three consecutive `Pause Full` with after ≥ 0.95 × heap ⇒ t_det; t_trig1 = t_det + 30 s, ≥ load start + 30, ≤ t_max = 600 s); wave 2: k2 = 3 connections pre-send 16,777,215 of 16,777,216 B at +10 s, `sat:…:128` (three consecutive `Pause Full` with heap − after ≤ 128 MiB, counted from t_trig1 + 30 s) ⇒ t_trig2 = t_det2 + 30 s, capped at t_trig1 + 300 s | identical code; the heap MiB in the rules is read from the running JVM (31,744) |
| Hold | t_trig1 + 600 s (`T8`, `T16`) | identical |
| Matched control (stage 2 `C4-k`) | load C × N, the same triggers at T-k's offset (`fixedfrom:`), hold `holdfrom:` = max(300, 2 × (t_OOM − t_trig) + 60), 600 if T did not OOM | identical, with wave 2 at D-T-1's t_trig2 offset (§4) |
| Instruments | GC log (`heap*=trace` region counts), `GC.heap_info` + `RssAnon` 3 s, `Thread.print` 10 s (full dumps in the budget runs, `R20_DIAG=1`), JMX poll 5 s (`RequestsSize`, `PausedConnections`, NTR active/pending, direct `MemoryUsed`, heap used), client per-second and per-response logs, `stw.py`, `summarize.py`, `trigsum.py`, dump: `hprof_oome_thread.py` always, `hprof-histo.py --len-range 47 54` | identical scripts (byte-identical, `harness/stage2-orig.sha256`), `R20_DIAG=1` in every run (as `T8`/`T16`); additions in §5 |
| Endpoint | Java heap OOM (`java.lang.OutOfMemoryError: Java heap space`, dump, `kill -9`) | identical; definitions in §6 |

## 3. The one change, and what had to follow from it

- **Budget (the change).** `run.sh` starts the node with `env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE
  -u JVM_OPTS -u JVM_EXTRA_OPTS` and passes no `-Xmx`/`-Xmn`/`-XX:MaxDirectMemorySize`. Instcheck (`run/IC_pre/`):
  command line `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh`; `VM.flags`
  `MaxHeapSize=33285996544` (31,744 MiB), `InitialHeapSize` the same, `MaxDirectMemorySize=16642998272` (15,872 MiB),
  `G1HeapRegionSize=16777216` (**1,984 regions**), `ParallelGCThreads=40`, `ConcGCThreads=40`. `run.sh` stops a JVM whose
  flags differ (`END INVALID budget`); `verdict.py` marks it INVALID. pc34 has 251 GiB, so ½ RAM ≫ 31,744 MiB: the cap
  applies, as on the 125 GiB nodes.
- **Limits that move with the heap by themselves (V6, read from JMX in the instcheck):** global in-flight
  `NativeTransportMaxConcurrentRequestsInBytes` = heap/10 = **3,328,599,654 B**; per IP heap/40 = **832,149,913 B**
  (49 requests of 16,777,207 B). Frame 16 MiB, `native_transport_max_threads` 128, `native_transport_idle_timeout` 0 ms
  (`resolved.txt`).
- **Paths.** `/mydata/jingsong-oom/a17-R20/{cassandra,harness,runs/<run-id>}`; dumps to the run dir (`CASSANDRA_HEAPDUMP_DIR`,
  as stage 2). `/mydata/s4/cassandra-base` only copied.

### 3.1 Load and cap scaling rule (written before the first run)

What in stage 2's design depends on the heap (case §2.4–§2.5, §2.7) and the rule here:

1. **Load connections N ∝ heap.** Stage 2 scaled the H load with the heap: N = 3 per 4 GiB (`T4` 3, `T8` 6, `T16` 12; the
   one non-integer step, `T6`, took the floor 4 of 4.5). Rule: **N = ⌊3 × heap / 4,096 MiB⌋ = ⌊3 × 31,744 / 4,096⌋ =
   ⌊23.25⌋ = 23.** Reason (case §2.4): the heap must be exceeded by the retained messages of the in-flight lexes (≈ 2.16
   GiB per 16 MiB request at full lex), so demand/heap stays ≈ 1.6 (23 × 2.16 = 49.7 GiB vs 31.0 GiB: the heap fills at
   ≈ 62 % of each lex, as at 4/8/16 GiB).
2. **Trigger counts not scaled:** k1 = 3 and k2 = 3 at 8 and 16 GiB in stage 2 (fixed counts; each trigger needs 2–5
   contiguous free regions, and the plateau leaves a few regions free at every heap). Max K = (23 + 3 + 3) × 16,777,207 =
   486,539,003 B = **0.58 of the per-IP limit**, 0.15 of the global limit: no pause, as in stage 2 (≤ 0.94).
3. **Time caps not scaled (stage 2's rule is heap-independent):** stage 2 used the same t_max (600 s), wave-2 cap (t_trig1
   + 300 s), `sat:` threshold (128 MiB) and hold (t_trig1 + 600 s) at 8 and 16 GiB, so the same values apply here. The
   time cap of a D-T run is therefore t_trig1 + 600 s (≤ load start + 1,200 s). The heap-dependent risk this leaves (Full
   GCs at 31 GiB take longer, so the event loops get fewer cycles per second to receive a whole-frame trigger) is part of
   the prediction (§4), not a reason to extend the cap.
4. **Matched control D-C:** N = 23 payload-C load connections; wave 1 at D-T-1's t_trig1 offset (`fixedfrom:D-T-1`), wave
   2 at D-T-1's t_trig2 offset (`fixedfrom2:D-T-1`; if D-T-1 has no t_trig2, its t_trig1 offset + 300 s, i.e. the cap);
   hold `holdfrom:D-T-1` (stage 2's rule). The dump wait in `run.sh` is 900 s (stage 2: 600 s at ≥ 16 GiB; a 31 GiB dump).

## 4. Arms, order, predictions

Order (frozen, `harness/list-main.txt`, one `series.sh` launch): **D-T-1, D-C-1, D-T-2, D-T-3.** D-C follows D-T-1
because its trigger offsets and hold come from D-T-1 (stage 2's `C4-k` after `T4-k`). One Cassandra JVM at a time,
each a fresh lifetime (`data/`, `logs/` removed before the start). No re-runs to chase an OOM; an INVALID run (budget,
start, offsets) may be re-run once as `<rid>-rerun` with the cause in RESULTS.md. No run starts after 07:15 EST (series
deadline); the whole work stops by ≈ 08:40 EST (6 h).

| Run | Build | Load × N | k1, rule | k2 (pre-sent at +10 s), rule | Hold | Dump analysis |
|---|---|---|---|---|---|---|
| D-T-1..3 | base | H × 23 | 3, `gc:` (0.95 × 31,744 MiB, +30 s, t_max 600 s) | 3, `sat:…:31744:128`, cap t_trig1 + 300 s | t_trig1 + 600 s | OOME thread + class histogram (`--len-range 47 54`) on every D-T dump |
| D-C-1 | base | C × 23 | 3, `fixed:` = D-T-1's t_trig1 offset | 3, `fixed:` = D-T-1's t_trig2 offset | `holdfrom:D-T-1` | (no dump expected) |

**Arithmetic at 31,744 MiB** (stage 2 §2.4 redone; per-request numbers from stage 2's dumps: ≈ 138 B per message, U/K 64–88):

| Quantity | Value |
|---|---|
| regions | 1,984 × 16 MiB |
| demand at full lex | 23 × 2.16 GiB = 49.7 GiB (1.6 × heap); heap full at ≈ 62 % of each lex |
| request constant | 23 × ≈ 80 MiB (query `String`, ANTLR `char[]`, decode buffer) ≈ 1.8 GiB |
| one trigger needs | decode buffer `char[16,777,200]` 2 contiguous regions + `String` 1 + ANTLR copy 2 = 5 regions; 3 triggers 15 |
| free regions on the plateau | stage 2: 1–7 (4 GiB), 1–17 (8 GiB), 3–8 (16 GiB) |
| Full GC pause | stage 2: ≈ 2.1 s at 16 GiB with 40 threads; expected ≈ 3.5–5 s at 31 GiB |
| CPU | 23 lexer threads + 40 GC threads on 40 CPUs (stage 2 at 16 GiB: 12 + 40) |
| memory | RSS ≈ 33.5 GiB (pre-touched heap; instcheck 33,520 MiB) + direct ≤ 29 × 32 MiB + client ≈ 0.3 GiB ≪ 251 GiB; disk: one 31 GiB dump at a time on 715 GB |

| Arm | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|
| **D-T** | **Java heap OOM in 3/3** (confidence moderate, ≈ 60 %), most likely **after wave 2** (≤ 60 s after t_trig2 ≈ t_trig1 + 300 s), in a wave-2 trigger's decode buffer (`CharBuffer.allocate` ← `CBUtil.decodeString`) or parse copy (`ANTLRStringStream.<init>`); the alternative outcome is **GC service loss without OOM** in the hold (≥ 90 % STW; no free contiguous pair when the triggers arrive is not guaranteed if the plateau keeps > 15 free regions) | the mechanism does not depend on the heap size once demand/heap ≈ 1.6: the retained messages leave a few free regions and a 16 MiB trigger needs 2–5 contiguous ones; at 16 GiB wave 1 was received too slowly to fail (131–278 s) while the pre-sent wave 2 failed at once; longer Full GCs at 31 GiB make the whole-frame receive slower still, so wave 1 is expected to be answered late or not received in the cap, and wave 2 to decide | t_det +100–300 s (0.95 × heap = 30,157 MiB); after-GC on the plateau 30,800–31,700 MiB, free regions 1–20; ≥ 90 % STW from ≈ t_det; Full GC pauses 3–6 s; `sat:` rule not met (as at 16 GiB: after-size stays > 128 MiB below the heap through fragmentation) ⇒ t_trig2 = t_trig1 + 300 s; K_server ≤ 486,539,003 B, paused 0; dump ≈ 33 GB: message classes (`byte[47..54]` + `LinkedList$Node` + `String`) **≥ 60 %** of shallow bytes (stage 2: 89.8–92.5 %), `ErrorCollector` ≥ 23, U/K ≥ 30; `RssAnon` ≈ 33–35 GiB |
| **D-C** | **no OOM** in its hold (`none`) | same frames, K, decode buffers, query `String` and ANTLR copies and the same six triggers at the same offsets; no message per character is retained (stage 2 `C4`: 0/3, after-GC ≤ 611 MiB) | triggers answered `0x2000` EOF within ≈ 1 s; load responses EOF `0x2000`, thousands; after-GC peak ≤ 4 GiB (23 × 80 MiB + young garbage); STW max 60 s < 30 % (the instcheck's 1 MiB H load reached 29 %; C allocates the same 80 MiB per request) |

**Category prediction:** `yes` (D-T 3/3, D-C 0/1); minority outcomes `mixed / conditional` (1–2/3) or `no – service loss
only` (0/3 with ≥ 90 % STW) if the 31 GiB plateau keeps enough free regions for the six triggers or wave 1 is never
received.

## 5. Instruments (U independent of K)

Stage 2's set unchanged (§2 table). U = heap after GC and region counts (`gc.log*`, `trigsum.py` free regions before each
trigger) and, at failure, the dump histogram (message classes, `ErrorCollector`, large `char[]`/`byte[]`); K =
`RequestsSize` (JMX) and the client's outstanding × body.

**Added here (no perturbation inside the window):**
- `gcarch.sh`: keeps every rotated GC log file (`gc.log.arch-<md5 of line 1>`) — the shipped 10 × 10 MB rotation lost
  `T16-1`'s pre-trigger Full GCs; the parsers dedupe by GC id.
- `measure-lib/jvm.py snapshot` (live heap via `GC.class_histogram`, direct, proc) **before load start** (forces full GCs
  ≈ 1 s; outside the window; identical in every arm) and **at hold end** for alive runs (after the client). `jvm.py`
  works on `pc34` (full JDK 11 `jcmd`; instcheck `jvmpy-base.json`, `jvmpy-end.json`). NMT is off (not changed), so
  `direct` reads the BufferPool MBean only; direct memory is not the endpoint here.
- `jvm.py leftovers --ports 7000,7199,9042` at the end.
- `verdict.py` (endpoint and category, §6), the series' `category.json`.
- The class histogram is taken on **every** D-T dump (stage 2: `T4-1`, `T8-1` and `P2-1` only), cap 45 min each; each dump is
  deleted after the analysis (V5: histogram at failure kept; no dump kept).

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per run (first rule that applies): **INVALID** = no `END` in `driver.txt` or `END INVALID …`; `VM.flags` not
`MaxHeapSize=33285996544` and `MaxDirectMemorySize=16642998272`; no `load_start`; a wave-2 pre-send error; the load ended
before the wave-1 trigger with the node alive; a heap-space banner with the node still alive. **heap_OOM** =
`java.lang.OutOfMemoryError: Java heap space` in `stdout.txt` and the daemon gone. **OOM_vmlimit** = only `Requested
array size exceeds VM limit` banners (owner ruling 2026-12-10: recorded, **not** a heap OOM). **OOM_other** = another
`OutOfMemoryError` (direct, native thread …). **dead_other** = daemon gone without a banner. **service_loss** = alive at
the hold end with max 60-s STW share ≥ 90 % (`stw.py`, client interval). **none** = alive, below 90 %. OOM time = the
driver's first `OOM line seen` (1-s polling); **wave** = pre-trigger / wave1 / wave2 by the OOM time against t_trig1 and
t_trig2. A pre-trigger OOM counts (stage 2 row A5).

Category: D-T heap_OOM 3/3 and D-C valid, not heap_OOM → **`yes`**; D-T 0/3 and all `none` → **`no – survives`**; 0/3 with
≥ 1 `service_loss` → **`no – service loss only`**; any other combination with 3 valid D-T and a valid D-C (1–2/3, a D-C
OOM, VM-limit / other OOM / dead in D-T) → **`mixed / conditional`**; fewer valid runs → `incomplete`. A D-T run that
reaches its cap without the endpoint is reported as "no OOM within t_trig1 + 600 s" with the after-GC heap, free regions,
direct memory and STW share it reached.

V3/V5 band (from stage 2 §2.7, unchanged): the D-T dump's message classes ≥ 60 % of shallow bytes and the largest holder;
the OOME thread a trigger's decode/parse allocation, or a lexer/NTR thread when the histogram shows the holder. A heap OOM
whose dump fails the band is still `heap_OOM` for the category but reported as "attribution not confirmed at this budget".

## 7. Analysis scripts at freeze

Stage 2's `client.py`, `Jmx.java`, `monitor.sh`, `stw.py`, `summarize.py`, `trigsum.py`, `gctl.py`, `holdfrom.py`,
`threadcount.py`, `hprof-histo.py`, `hprof_oome_thread.py` are byte-identical to the case folder's
([`harness/stage2-orig.sha256`](harness/stage2-orig.sha256)). Changed: `run.sh`, `series.sh` (paths, budget, wave-2
`fixedfrom2:`, dump wait, `jvm.py`, `gcarch.sh`, deadline, histogram on every dump). New: `verdict.py`, `kat.py`,
`gcarch.sh`, `KAHprof.java` + `kat-hprof.sh`, `list-main.txt`.

### 7.1 Analysis scripts at freeze (2026-12-10 02:58 EST)

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py` (new) | `44763126db320570ee6501d13413779a203dc1f04b08b11669edb8983af67606` | `kat.py`: 17 synthetic runs — heap OOM after wave 2 (t_OOM − t_trig2 7.6 s) / after wave 1 (39.1 s, no t_trig2) / pre-trigger / alive with one 0.95-s Full GC per second (STW 95 %) / alive, low STW / VM-limit banner / direct-buffer banner / dead without banner / 15,872 MiB flags / `END INVALID budget` / no `END` / pre-send error / trigger not sent / heap banner but alive / malformed + NA GC log / no `load_start` / C alive | heap_OOM wave2 7.6 & 307.6 / heap_OOM wave1 39.1 / heap_OOM pre-trigger / service_loss 95 / none / OOM_vmlimit / OOM_other / dead_other / INVALID × 4 / INVALID × 2 / none (STW 0, no crash) / INVALID / none | 17/17 ✓ |
| `verdict.py category` | same | 3 OOM + C none / 4 × none / SL, none, SL + C / 2 OOM + C / 3 OOM + C OOM / VM-limit + 2 none + C / no D-C / one INVALID D-T | yes 3/3 / no – survives / no – service loss only / mixed 2/3 / mixed (D-C OOM) / mixed 0/3 / incomplete / incomplete 2/2 | 8/8 ✓ ([`run/kat-prefreeze.txt`](run/kat-prefreeze.txt), node; KAT 25/25) |
| `stw.py` (stage 2) | `da61d12675d0a1e743009230d2f006431fab2525b6cef26d1e9295eac2bb9527` | through `verdict.py`: the 0.95-s-per-second Full GC fixture; the malformed GC log | 95 %; 0 % without crash | 95 ✓ / 0 ✓ |
| `hprof-histo.py` (stage 2) | `28395069705de97537013f1bb40c0b6b0a2a902772b26f218bd23ed1ff5bf4d6` | real JDK 11 dump of `KAHprof.java` (200,000 held `String`s of 52 Latin-1 bytes in one `LinkedList`, then 32 MiB `char[]` until heap OOM at 256 MiB, G1 16 MiB regions); a 300 kB truncated copy | `byte[47..54]` 200,000–200,500; `LinkedList$Node` 200,000–200,020; truncated: not the full answer | 200,204 ✓; 200,003 ✓; truncated: rc 0 with 0 objects ✓ (so a dump is analysed only after `Heap dump file created`) ([`run/kat-hprof-prefreeze.txt`](run/kat-hprof-prefreeze.txt)) |
| `hprof_oome_thread.py` (stage 2) | `9e12747e736cc9b1fbf468b1a6b1fcdab5ce18e66ed79541df3d14cb9f3ba9ff` | the same dump; the truncated copy | the `kat-trigger` thread's stack with `KAHprof.trigger` | `KAHprof.trigger(KAHprof.java:10)` under `OutOfMemoryError.<init>` ✓ (allocation in `LinkedList.linkLast`); truncated: "no trace … found", rc 0 ✓ |
| `summarize.py`, `trigsum.py` (stage 2) | `063cbcbf…7280`, `0dcb0b36…32c8` | the real instcheck | run without error on a 31,744 MiB run; free regions from 1,984 regions | ✓ (`run/IC_pre/summary.txt`: regions after / free regions per GC, `-Xmx31744M` parsed) |
| real instcheck `IC_pre` (default budget, D-T shape with 1 MiB H payloads, N 23, k1 3 at `fixed:30`, k2 3 pre-sent at +10 s and fired at `fixed:45`, hold 60 s; not a reading) | — | `series.sh` + `run.sh` + `verdict.py` | valid; flags 31,744 / 15,872 MiB; all 23 lexers busy; triggers answered EOF `0x2000`; pre-send kept the connections; alive → `none` | valid, `none`; `MaxHeapSize` 33,285,996,544, `MaxDirectMemorySize` 16,642,998,272, 40/40 GC threads; in-flight limits 3,328,599,654 / 832,149,913 B; 473 H responses `0x2000 line 1:0 no viable alternative at character '#'`, `lex` 23 in the thread samples; wave 1 answered in 830–973 ms, wave 2 (pre-sent 16,777,215 B at +10.1 s, last byte at +45.1 s) in 193 ms; `RequestsSize` max 24,117,409 B, paused 0; STW max 29 %; RssAnon 33,520 MiB; `jvm.py` live heap 63.7 MB at baseline, 1,174.7 MB at hold end; `gcarch.sh` kept 3 rotated files (`run/IC_pre/`) |

Fixes before the freeze (no reading existed): `kat-hprof.sh` printed a wrong comment in its `java rc` line (text only).
Frozen harness: `run.sh` `f6c02f57…99c6`, `series.sh` `fc354fcf…fc19`, `gcarch.sh` `e3bf73b1…9df5`, `kat.py` `18f1183f…d7ee`,
`kat-hprof.sh` `b6d15b96…a0`, `KAHprof.java` `df9721f9…d763`, `list-main.txt` `604eb2a5…0761`; node copy identical (sha256 of
the `sha256sum *.py *.sh *.java` listing `badfb9ec…6fee` on both sides). measure-lib `jvm.py` `7905186297cf…ab287`,
`JmxAttach.java` `1a1f993c…78ee`, `systems.json` `1c1b295a…f6f5`.

**Instcheck vs §4:** the budget, limits, pre-send and verdict path behave as designed; nothing in §3–§6 was changed after it.
Run plan: `series.sh harness/list-main.txt <07:15 EST>` launched once with `setsid nohup`.

## 8. Freeze

After §7.1 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only copy
`DESIGN.FROZEN.md`. After a reading exists, a change to a rule, cap, script or mapping is an owner call (frozen output kept
beside the new one, listed in `filing.json` `owner_calls`).
