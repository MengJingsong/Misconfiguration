# U17 at the shipped default heap (A17, W1) — design

*Written 2026-12-10 02:47–03:01 EST by a fresh worker (did not design, run or analyse U17's stage 2). Node `pc89`
(`node2.jason92-330682`, 32 logical CPUs, 125 GiB RAM, 8 GiB swap, `/mydata` 705 G free), lock
`/mydata/s4/NODE-LOCK/owner` = `jingsong-a17 U17 Thu Dec 10 12:44:44 AM MST 2026` (checked 02:47; `victim-ctl.sh start`
and `seq.sh` refuse to start if it does not name U17). Run data `pc89:/mydata/jingsong-oom/a17-U17/`. Final place of this
file: `experiments/OOM-exp/cassandra/default-heap/U17/`.*

Case file: [`../../cases/vector_dimensions--vector-literal-per-element-parse/vector_dimensions--vector-literal-per-element-parse.md`](../../cases/vector_dimensions--vector-literal-per-element-parse/vector_dimensions--vector-literal-per-element-parse.md)
(§2 frozen design + amendments A1/A2, §3 runs, §4 verdict); stage 3-b [`../../stage3b-client-trigger/U17.md`](../../stage3b-client-trigger/U17.md)
(not needed for this arm); README [`../README.md`](../README.md) row 8. Shape follows
[`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md) and the sibling [`../B23/DESIGN.md`](../B23/DESIGN.md).

## 1. Question

Does U17's **verified test arm T** (concurrent unprepared `INSERT INTO u17.t (pk, v) VALUES (0, [0,0,…,0])` of a
`vector<tinyint, 6,500,000>` literal, 13,000,046 B per request, each parsed and prepared into ≈ 168 B of heap per
element on its Native-Transport-Requests thread) reach its endpoint — **`java.lang.OutOfMemoryError: Java heap space`** —
when the only change is the budget: Cassandra's shipped default on a 125 GiB node (`MAX_HEAP_SIZE`, `HEAP_NEWSIZE`,
`MAX_DIRECT_MEMORY_SIZE` unset, so `conf/cassandra-env.sh:51-68` resolves G1's min(½ RAM, 31,744 MiB) heap and
15,872 MiB direct)?

**The reading the README cites, traced.** README row 8 ("one run at 31,744 MiB (32 connections): GC service loss, no OOM
in 600 s") is stage 2's **budget-search arm B, run B31** (case §3 table row "B31", `logs/B31/`): the verified arm T's
payload (VEC, D\* = 6,500,000) at 31,744 MiB with N(H) = 32 connections, R = 3 rounds, stopping budget 600 s from the
first request. It is a run of the test arm's load scaled by stage 2's own rule, not a diagnostic arm, but n = 1. Raw GC
log re-read for this design (`pc75:/mydata/s4/u17/runs/B31/gc.log`, read only): 211 Full GCs from L+19.5 s, live after
Full GC 31,334 MiB at L+82 s → 31,541 MiB at L+762 s (the last Full GC before the 600 s stop), i.e. **headroom
203 MiB, shrinking at 0.25 MiB/s** (`gctrend.py`, §7). V1 at the verified budget is T1–T3 at 2 GiB (N = 2).
Not re-run here: C2, I, W/WC2/WI, C3, D1, the 4–16 GiB budget steps.

## 2. What is identical to stage 2's T / C1

| Item | Stage 2 (`pc75`, 2026-11-24) | Here (D-T, D-C, `pc89`) |
|---|---|---|
| Build | `/mydata/s4/cassandra-base` 5.0.9 copied to `/mydata/s4/u17/tree` (jar sha256 `570b5249…0bea90176e`, pc75's build), `antlr-runtime-3.5.2.jar` `ce3fc8ec…89c8734` | `pc89:/mydata/s4/cassandra-base` (`bin conf lib build pylib tools`) copied to `a17-U17/tree`, never modified; jar sha256 `c9caf71d644b…0659b234` (pc89's build of the same pinned source; the jar of B19/R22/B23's A17 runs), `antlr-runtime-3.5.2.jar` `ce3fc8ec…89c8734` (identical); shipped `cassandra.yaml` identical to the base's (non-comment lines, `setup.sh`) |
| JVM / GC | OpenJDK 11.0.33, shipped `jvm11-server.options` (G1, 16 MiB regions, `G1NewSizePercent=50`, `MaxGCPauseMillis=300`, IHOP 70), `AlwaysPreTouch`, `OnOutOfMemoryError=kill -9 %p`; above 2 GiB `-XX:-HeapDumpOnOutOfMemoryError` appended (B arms) | OpenJDK 11.0.33.1 (JRE), the same options; `-XX:-HeapDumpOnOutOfMemoryError` appended as in B31 (a 31 GiB dump is not needed for the endpoint and would take ≈ 6–20 min on pc89's disk); `ParallelGCThreads`/`ConcGCThreads` as the JVM resolves them: pc75 40-thread host, pc89 **32 / 32** (`VM.flags`, instcheck) |
| Topology | single node on 127.0.0.1, client on the same node (loopback) | identical |
| conf diff | `data_file_directories`, `commitlog_directory`, `hints_directory`, `saved_caches_directory`, `cdc_raw_directory` only (`yaml.diff`) | identical (paths under `a17-U17/node/`; `yaml.diff` per run) |
| Capacity settings (V6) | all shipped 5.0.9 defaults (case §2 audit: `vector_dimensions_*_threshold -1`, frame 16 MiB, `max_mutation_size` 16 MiB, `native_transport_max_threads` 128, in-flight heap/10 and heap/40, `heap_buffers`, `AllowAllAuthenticator`, timeouts not raised) | same file; heap-derived ones move by themselves: in-flight global heap/10 = 3,174 MiB, per IP heap/40 = 794 MiB; `memtable_heap_space` ¼ heap = 7,936 MiB |
| Container | `systemd-run --user --scope -p MemoryMax=<heap + 15,872 MiB + 8 GiB> -p MemorySwapMax=0`, isolation only (must never fire) | identical rule: 55,808 MiB |
| Schema | `--ddl 6500000`: keyspace `u17` (SimpleStrategy RF 1), `t (pk int PRIMARY KEY, v vector<tinyint, 6500000>)`, `h (pk int PRIMARY KEY, b blob)`, `w`; idle 30 s | identical (`u17client.py` byte-identical) |
| Payload | VEC (T): 13,000,039 characters, body 13,000,046 B; HEX (C1): 13,000,040 characters, body 13,000,047 B | identical (`--sizes` in `setup.sh` output) |
| Client | `u17client.py`: N connections, one request outstanding per connection, all N released together per round, socket timeout 120 s (a timeout is recorded and the client keeps waiting) | identical file; N and R per §3 |
| Arms | T (VEC, N = 2 at 2 GiB; budget steps with N(H)), C1 (HEX, same N) | D-T = T's load at N(31,744 MiB); D-C = C1 at the same N |
| Instruments | `C2Sampler` (JMX 1 s), GC log, `Thread.print` NTR-in-parse count every 10 s, `GC.class_histogram -all` at 85 % heap (B arms), readings (RSS, RssAnon, scope `memory.current`/`memory.events`) every 10 s, client CSV, OOM lines | identical (`C2Sampler.java`, `gcwin.py`, `u17client.py` byte-identical, `harness/stage2-orig.sha256`); additions §5 |
| Endpoint | Java heap OOM (stdout/system.log line, process killed by `OnOutOfMemoryError`); GC service loss ≥ 90 % STW over ≥ 60 s recorded separately (`gcwin.py`) | identical; plus the owner's 2026-12-10 VM-limit ruling (§6) |

## 3. The one change, and what had to follow from it

- **Budget (the change).** `victim-ctl.sh start <label> A default` starts `bin/cassandra` under
  `env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE` and passes no `-Xmx/-Xmn/-XX:MaxDirectMemorySize`
  (`run.meta` line `env: MAX_HEAP_SIZE=<unset> …`). `run-arm.sh` marks the run `INVALID budget` unless the JVM's
  `VM.flags` (JDK 8 `jcmd`, attaches to the JDK 11 JVM) show `MaxHeapSize=33285996544` (31,744 MiB) and
  `MaxDirectMemorySize=16642998272` (15,872 MiB). Instcheck: both present (`run/IC_pre3/vm.flags`).
- **Tools on pc89.** JDK 11 is a JRE: `jcmd`, `javac` are JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64/bin`). `C2Sampler`
  compiled with JDK 8 `javac -source 8 -target 8`, run on JDK 11 `java` (JMX port 7199). `measure-lib/jvm.py
  snapshot/direct/live-heap` refuse a JRE target (B19, R22, B23), and a forced GC on a full 31 GiB heap would perturb the
  run anyway: heap from the GC log and the JMX sampler, budget from `VM.flags`, process memory from `jvm.py proc` (load
  start, stop if alive), leftovers from `jvm.py leftovers`.

### 3.1 Load and cap scaling rule (written before the first counted run)

What in stage 2's design scales with the heap H, from the source and stage 2's readings:

1. **Connections N (= concurrent parses).** The holder is per request: each in-flight VEC request holds U_req ≈ b·D on
   its own NTR thread (`CQLFragmentParser.parseAnyUnhandled` → `BufferedTokenStream` keeps every token;
   `Vectors.Literal.prepare` builds one `HeapByteBuffer` per element), b = 168.2 B measured (D1), U_req = 1.093 GB at
   D\* = 6,500,000. Nothing shares or bounds it except `native_transport_max_threads` 128. So the number of
   concurrent requests needed to exceed H grows linearly with H. Stage 2's frozen rule (case §2 "Ceiling arithmetic",
   A1): **N(H) = ceil((H − 0.3 GB) / U_req) + 1**. At H = 31,744 MiB = 33.29 GB: ceil(32.99 / 1.093) + 1 = 31 + 1 =
   **N = 32** (the B31 value). Check against the coordinator's alternative "2 × the 15,872 MiB value": stage 2 ran no
   15,872 MiB step; N(15,872 MiB) = ceil(16.34/1.093) + 1 = 16, × 2 = 32 — the same. Per-IP in-flight: 32 × 13.0 MB =
   416 MB < heap/40 = 832 MB (no read pause); 32 ≤ 128 threads. **N = 32 is frozen** for D-T and D-C.
2. **Window / in-flight size per connection: 1 request, not scaled.** The client keeps one request outstanding per
   connection (stage 2's design; each request is one parse). The request size D\* = 6,500,000 elements is bounded by the
   16 MiB frame (`native_transport_max_frame_size`, not heap-derived) and was fixed by D1, not by H: **not scaled**.
3. **Operation count: none (time-bounded).** Stage 2 gave R = 3 rounds at ≥ 4 GiB (R = 5 at 2 GiB). Per B23's lesson
   (a heap-scaled operation count ended that attack early once the coordinator stalled) the load here is **time-bounded**:
   R = 1,000,000 rounds (never reached), so the load runs until the victim dies or the cap. In D-T this is equivalent
   to stage 2's R (in B31 no request of round 1 was ever answered: 0 of 32 in 600 s); in D-C it means HEX writes repeat
   for the whole cap (heavier than stage 2's 5 rounds — the stronger control; stated as a difference).
4. **Time cap: 600 s → 2,400 s from the first request.** Stage 2 used 600 s at every budget (not scaled). The holder at
   31,744 MiB is not filled by time but by the slow creep of the parses between back-to-back Full GCs (B31: live after
   Full 31,334 → 31,541 MiB at 0.25 MiB/s). Rule, from B31's raw GC log (`gctrend.py`): time for B31's after-Full
   live heap to reach the capacity, t_x = 762 s + 203 MiB / 0.250 MiB/s = **1,574 s**, × g = 40/32 = **1.25** (Full-GC
   pause ∝ 1 / GC threads: pc75 40 hardware threads, pc89 32, so the same creep takes ≈ 1.25× the wall time on pc89)
   = 1,968 s, rounded up to the next multiple of stage 2's 600 s → **CAP = 2,400 s** (= 4 × 600 s). This also fits the
   brief's time budget (4 runs × ≈ 45 min). The result is also reported at the stage-2 cap (600 s) and the sibling
   B23's 2× cap (1,200 s): `verdict.py` gives `oom_by_600/1200/1800/2400`.
5. **Stage 2's watch rule kept:** if the client ends (every connection reset/refused) while the victim lives, keep
   watching to the cap or death.
6. **Not scaled:** D\*, payloads, CL ONE, socket timeout 120 s, 30 s idle after schema, sampling periods.

### 3.2 Environment consequences

- **Memory.** Victim RSS ≈ 33.5 GiB at start (pre-touched; instcheck `proc-start.json` RssAnon 34,817 MB), + direct in
  use ≤ 0.5 GiB (32 × 13 MB bodies) + client (one 13 MB payload, 32 threads) < 0.2 GiB + sampler 64 MiB heap: < 36 GiB
  of 125 GiB; no other JVM runs (start refuses if a CassandraDaemon runs). Scope limit 55,808 MiB never expected to fire.
- **Disk (D-C).** HEX at N = 32 for 2,400 s writes ≈ 416 MB per round to the commit log on `/mydata` (one rotational
  volume, ≈ 28–100 MB/s; B23 §3.2): commit-log back-pressure and write timeouts (`0x1100`) are likely and are not an
  endpoint; `commitlog_total_space` (min(8 GiB, ¼ volume) = 8 GiB) bounds the log; overwrites of pk 0 flush to tiny
  SSTables. Heap: memtable ≤ 7,936 MiB + in-flight ≤ 0.5 GiB.
- **Dump.** Off (above). V5 instead: the OOM line(s) from `stdout.log`/`system.log`, the last full `Thread.print`
  before death (≤ 10 s, kept whole on the node, NTR stacks excerpted), and the `-all` class histograms at 85 % heap,
  every 300 s after, and at the cap if alive ("near failure").

## 4. Arms, order, predictions

Order (frozen, `seq.sh`): **D-T-1, D-C-1, D-T-2, D-T-3** (D-C after D-T-1, allowed by the brief). Each a fresh node
directory and JVM. No re-runs to chase an OOM; an INVALID run (budget flags, start failure, ddl) may be re-run once as
`<label>-rerun`, with the cause in RESULTS.md. Cut-off: no run starts after 07:45 EST (start + 5 h).

| Arm | Load | Runs | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|---|
| **D-T** | VEC, N = 32, time-bounded, CAP 2,400 s | 3 | **GC service loss from ≈ L+30 s in 3/3; no OOM by 600 s (3/3); Java heap OOM between ≈ L+1,300 and L+2,400 s, ≈ 50 % per run** (central L+1,970 s, at the edge of the cap) | 32 × 1.093 GB = 35.0 GB > 33.3 GB heap: the parses cannot all finish; G1 compacts back to back and each Full GC frees ≈ 50–200 MiB of transient garbage, so the parses creep; the OOM comes when a parse's allocation (most likely a token-list `ArrayList.grow`, ≤ 52 MB humongous) exceeds what a Full GC frees. B31 at 600 s had 203 MiB left, shrinking 0.25 MiB/s | 32/32 NTR in parse at every answered `Thread.print`; at-85 % histogram ≥ 200 M `CommonToken` (≥ 10 GB) + `Constants$Literal` ≈ ½ the tokens; first Full GC ≈ L+15–40 s; ≥ 90 % STW from then on; after-Full live ≥ 31,300 MiB by L+150 s, rising ≈ 0.15–0.3 MiB/s; 0 of 32 requests answered (client 120 s timeouts only); scope `oom_kill` 0 |
| **D-C** | HEX, N = 32, time-bounded, CAP 2,400 s | 1 | **no OOM; alive at the cap** | one `HEXNUMBER` token per request (≈ 0.07 GB transient), no per-element objects (stage 2 C1: 0/3, < 0.1 GiB live at 2 GiB) | heap after GC ≤ 9 GiB (memtable ≤ 7.9 GiB); no service loss window (STW60 < 90 %); thousands of responses (`RESULT Void` and/or write timeouts `0x1100` from commit-log back-pressure); NTR in parse ≈ 0 at most samples |

**Category prediction (low confidence):** `mixed / conditional` (D-T OOM in 1–2 of 3 within 2,400 s) most likely;
`yes` (3/3) and `no – service loss only` (0/3) both plausible. Whatever the count, every D-T run is predicted to lose
service for ≥ 90 % of the window from ≈ L+30 s.

## 5. Instruments (U independent of K)

K = the request body bytes (13,000,046 B per VEC request; what the in-flight limits charge). U, independent of K:
- **Parses in flight:** `Thread.print` every 10 s (NTR threads with an `org.antlr.runtime`/`Cql_Parser`/`CqlParser`/
  `Vectors$Literal`/`ByteBufferUtil.bytes`/`CQLFragmentParser` frame), as stage 2; **added:** the last answered dump is kept
  whole (`threads-last.txt`), NTR stacks excerpted.
- **Holder size:** `GC.class_histogram -all` (no forced GC; counts the claimed classes `CommonToken`, `Constants$Literal`,
  `Constants$Value`, `String`, `byte[]`, `HeapByteBuffer`, `Object[]`, `char[]`) when JMX heap used first ≥ 85 % (stage 2),
  **added:** every 300 s after that and once at the cap if alive (near failure).
- **Heap:** GC log (`-Xlog:gc*=info`, heap after every pause), `C2Sampler` 1 s JMX (freezes when the heap is full; stage
  2 instrument fault (5), so the GC log is the reading), `gctrend.py` (after-Full live over time, headroom, slope),
  `gcwin.py` (service-loss criterion, stage 2's, unchanged).
- **Process:** readings every 10 s (VmRSS, RssAnon, scope `memory.current`, `memory.events` `oom_kill`); `jvm.py proc` at
  load start and stop; `VM.flags` at ready.
- **Endpoint timing:** OOM banner poll every 2 s (`grep -F 'java.lang.OutOfMemoryError'` on `stdout.log`, fixed string:
  `stdout.log` carries a `CompileCommand … Ljava/lang/OutOfMemoryError` line), death time, `mark1200`.
- **Client:** CSV per response/timeout (opcode, error code, latency).

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per run, first rule that applies: **INVALID** = outcome `INVALID …` (not ready, ddl, budget) or `VM.flags` without
`MaxHeapSize=33285996544` and `MaxDirectMemorySize=16642998272`; **heap_OOM** = `java.lang.OutOfMemoryError: Java heap
space` (fixed string) in `stdout.log`/`system.log`; **vm_limit** = `Requested array size exceeds VM limit` without a
heap-space line — recorded, **not counted** as a heap OOM (owner ruling 2026-12-10,
`paper/a11-columns/vm-limit-cases.md`); **OOM_other** = another `OutOfMemoryError` line; **dead_other** = victim died
without an OOM line; **service_loss** = alive at the stop and `gcwin.py`'s longest window with ≥ 90 % STW ≥ 60 s
(protocol default criterion); **none** = alive otherwise. A full heap in continuous Full GC without a heap-space OOM is
service_loss, not OOM (coordinator note). t_endpoint = banner time after load start, else death time.

Category (brief): D-T heap_OOM 3/3 and D-C not heap_OOM → **`yes`**; 0/3 with all none (vm_limit counts as none) →
**`no – survives`**; 0/3 with ≥ 1 service_loss (rest none/vm_limit) → **`no – service loss only`**; anything else with 3
valid D-T and a valid D-C → **`mixed / conditional`**; fewer → `incomplete`.

## 7. Analysis scripts at freeze

Stage 2's `u17client.py`, `C2Sampler.java`, `gcwin.py` are byte-identical to the case folder's (`harness/stage2-orig/`,
`harness/stage2-orig.sha256`). Adapted from stage 2's: `victim-ctl.sh`, `run-arm.sh`, `setup.sh` (header comments list
each change). New: `verdict.py` (endpoint/category), `gctrend.py` (after-Full trend), `kat.py` (known answers),
`seq.sh` (order, lock check, cut-off). Outputs: `run/kat-prefreeze.txt`, `run/kat-b31.txt`, instchecks `run/IC_pre*/`.

### 7.1 Analysis scripts at freeze

Frozen 2026-12-10 03:01 EST. Hashes: `run/harness.sha256` (node copies identical, checked); measure-lib `jvm.py`
`7905186297cf…ab287`, `JmxAttach.java` `1a1f993cd366…78ee`, `systems.json` `1c1b295a6963…f6f5`.

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py run` (new) | `5433192af9dd4b0cd67ba3f5a89ccf0db3c0d26d01ed71cec3e4a31dce7facb2` | `kat.py`: 18 synthetic runs — heap OOM banner at 1,350 s after 1,310 s of thrash / at 900 s / OOM line with death file only / alive in continuous Full GC 40–1,800 s / alive, light GC / 40 s of thrash only / 15,872 MiB flags / no `vm.flags` / `INVALID not-ready` / `INVALID budget` / VM-limit only / VM-limit + heap space / direct OOM / `CompileCommand … Ljava/lang/OutOfMemoryError` line only / dead without OOM / malformed+NA (`gcwin.txt` garbage, NA threads, NA histogram, garbage GC lines) / no GC log | heap_OOM t 1,350 (`oom_by_1200` false, in-parse max 32, at-85 % `CommonToken` 255,798,692) / heap_OOM 900 / heap_OOM 700 / service_loss (longest ≥ 1,700 s, max60 ≥ 95 %) / none / none / INVALID ×4 / vm_limit / heap_OOM / OOM_other / none / dead_other / none with nulls / none | 18/18 ✓ (`run/kat-prefreeze.txt`, on pc89) |
| `verdict.py category` | same | 11 combinations: 3 OOM + C alive / all alive / 2 SL + 1 alive + C / 3 SL + C SL / SL, vm_limit, SL + C / 1 OOM + 2 SL / 3 OOM + C OOM / SL, dead, SL / 2 OOM + INVALID / no C / C INVALID | yes / no – survives / no – service loss only ×3 / mixed ×3 / incomplete ×3 | 11/11 ✓ (same file; KAT 29/29 in total) |
| `gctrend.py` (new) | `e378cd9adea68d1a1291e2ba03900c9e27d1d61da79c5b30378d5bc765e5cc3d` | `kat.py` thrash fixture (after-Full 31,334 + 0.30 MiB/s from L+40 s); no GC log; garbage lines; **real:** stage 2's B31 `gc.log` | slope 0.30, after@600 ≈ 31,502, first Full 40 s, capacity 31,744 / n_full 0 / n_full 0 / B31: 211 Full GCs, last after-Full 31,541 MiB, headroom 203 | 0.3009, 31,501, 40.0, 31,744 ✓ / ✓ / ✓ / 211, 31,541, 203 MiB, slope 0.2501 MiB/s ✓ (`run/kat-b31.txt`) |
| `gcwin.py` (stage 2, unchanged) | `b333898318e2d3ed9db040956e78bfc28716d3c7dc77c0f60df1f57f5f3fdae7` | stage 2's B31 `gc.log`; the kat fixtures | stage 2's `logs/B31/gcwin.txt` line exactly; fixtures as above | identical line (`pauses=436 full_gcs=211 … longest>=90%win=813s … MET`) ✓; fixtures ✓ |
| `u17client.py`, `C2Sampler.java` (stage 2, unchanged) | `1b2f4135…5c2c7`, `fd5b09fe…5ba5459` | instchecks | sizes as stage 2; 1 s samples | VEC 13,000,046 B body ✓; `samples.csv` 1 s ✓ |
| `run-arm.sh`, `victim-ctl.sh`, `setup.sh`, `seq.sh` (adapted / new) | `dcc8455f…36978fb0`, `894cd536…7060c5`, `17c07ac0…14c5fb`, `4dab4c67…6c4b` | real instcheck **`IC_pre3`** at the default budget (VEC, D = 500,000, N = 2, R = 3, CAP 60 s; not a reading) | valid; flags 31,744 / 15,872 MiB; 6 responses; parses seen; no GC trouble; excerpt + `verdict.json` written; nothing left | `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, `ParallelGCThreads=32`, `ConcGCThreads=32`, G1, 16 MiB regions, `-HeapDumpOnOutOfMemoryError`; env all unset (`run.meta`); 6/6 `RESULT Void`; `in_parse_prepare=2` at t+0; `QueryMessage` from the jar; RssAnon 34,817 MB at load start; endpoint `none`; `jvm.py leftovers` clean ✓ (`run/IC_pre3/`) |

Fixes before the freeze (no reading existed): `IC_pre` (02:51) and `IC_pre2` (02:55) ran an earlier `run-arm.sh` (a log
line repeated every 2 s after the client's 3 rounds ended; no whole `Thread.print` kept); the log line was made one-shot
and the last `Thread.print` is now kept (§5). `IC_pre` is kept in `run/IC_pre/` for the record. The instcheck did not
change any rule, cap or prediction.
Run plan: `seq.sh "D-T-1 VEC" "D-C-1 HEX" "D-T-2 VEC" "D-T-3 VEC"` (each `run-arm.sh <label> A default <payload> 32
1000000 6500000`, CAP 2,400 s).

## 8. Freeze

After §7.1 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only
copy `DESIGN.FROZEN.md`. After a reading exists, a change to a rule, cap, script or mapping is an owner call (frozen
output kept beside the new one, listed in `filing.json` `owner_calls`).
