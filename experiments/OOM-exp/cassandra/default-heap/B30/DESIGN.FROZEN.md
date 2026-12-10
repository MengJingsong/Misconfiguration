# B30 at the shipped default heap (A17, W1) — design

*Written 2026-12-10 (EST) by a fresh worker that did not design or run B30's stage 2. Node `pc91` only (lock
`/mydata/s4/NODE-LOCK/owner` = `jingsong-a17 B30`, checked 04:34 EST); run data `pc91:/mydata/jingsong-oom/a17-B30/`. Final
place of this file: `experiments/OOM-exp/cassandra/default-heap/B30/`.*

Case: [B30 case file](../../cases/Message.deserializeParams--forged-peer-declared-count-before-size-check/Message.deserializeParams--forged-peer-declared-count-before-size-check.md)
(stage 2: `verified-OOM · deployment`; heap-space flavour n = 2²⁸ 3/3 at 2,048 MiB; VM-limit flavour n = 2³¹ − 1 3/3 at
31,744 MiB); stage 3-b: [`../../stage3b-client-trigger/B30.md`](../../stage3b-client-trigger/B30.md); VM-limit ruling:
[`vm-limit-cases.md`](../../../../../paper/a11-columns/vm-limit-cases.md) (B30). Why this arm: [`../README.md`](../README.md)
(row 10). Shape followed: [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Owner ruling 2026-12-10: `Requested array size exceeds VM limit` is **not** a heap OOM, so B30's stage-2 3/3 at the
shipped 31,744 MiB (n = 2³¹ − 1) no longer counts. Does a **real heap OOM (`java.lang.OutOfMemoryError: Java heap space`)**
from the same forged, unauthenticated internode peer hold at Cassandra 5.0.9's real shipped default budget on a 125 GiB
node (heap 31,744 MiB, direct 15,872 MiB, resolved by `conf/cassandra-env.sh` under the shipped G1), in 3/3 clean runs
with a matched control?

**The reading being brought to 3/3 (traced, per the B19 lesson):** stage 2's `OMULTI_r1` (case §3.4, phase G, optional
arm "O-multi", exploratory, not counted; [`logs/runs/OMULTI_r1/`](../../cases/Message.deserializeParams--forged-peer-declared-count-before-size-check/logs/runs/OMULTI_r1/)):
`run.sh OMULTI_r1 base 31744 FMAX 0 0` with `CONNS=2` (harness `q-g.txt`), i.e. **2 connections, one `FMAX` frame each
(`FORWARD_TO` count n = 2,147,483,645), sent 1 ms apart** → `Java heap space` + `kill -9` at t_send + 7.94 s, 1/1. Its single-
frame twin `THEAPDEF_r1` (one `FMAX` frame, 31,744 MiB) **survived** 1/1. Both are the README's "reading so far" for B30.
Stage 2's counted heap-space arm (T-heap, n = 2²⁸) is a single frame that survives from 3,328 MiB, so it is not the arm
re-run here. **The verified test arm for this re-run is therefore O-multi** (the only arm that produced a heap OOM at
31,744 MiB); its harness is stage 2's `run.sh` / `u19peer.py`.

## 2. What is identical to stage 2's O-multi arm

- **Build:** Cassandra 5.0.9 unpatched, `cp -a` of `pc91:/mydata/s4/cassandra-base` into `/mydata/jingsong-oom/a17-B30/cassandra`;
  jar md5 `c560848c966e329bbfdbb143497b1b66` = stage 2's (case §3.1). Base never touched. No patched (I) build: not needed.
- **Config:** shipped `conf/` except the two bring-up keys stage 2 set (`listen_address`, `seeds`), here pc91's LAN address
  **10.10.1.1** (stage 2: pc82's 10.10.1.2): `yaml.diff` = 2 lines; every other conf file md5-identical to the base
  (`conf-md5.txt` vs `conf-md5-base.txt`). **V6:** `internode_max_message_size`, the receive reserves (4 MiB / 128 MiB /
  512 MiB), `AllowAllInternodeAuthenticator`, `internode_encryption: none` at their shipped defaults; G1, 16-MiB regions,
  `AlwaysPreTouch`, shipped `-XX:OnOutOfMemoryError="kill -9 %p"`, shipped GC log.
- **Trigger and client:** stage 2's `u19peer.py` (S0 self-test passes; only an added kind for D-C, §5): forged `from`
  192.0.2.19:7000, handshake (`Initiate`, `Accept` 12/12), 3 pre-W frames per connection (S1/S2 gate: 6/6/0 over 2
  connections), `--go-file`, then one 27-byte `READ_RSP` frame per connection with one `FORWARD_TO` parameter whose value is
  a 5-byte vint count and nothing after it; connections opened one after another, frames sent back to back (≈ 1 ms apart);
  `--post-w 3 --post-delay-s 3 --post-wait-close-s 15` (amendment A1) and reconnect under the same `from`; `--hold-s 60`.
- **Driver per run** (stage 2's `run.sh`): preflight (no daemon, ports 7000/7199/9042 free, `/mydata` ≥ 60 GiB), fresh
  `data/`, start under `systemd-run --user --scope -p MemorySwapMax=0`, 300-s start wait, `VM.flags`, CQL probe
  `u18probe.py` (500 ms), JFR if on, 20-s idle, S1/S2 gate, 50-ms death poll for 60 s after t_send, JMX counters, 30-s probe
  tail, SIGTERM/SIGKILL; `post.sh` for excerpts, dump and JFR analysis.
- **Endpoint definitions** (stage 2 §2.6/§2.7 with the 2026-12-10 rule, §6 below) and instruments (stdout banner, `exit.txt`,
  GC log, per-peer JMX, probe; JFR in the surviving arm).

## 3. The one change: the budget

`run.sh … auto …` launches with `env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE` (stage 2 always set `MAX_HEAP_SIZE`, for O-multi
`31744M`) and sets no `-Xmx`/`-XX:MaxDirectMemorySize`; `cassandra-env.sh:51-67` resolves them: G1 → `heap_limit` 31,744;
`free -m` total 128,850 → half 64,425 > 31,744 → **heap 31,744 MiB, direct 15,872 MiB**. Confirmed in the pre-freeze
instcheck `IC-1` from the running JVM (`jcmd VM.flags`): `MaxHeapSize=33285996544` (31,744 MiB), `MaxDirectMemorySize=16642998272`
(15,872 MiB, set by `cassandra-env.sh` as `-XX:MaxDirectMemorySize=15872M`), `G1HeapRegionSize=16777216`, `+UseCompressedOops`,
`+AlwaysPreTouch`; `launch-env.txt` shows no `MAX_HEAP_SIZE`/`HEAP_NEWSIZE`. Every run records the same; `verdict.py` marks a
run INVALID otherwise. Numerically the budget equals O-multi's explicit 31,744 MiB; what changes is that it is now the
value `cassandra-env.sh` chooses itself.

Environment-only differences (none a capacity setting): node pc91 (x86_64, 32 cores, 128,850 MiB, kernel 5.15.0-203,
OpenJDK 11.0.33 full JDK: `jcmd`, `jfr`, `javac` from JDK 11, so `jvm.py` works directly); run root; unit names; preflight
`MemAvailable` ≥ 60 GiB (stage 2: 40); a `jvm.py snapshot` right after start (live heap after a forced full GC = baseline B;
direct; RSS), **before** the 20-s idle and the payload; a banner watch in the death poll (`t_banner`, first
`java.lang.OutOfMemoryError` line in `stdout.log`), and once a banner is seen the poll waits up to 600 s more for the JVM to
die (a heap dump in progress, below).

**Heap dump in D-T (instrument, not a constraint):** O-multi ran with `-XX:-HeapDumpOnOutOfMemoryError`, so its failing
frame was read from the GC log only. The shipped `jvm-server.options:120` has `+HeapDumpOnOutOfMemoryError`; D-T uses the
shipped setting (DUMP=1) so that V5 gets the OOM thread and stack (`hprof_oome_thread.py`) and a class histogram at the
failure (`hprofhist.py`). Effect: `kill -9` comes after the dump is written (t_death later than t_banner); the endpoint
time is t_banner. HotSpot truncates an array whose body exceeds the 4-GiB HPROF segment, so the 16-GiB `long[]` appears
truncated in the histogram; its full size is read from the GC log (`Humongous regions`). Each dump is analysed on the node
and deleted before the next run. D-C keeps dumps off (as O-multi) and JFR on (as THEAPDEF), since it is predicted to survive.

## 4. Scaling of the load (written before the first run)

Stage 2 did not scale O-multi with the heap (it ran once, at 31,744 MiB). The frame count, connection count and n follow
from §2.4's region arithmetic, which this design fixes as the rule:

- Regions: H_r = heap / 16 MiB; B_r = ⌈B / 16 MiB⌉ (B = live heap after full GC at start, `snap-start.json`);
  r(x) = ⌈x / 16 MiB⌉ per humongous array.
- **n** = 2,147,483,645, the largest count HotSpot accepts (`arrayOopDesc::max_array_length`; one more → VM-limit flavour,
  not counted). Per frame: `long[n]` = 17,179,869,176 B → r = 1,024; `Object[n]` = 8,589,934,600 B → r = 513.
- **k (frames = connections)** = the smallest k with k × 1,024 > H_r − B_r, i.e. k = ⌊(H_r − B_r) / 1,024⌋ + 1. One frame
  per connection because each connection has its own `Messaging-EventLoop` thread (Netty round-robin over
  `FBUtilities.getAvailableProcessors()` = 32 threads on pc91) and the parse of a second frame on the same connection would
  start only after the first ended (and the first closes the connection). At H_r = 1,984 and B_r = 4 (IC-1: 61.8 MB) →
  **k = 2** = O-multi's 2 connections; the rule gives 2 for any B_r < 960 (B < 15 GiB). The scaling factor from O-multi
  is 31,744 / 31,744 = 1, so **frames 2, connections 2, n 2,147,483,645, sent back to back** as in O-multi.
- **Cap (time):** stage 2's hold, 60 s after t_send (× 1), plus the 30-s probe tail; once a banner is seen, up to 600 s more
  for the dump and `kill -9`. A D-T run that reaches the cap alive is "no OOM within 60 s": record heap used (JMX), GC log,
  probe, and stop it.
- **Control load (D-C):** same k = 2 connections, same 27-byte frames, n_C = 2³⁰ = 1,073,741,824 per frame (the next power
  of two below n, same 5-byte vint): per frame `long[]` 8,589,934,608 B (r = 513) + `Object[]` 4,294,967,312 B (r = 257) =
  770 regions; both connections together 1,540 regions + B_r = 1,544 ≤ 1,984 (440 regions spare, as THEAPDEF's single
  frame: 1,537 + B_r). Rule: n_C = largest power of two with k × (r(8n_C+16) + r(4n_C+16)) + B_r ≤ H_r − 400 (a margin
  equal to THEAPDEF's ≈ 440 spare regions, rounded down). It allocates the same total (≈ 24 GiB) that the surviving
  THEAPDEF frame did, split over the same two connections as D-T; only n differs from D-T.

## 5. Arms, order, predictions

| Arm | Runs | `run.sh` arguments | Prediction (reason) |
|---|---|---|---|
| **D-T** test | DT-1, DT-2, DT-3 (clean starts, V1) | `CONNS=2 run.sh DT-i base auto FMAX 0 1` | **`Java heap space` 3/3**, banner at t_send + ≈ 4–10 s (O-multi: death at 7.94 s with no dump); the first thread's `long[]` (1,024 regions) is placed and zero-filled (≈ 4 s, safepoint delayed: a JVM-wide stop of 3–5 s), the second thread's `long[]` needs 1,024 more of the ≤ 956 left → `Pause Young/Full (G1 Humongous Allocation)` × ≥ 2 holding `Humongous regions: 1024->1024` and ≈ 16.4 GB → OOM on a `Messaging-EventLoop-*` thread at `ForwardingInfo$1.deserialize(ForwardingInfo.java:103)` ← `Message$Serializer.deserializeParams(Message.java:999)` ← `extractParams(:1022)` ← `extractHeader(:851)` ← `InboundMessageHandler.processOneContainedMessage(:126)`; then the dump (≈ 4–17 GB on disk) and `kill -9`, exit 137; probe fails from the stop on. Histogram at failure: `long[]` the top class by bytes (truncated in the dump; the GC log shows the full 1,024 regions); if the first thread had already moved to its `Object[]` (513 regions fit in 956), an `Object[]` of ≈ 8 GiB too. Per-peer JMX: 6/6/0 before the payload; the payload messages never counted. VM-limit line: none predicted (n is below the limit). |
| **D-C** matched control (V2, one run) | DC-1 | `CONNS=2 run.sh DC-1 base auto FH30 1 0` | **alive, no OOM line**: JFR `jdk.ObjectAllocationOutsideTLAB` 2 × `long[]` 8,589,934,608 B at `:103` + 2 × `Object[]` 4,294,967,312 B at `ArrayList.<init>` ← `:104` on two different `Messaging-EventLoop` threads; ERROR "… unexpected exception caught while processing inbound messages; terminating connection" with `EOFException` at `ForwardingInfo.java:108` × 2; `PEER_CLOSED` on both connections within ≈ 1–8 s, `RECONNECT_OK` × 2, post-W processed (JMX post 12/12/0); JVM-wide stops of ≤ ≈ 3 s possible (zero-fill, THEAPDEF), probe ≥ 90 % ok after t_send. |

Order: **DT-1, DC-1, DT-2, DT-3** (D-C after DT-1). One run at a time; queue cutoff 2026-12-10 09:30 EST. A run that is
INVALID (start, S1/S2, flags) is rerun once and recorded; no other reruns, no arms beyond these four without a reason in
RESULTS.md, no retries to chase an OOM.

## 6. Endpoint definitions (stage 2 §2.6–§2.7 with the owner rule of 2026-12-10)

| Class (`verdict.py`) | Rule | Counts? |
|---|---|---|
| `HEAP-OOM` | first `java.lang.OutOfMemoryError:` line in `stdout.log` is `Java heap space`, and the dump's OOM thread (if a dump exists) is in `ForwardingInfo` | **yes: the claimed endpoint** |
| `COMPETING-HEAP` | `Java heap space` first, but the OOM thread is elsewhere | no (attribution fails) |
| `VMLIMIT` | first OOM line `Requested array size exceeds VM limit` | **no** (owner 2026-12-10); recorded |
| `OTHER-OOM` | any other first OOM line | no |
| `NONE` | no OOM line by the end of the run | no endpoint; `service_loss` if the probe's ok share in [t_send, t_send + 60 s) < 0.90 |

A full heap in continuous GC without `Java heap space` is `NONE` (case note). `kill -9`/exit 137 is recorded per run
(`killed`), not part of the class. The JVM argument echo (`-XX:OnOutOfMemoryError=…`) never matches (pattern
`java.lang.OutOfMemoryError: `).

## 7. Verdict mapping (`verdict.py`, applied mechanically)

Per run INVALID if: `result.txt` incomplete; driver `class=invalid` (S1/S2 or preflight); `VM.flags` not exactly
`MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, `+UseG1GC`; `launch-env.txt` missing or setting
`MAX_HEAP_SIZE`/`HEAP_NEWSIZE`; no t_send; a `NONE` run without probe samples. Category: **yes** = 3 valid D-T, 3/3
`HEAP-OOM`, D-C valid and `NONE`; **no – survives** = 3 valid D-T, 0/3 `HEAP-OOM`, no other OOM class, no service loss;
**no – service loss only** = the same with ≥ 1 service loss; **mixed / conditional** = anything else (1–2/3, a `VMLIMIT`
or competing class, D-C with an OOM line, an INVALID run).

## 8. Analysis scripts at freeze

All in [`harness/`](harness/). `ka_test.py` builds synthetic run folders and checks `verdict.py`, and reads the FH30 and FMAX
frames back with an independent decoder (written from `FrameDecoderCrc`, `Message` and `VIntCoding`): **KA PASS 25/25**
locally and on pc91 (`run/ka-test.txt`). Real pre-freeze instcheck at the default budget: `IC-1` =
`CONNS=2 run.sh IC-1 base auto WF 1 0` (2 connections, 3 well-formed `FORWARD_TO` frames each; not a reading),
2026-12-10 04:38 EST. Table filled in §8.1 at freeze.

### 8.1 Table

| File | sha256 | Inputs | Expected / actual |
|---|---|---|---|
| `verdict.py` (new) | `e9309975dcf5c76d757a5ea9be77e064fc6470e0c3048da89e31cb69bca4c7a3` | A: 3 × `Java heap space` at `ForwardingInfo` + D-C alive | yes, 3/3, D-C NONE / **same** |
| | | B: 3 alive, probe ok | no – survives, 0/3 / **same** |
| | | C: 3 alive, one with probe timing out | no – service loss only / **same** |
| | | D: 1 VM-limit + 2 heap | mixed / conditional, 2/3, VM-limit count 1 / **same** |
| | | E (malformed/NA): DT-2 garbled `result.txt`, DT-3 empty folder, D-C with `MaxHeapSize` 2 GiB | DT-2, DT-3, D-C INVALID, mixed / conditional, 1/3 / **same** |
| | | F: heap OOM with OOM thread outside `ForwardingInfo` | `COMPETING-HEAP`, mixed / **same** |
| | | G: `MAX_HEAP_SIZE` in launch env; H: D-C with a heap OOM | mixed / conditional / **same** |
| | | real instcheck `IC-1` (default budget, 2 conns × 3 WF) | valid, heap 33,285,996,544 B, direct 16,642,998,272 B, G1, NONE, no service loss / **valid, same flags, NONE, probe 119/119 in the 60-s window** |
| `ka_test.py` (new; incl. independent frame decoder) | `66dd6ff85575e012454b30a0cd4c7cb2d2960eb07eea9983f0e27a40d947edc7` | FH30 and FMAX vectors | verb 63, 1 param, type 0 (`FORWARD_TO`), length 5, count 1,073,741,824 / 2,147,483,645, 0 bytes left, 27-B frame / **same**; KA PASS 25/25 (local and pc91) |
| `u19peer.py` (stage 2 + kind `FH30`) | `433d575f9c9416aba31d1db0b523ec357ed7a6a898fc017bf3a526eb3d1b0476` | `--selftest` | all 13 stage-2 vectors + FH30 / **S0 PASS**; `IC-1`: `HANDSHAKE_OK` × 2, S2 6/6/0 → post 12/12/0 |
| `summarize.py`, `hprofhist.py`, `hprof_oome_thread.py`, `JfrAlloc.java`, `Jmx.java`, `u18probe.py` | byte-identical to stage 2 (`harness/stage2-orig.sha256`) | `IC-1` | one summary line; JFR read (40 allocation events, none ≥ 1 MiB); JMX 12/12/0 / **as expected** (the hprof readers were validated on stage 2's 2,048-MiB dumps) |
| `run.sh` (stage 2 + §3 changes), `post.sh` (path only) | `46848dd1a2e52b9a39eb27d7fb978265a1842fd9c5aab3cb1180feed691a119b`, `14d06fc91d31a3d7e943e68c352b7f2573e18b14831e9d2e3e0b4dd3846f6a50` | `IC-1` | flags, launch env, S1/S2, snapshot, probe, JFR, classification / **all written; class alive** |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`JmxAttach.java` `1a1f993c…`, `systems.json` `1c1b295a…`) | `IC-1` `snapshot` | live heap B = 61,767,152 B (4 regions), BufferPool direct 48.6 MB, RssAnon 34.8 GB / **read** |

IC-1 readings that set §4: B_r = 4 → k = ⌊(1,984 − 4) / 1,024⌋ + 1 = **2**; n_C: 2 × 770 + 4 = 1,544 ≤ 1,984 − 400 = 1,584
→ **2³⁰** (2³¹ would not fit). All hashes in `run/harness-sha256.txt`; the node copy is identical (`run/ka-test-pc91.txt`).

## 9. Resources and time

pc91 alone (lock). Victim: 31 GiB heap (pretouched) + ≤ 1 GiB direct/metaspace/threads ≈ 33 GiB RSS (IC-1: 34.8 GB);
peer, probe and JMX reader < 0.2 GiB; MemAvailable before each run ≥ 60 GiB of 125.8. Disk: distribution copy 0.42 GB; a
D-T dump ≤ ≈ 33 GB, one at a time, analysed and deleted before the next run (663 GB free). Time per run ≈ 3–5 min
(65-s start with pretouch, 20-s idle, ≤ 60-s hold or the dump, 30-s tail) + dump analysis; ≈ 30 min of node time.
