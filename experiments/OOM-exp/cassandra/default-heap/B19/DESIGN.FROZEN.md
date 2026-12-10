# B19 at the shipped default heap (A17, W1) — design

*Written 2026-12-09 23:50 EST by a fresh worker (did not design or run B19's stage 2). Node `pc89`
(`node2.jason92-330682`), lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a17 B19` (checked). Run data
`pc89:/mydata/jingsong-oom/a17-B19/`. Final place of this file: `experiments/OOM-exp/cassandra/default-heap/B19/`.*

Case file: [`../../cases/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed.md`](../../cases/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed.md)
(stage 2 §2–§4), stage 3-b [`../../stage3b-client-trigger/B19.md`](../../stage3b-client-trigger/B19.md), README
[`../README.md`](../README.md). Shape follows [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does B19's **verified test arm** reach its endpoint (heap OOM) when the only change is the budget: Cassandra's real
shipped default on a 125 GiB node, i.e. `MAX_HEAP_SIZE` unset so `conf/cassandra-env.sh` resolves G1's
min(½ RAM, 31,744 MiB) heap and half of that as `MaxDirectMemorySize`?

**Which arm is "the verified test arm".** B19's verdict rests on **condition T2** (`verified-OOM · deployment`, V1–V7
met): one 13-byte LZ4 body (22-byte frame) on an unauthenticated v4 connection that negotiated LZ4, declaring
L = 2,040,109,465 B (0x79999999, 1.90 GiB) → `LZ4Compressor.decompress` calls `heapBuffer(L)` before any check
(`Compressor.java:184`) → heap OOM 3/3 at 2,048 MiB in 0.3–0.4 s. Condition T (valid 255:1 bodies) is `candidate`
(V4 partial), so it is **not** the verified arm and is not run here. Its matched control is **C2** (50 frames declaring
64 MiB, a fresh connection each, 200 ms apart), which survived 3/3 at 2,048 MiB.

**The reading at 15,872 MiB that the README cites ("OOM at 15,872 MiB only").** Stage 2's only run above 4 GiB is the
optional `S_vm` arm (`bogus 2147483647` at 15,872 MiB): `OutOfMemoryError: Requested array size exceeds VM limit`, a
diagnostic note the stage-2 design excludes from V7 (not budget exhaustion; §2.1 "condition S"). There was **no T2 run**
at 15,872 MiB. This design does not re-run S_vm (not the verified arm; its outcome does not depend on the heap).

## 2. What is identical to stage 2's T2 / C2

| Item | Stage 2 (T2/C2, `ms0625`) | Here (D-T/D-C, `pc89`) |
|---|---|---|
| Build | `/mydata/s4/cassandra-base` 5.0.9, jar md5 `beb4d0c1…` (aarch64 build) | copy of `pc89:/mydata/s4/cassandra-base` to `a17-B19/dist`, jar md5 `8dd1e5c9fce8b29b933e721988c7abd8` (x86_64 build); the 9 transport sources (`Compressor`, `Envelope`, `PreV5Handlers`, `Message`, `Dispatcher`, `CBUtil`, `Flusher`, `PipelineConfigurator`, `ClientResourceLimits`) byte-identical to the repository's `systems/cassandra/source/` (`run/srcdiff-result.txt`); `lz4-java-1.10.1`, `netty-all-4.1.130.Final` |
| conf | shipped `conf/` copied per arm; yaml diff = environment keys only (cluster `b19`, `127.0.0.19`, seeds, directories); JMX 7319 | same `ctl.sh gen` (same sed lines); every capacity constraint at its shipped default (V6): `native_transport_max_frame_size` 16 MiB, in-flight limits heap/10 and heap/40 (resolved at the new heap: not on T2's path, the allocation precedes `checkLimits`), `AllowAllAuthenticator`, `io.netty.allocator.maxOrder=11`, `HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError=kill -9 %p` |
| GC | shipped `jvm11-server.options`: G1, `G1HeapRegionSize=16m` | same (checked from `VM.flags` in the instcheck: `G1HeapRegionSize=16777216`) |
| Data | 100,000-row `b19.t` template (A3), restored per arm | same template rebuilt on `pc89` (`template.sh 100000` at 2,048 MiB as stage 2: 100,000 rows ok, 3.6 MiB) |
| Per-arm procedure | `arm.sh`: preflight, gen, start, wait for CQL, `probe` (one uncompressed count(*)), samplers, 10 s idle, the frame(s), 30 s observation, end histogram if alive, 10 s idle, collect, stop, classify | same `arm.sh` (only the changes in §3) |
| Trigger | `B19Client flood "bogus 2040109465"`: one connection, STARTUP `{CQL_VERSION 3.0.0, COMPRESSION lz4}`, one v4 frame flags 0x01 opcode QUERY, 13-byte body = L + 9 zero bytes; read one response or EOF ≤ 30 s | identical client source (`B19Client.java` sha256 `1fd56f8f…` = stage 2's) |
| Control | C2: `bogus 67108864`, `-Dreps=50 -Dgapms=200` | identical |
| CPU | Cassandra `taskset -c 0-5`; client, sampler, jcmd on 6–7 | same (pc89 has 32 cores; the victim keeps 6 as in stage 2) |
| Instruments | JMX sampler 500 ms, `cg.csv` 1 s, GC log, stdout banner, system/debug log, `VM.flags`, end histogram, shipped heap dump + `hprofhist.py`/`hprof_oome_thread.py` | same; plus one sampler column `direct_used` (BufferPool `direct` MemoryUsed) and `jvm.py proc` readings (§5) |
| Endpoint | heap OOM: HotSpot `java.lang.OutOfMemoryError: Java heap space` banner, JVM gone (shipped `kill -9`), `oom_kill` 0 | same (§6) |

## 3. The one change, and what had to follow from it

- **Budget (the change).** `ctl.sh` with `XMX=default` does **not** export `MAX_HEAP_SIZE` (and unsets `HEAP_NEWSIZE`,
  `MAX_DIRECT_MEMORY_SIZE`); no `-Xmx`/`-XX:MaxDirectMemorySize` anywhere. `cassandra-env.sh:51-67` with G1 and
  `MemTotal` 131,943,308 kB resolves heap = min(64,425 MiB, 31,744 MiB) = **31,744 MiB** and direct = **15,872 MiB**.
  Pre-freeze instcheck `VM.flags`: `MaxHeapSize=33285996544` (31,744 MiB), `InitialHeapSize=33285996544`,
  `MaxDirectMemorySize=16642998272` (15,872 MiB), `+UseG1GC`, `G1HeapRegionSize=16777216` (`run/IC_pre-V-flags.txt`).
  `verdict.py` marks a run INVALID if its `VM.flags` differ from these two values.
- **Safety scope** (non-binding, not a budget): stage 2 used `MemoryMax=48G` with a 2 GiB heap. 48G is about heap + direct
  here (47.5 GiB) and could bind, so it is raised to **96G** (> 31 GiB heap pre-touched + 15.5 GiB direct + overhead; node
  125 GiB); swap 0 as stage 2. `oom_kill` is read to show it never acted.
- **Preflight** scaled: `MemAvailable` ≥ 70 GiB (was 30), `/mydata` free ≥ 80 GiB (was 8: a dump can now be up to
  ~31 GiB); the stage-2 "before 13:15 EST" clause dropped (a stage-2 time plan, as the 3-b confirm did).
- **Paths**: run root `/mydata/jingsong-oom/a17-B19/` (build copy `dist/`); `/mydata/s4/cassandra-base` only copied.
- **Tools on pc89**: the JDK 11 there is a JRE (no `jcmd`, no `javac`); the `jcmd`/`javac` on PATH are JDK 8. The
  client and sampler are compiled with JDK 8 `javac -source 8 -target 8` and run on JDK 11 `java` (stage 2: JDK 11
  `javac`; same sources). JDK 8 `jcmd` attaches to the JDK 11 Cassandra JVM (checked pre-freeze: `VM.flags` read in the
  instcheck). `measure-lib/jvm.py snapshot`/`direct`/`live-heap` refuse a JRE target (recorded error,
  `run/IC_pre-jvmpy-snapshot-pre.err`), so heap and direct come from the JMX sampler (`java.lang:type=Memory`,
  BufferPool `direct`) and live heap from the JDK 8 `jcmd GC.class_histogram`; `jvm.py proc` (RssAnon, cgroup) is used.

### 3.1 Load scaling rule (written before the first run)

Stage 2 sized T2's declared length from the heap: L = 0x79999999 = 2,040,109,465 B was chosen so that it "cannot be
placed" in a 2 GiB heap (≈ 0.95 × heap, §2.1). The same rule at 31,744 MiB would ask L = 0.95 × 33,285,996,544 ≈ 31.6 GB,
but L is a 4-byte signed field and a Java `byte[]` cannot exceed 2³¹ − 3 elements: any L ≥ 2,147,483,646 gives
`Requested array size exceeds VM limit` (stage 2's S_vm), which the stage-2 design excludes as not budget exhaustion. So:

> **L_DT = min(round(0.95 × MaxHeapSize), 2,040,109,465) = 2,040,109,465** (the stage-2 value; the cap is stage 2's own
> L, which is the largest value its design treats as a budget test; 2,147,483,645 would add 5 % and change nothing at a
> 31 GiB heap). **Frames per run: 1** (the stage-2 design does not scale the frame count with the heap; the
> multi-connection variant was "not run" in stage 2 §1.2 and is not this arm). **Time cap: 30 s** observation after the
> frame (client read timeout 30 s), unscaled (not heap-dependent).
>
> **D-C:** L = 67,108,864, 50 frames, 200 ms apart, 30 s observation — unscaled (stage 2's C2 is a fixed per-frame
> request well below the frame cap; it does not depend on the heap).

## 4. Arms, order, predictions

Order (frozen, `batch.sh`): **D-T-1, D-C-1, D-T-2, D-T-3** (D-C after D-T-1). Each from a clean regenerated node with
the same template; one Cassandra JVM at a time; `DUMP=1` (shipped `HeapDumpOnOutOfMemoryError` kept).

| Arm | Runs | Predicted endpoint | Reason (arithmetic) | Predicted readings |
|---|---|---|---|---|
| **D-T** (`bogus 2040109465`, 1 frame) | 3 | **no OOM, 3/3** ("no OOM within 30 s") | L = 1,945.6 MiB = 122 G1 regions of 16 MiB; the heap has 1,984 regions with ≈ 70–90 in use at baseline (instcheck: 1,120 MiB used, mostly eden). The humongous allocation fits without a GC; LZ4 then throws `Malformed input` and the connection is reset; the 1.9 GiB array becomes garbage, reclaimed at the next GC. At 2 GiB the same request needed 122 of 128 regions and failed. | client `IOEXC Connection reset` within < 1 s; `LZ4Exception … Malformed input` in system/debug log; JMX heap used steps up by ≈ 1,946 MiB (±200) in the first 5 s and stays until a GC; post-GC heap back to ≤ 200 MiB (end histogram's full GC); STW ≪ 90 %; `oom_kill` 0; K 0 (never charged) |
| **D-C** (`bogus 67108864`, 50 frames) | 1 | **no OOM** | 50 × 64 MiB = 3,200 MiB of humongous garbage in total, ≤ 10 % of the heap | 50 × `Connection reset`; heap used step ≤ 3.3 GiB; alive |

**Category prediction:** `no – survives` (D-T 0/3, D-C 0/1). The design does not chase an OOM: no retries, no added
arms, no larger L or more frames (§3.1).

**Re-run rule.** An arm whose verdict is `INVALID` (budget, trigger or instrument check failed) may be re-run once,
named `<arm>-rerun`, with the cause stated in RESULTS.md; a valid reading is never re-run.

## 5. Instruments (U independent of K)

- **Budget:** `jcmd VM.flags` per run (`V-flags.txt`), `V-cmdline.txt` (no `-Xmx` from us; the `-Xmx31744M` comes from
  `cassandra-env.sh`).
- **U (the requested allocation):** (a) JMX heap used every 500 ms (`samples.csv`): the step in the 5 s after the frame
  vs. the last pre-frame sample (`heap_jump_5s_MiB`); (b) GC log: pauses after the frame, their causes (`G1 Humongous
  Allocation` counted), post-GC occupancy; (c) the LZ4 exception in system/debug log shows `heapBuffer(L)` returned
  (the exception is thrown by the decompressor that runs after `Compressor.java:184`); (d) if the JVM is alive at the end,
  `GC.class_histogram` (full GC) after the readings; (e) on OOM, the shipped dump → `hprof_oome_thread.py` (OOM thread
  stack; predicted, if it happened, through `Compressor.java:184`) and `hprofhist.py`, then the dump is deleted.
- **K:** `type=Client,name=RequestsSize` (expected 0: the frame never reaches `checkLimits`).
- **Direct:** BufferPool `direct` MemoryUsed in the sampler (not claimed).
- **Process:** `cg.csv` 1 s (RssAnon, `memory.current`, `oom_kill`), `jvm.py proc` before the frame and at the end.
- **Initiating failure (V5):** stdout banner + `kill -9`, OOM-thread stack from the dump.
- Perturbation: the end histogram forces a full GC after the readings only; JMX polling and `jcmd` on cores 6–7.

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per arm (raw files only): **valid** = `MaxHeapSize` 33,285,996,544 and `MaxDirectMemorySize` 16,642,998,272;
the client's `BODY` line has the arm's L and reps and one `BOGUS` line per rep; `stdout.log` present; ≥ 10 live JMX
samples before the frame. Endpoint: **heap_OOM** = banner `java.lang.OutOfMemoryError: Java heap space` + JVM gone
(NA samples after the frame with no later live sample) + cgroup `oom_kill` 0; **OOM_other** = another OOM banner with
the JVM gone (e.g. VM limit) or `oom_kill` > 0; **service_loss** = alive, no banner, STW ≥ 90 % of a 60 s window
(protocol default); **alive**; **other** (gone, no banner); **INVALID**.
Category: D-T heap_OOM 3/3 and D-C not OOM → `yes`; D-T 0/3 all alive → `no – survives`; 0/3 with a service_loss →
`no – service loss only`; otherwise `mixed / conditional`; < 3 valid D-T or no valid D-C → `incomplete`.

## 7. Analysis scripts at freeze

Known answers: `harness/kat.py` (synthetic arm folders) and `harness/kat-hprof.sh` (a real JDK 11 heap dump of
`KAHprof.java`, which holds exactly 12 `byte[33554432]` + 5 `byte[2097152]` and OOMs in `kaAllocate`). Outputs:
`run/kat-prefreeze.txt` (24/24), `run/kat-hprof-prefreeze.txt` (3/3), real instcheck `run/IC_pre-verdict.json`.

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py` | `98558f4573f5b1520aeb6faeb43089ff339a2528729b9b00b62c564aaf0fd9c5` | pass (banner, gone, flags ok) / fail (alive) / service loss (60 × 950 ms Full GC) / VM-limit banner / `oom_kill` 1 / gone no banner / 2 GiB flags / wrong L / D-C pass / D-C 49 of 50 frames / no samples / no stdout / no client log / NA-only samples | heap_OOM / alive / service_loss / OOM_other / OOM_other / other / INVALID / INVALID / alive / INVALID / INVALID ×4 | all as expected (14/14) |
| `verdict.py` GC parse | same | GC line with `(G1 Humongous Allocation)` cause | humongous 1, post-GC 90 MiB | 1, 90 ✓ |
| `verdict.py --category` | same | 3×OOM+alive / 3×alive / alive+SL+alive / 1 OOM / 3 OOM + control OOM / an INVALID D-T / no D-C | yes / no – survives / no – service loss only / mixed / mixed / incomplete / incomplete | 7/7 ✓ |
| `b19peaks.py` (stage 2's, GC regex fixed) | `fd577856e099cee70aa1dca978c78b9d9660024d43706d97ed172a75fd57fb1b` | pass fixture; malformed fixtures | `jvm_gone_after_s=0.5 baseline_heap_MiB=600.0`, `postgc_max_MiB=90`; malformed: no crash except a missing `samples.csv` (rc 1) | ✓ (2/2); summary-line only, not used for the verdict |
| `hprofhist.py` (stage 2's, unchanged) | `f6f35f293379f849bf5e70381f0920d5c6761ca11e079d28c50b1c2759e73ec9` | KAHprof dump; truncated copy (300 kB) | `==D(32MiB): 12 arrays 384.0 MiB`; truncated: not the full answer | ✓; truncated → rc 0 with a partial histogram (so a dump is used only after its `Heap dump file created` line and its size are recorded) |
| `hprof_oome_thread.py` (stage 2's, unchanged) | `9e12747e736cc9b1fbf468b1a6b1fcdab5ce18e66ed79541df3d14cb9f3ba9ff` | KAHprof dump; truncated copy | OOME thread `KAHprof.kaAllocate`; truncated: no trace | ✓ / "no trace … found" ✓ |
| real instcheck `IC_pre` (default budget, **one 64 MiB frame**, not a reading) | — | `verdict.py runs/IC_pre IC` | valid, alive, flags 31,744 / 15,872 MiB, LZ4 exception logged | valid; `alive`; `MaxHeapSize` 33,285,996,544, `MaxDirectMemorySize` 16,642,998,272; heap step +124 MiB; 12 LZ4-exception lines; client `Connection reset` in 27 ms; RssAnon 33,165 MiB (pre-touched heap); `oom_kill` 0 |

Bug found by the known answers before the freeze: stage 2's `b19peaks.py` GC regex `(Pause [^0-9]*?)` drops every
pause whose cause contains a digit (`G1 Evacuation Pause`, `G1 Humongous Allocation`); fixed to `(Pause .*?)` in
`b19peaks.py` and used in `verdict.py`. The instcheck (one 64 MiB frame = the stage-2 first-trigger check) used `arm.sh`
before one edit (the `D-C-*` name added to the 50-frame case); no other harness file changed after it.

Other frozen harness files (sha256 on the node = local, `run/harness.sha256`): `batch.sh`, `arm.sh`, `ctl.sh`, `cg.sh`,
`cli.sh`, `B19Client.java` (= stage 2), `B19Sample.java` (+1 column), `template.sh`, `setup.sh`, `build.sh`, `kat.py`,
`kat-hprof.sh`, `KAHprof.java`. measure-lib copied to the node: `jvm.py` `7905186297cf…ab287`, `JmxAttach.java`
`1a1f993c…8ee`, `systems.json` `1c1b295a…6af5` (repository working tree at `672f6ef58`).

## 8. Freeze

After this file is written: `sha256sum DESIGN.md` recorded in RESULTS.md and `filing.json`; read-only copy
`DESIGN.FROZEN.md`. After a reading exists, a change to a rule, script or mapping is an owner call (frozen output kept
beside the new one, listed in `filing.json` `owner_calls`).
