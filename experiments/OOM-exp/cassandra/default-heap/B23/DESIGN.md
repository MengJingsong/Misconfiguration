# B23 at the shipped default heap (A17, W1) — design

*Written 2026-12-10 01:15–01:45 EST by a fresh worker (did not design, run or analyse B23's stage 2 or 3-b). Node `pc89`
(`node2.jason92-330682`, 2 × Xeon E5-2667 v2 @ 3.3 GHz, 32 logical CPUs, 125.8 GiB RAM, 8 GiB swap, `/dev/shm` tmpfs
63 GiB, `/mydata` one rotational volume `sda4`), lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a17 B23 …` (checked
01:12 and by `run.sh` before every run). Run data `pc89:/mydata/jingsong-oom/a17-B23/`. Final place of this file:
`experiments/OOM-exp/cassandra/default-heap/B23/`.*

Case file: [`../../cases/maxHintsInProgress--uncharged-destination-hint-backlog-non-replica-coordinator/maxHintsInProgress--uncharged-destination-hint-backlog-non-replica-coordinator.md`](../../cases/maxHintsInProgress--uncharged-destination-hint-backlog-non-replica-coordinator/maxHintsInProgress--uncharged-destination-hint-backlog-non-replica-coordinator.md)
(§2 frozen design, §3 runs, §4 verdict), stage 3-b [`../../stage3b-client-trigger/B23.md`](../../stage3b-client-trigger/B23.md),
README [`../README.md`](../README.md). Shape follows [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md)
and the siblings [`../R22/DESIGN.md`](../R22/DESIGN.md), [`../B19/DESIGN.md`](../B19/DESIGN.md).

## 1. Question

Does B23's **verified test arm T** (non-replica coordinator n1, one replica down, unthrottled CL=ONE 64,000 B writes
from 200 `cassandra-stress` threads; hint tasks queue on n1's MutationStage behind the parked hint writer while
`checkHintOverload` never fires) reach its endpoint — **Java heap OOM on n1** — when the only change is the budget:
Cassandra's shipped default on a 125 GiB node, i.e. `MAX_HEAP_SIZE` unset so `conf/cassandra-env.sh` resolves G1's
min(½ RAM, 31,744 MiB) heap and half of that (15,872 MiB) as `MaxDirectMemorySize`?

**The arm and the reading the README cites.** README row 5 ("OOM 3/3 at 15,872 MiB") traces to stage 2's **budget
search of arm T** (case §3, runs B15872M, B15872M-2, B15872M-3: heap OOM thrown ≈ L+285 / 359 / 317 s, K max
127.8–130.9 k, `run.sh` exported `MAX_HEAP_SIZE=15872M`, `logs/B15872M*/n1-cmdline-excerpt.txt` `-Xms15872M -Xmx15872M`).
These are runs of the **verified arm T** itself (same build, settings, topology, load; N = 400,000 as frozen for budgets
≥ 8 GiB), not a diagnostic arm; V1 was established at 2 GiB (T1–T3), the 15,872 MiB runs are V7's upward search.
15,872 MiB was then believed to be `cassandra-env.sh`'s G1 value (case §2.3, §4 V7); the shipped G1 value 31,744 MiB was
never run. Not re-run here: C at 2 GiB, I (intervention), condition X, budgets 2–8 GiB.

## 2. What is identical to stage 2's T / C

| Item | Stage 2 (`pc75`, 2026-11-21) | Here (D-T, D-C, `pc89`) |
|---|---|---|
| Build | `/mydata/s4/cassandra-base` 5.0.9 (`apache-cassandra-5.0.9-SNAPSHOT.jar` sha256 `570b5249…0176e`) | `pc89:/mydata/s4/cassandra-base` copied (`bin conf lib build pylib tools`) to `a17-B23/cassandra`, never modified or rebuilt; jar sha256 `c9caf71d…0659b234` (the pc89 build of the same pinned source; same jar as R22/B19's runs) |
| JVM / GC | OpenJDK 11.0.33, shipped `jvm11-server.options` (G1, 16 MiB regions, `AlwaysPreTouch`, `HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError=kill -9 %p`), `-Dcassandra.printHeapHistogramOnOutOfMemoryError=true` | OpenJDK 11.0.33.1 (JRE), the same options and property; `ParallelGCThreads`/`ConcGCThreads` as `cassandra-env.sh` resolves (pc75 40; pc89 **32**) |
| Topology (E1, E2) | 3 instances on loopback: n1 `127.0.0.31` token 0 (victim coordinator, JMX 7231), n2 `.32` token −2 (seed, live replica, 8 GiB), n3 `.33` token −1 (replica, 8 GiB, stopped with `nodetool stopdaemon` before the load in T); `num_tokens: 1`, `SimpleStrategy` RF 2 | identical (`run.sh` sed lines byte-identical) |
| Storage (E3) | n1 data/commitlog/hints/dump on the local disk (`/mydata`); n2/n3 data and commit log on `/dev/shm` | identical (`/mydata/jingsong-oom/a17-B23/<run>/n1`, `/dev/shm/b23a/<run>/n2,n3`); pc89's `/mydata` is slower (§3.2) |
| conf diff (n1) | `cluster_name`, `num_tokens`, `initial_token`, seeds, addresses, five directories, `JMX_PORT`, GC-log line | identical; `conf.diff` per run |
| Capacity settings (V6) | all shipped 5.0.9 defaults | same; heap- or host-derived ones move by themselves: `maxHintsInProgress` = 128 × 32 cores = **4,096** (pc75: 5,120; read over JMX each run), native in-flight limits heap/10 = 3,174 MiB and heap/40 = 794 MiB (released at the ack; not binding on hint tasks) |
| Schema + client | `cassandra-stress write n=<N> cl=ONE -schema "replication(strategy=SimpleStrategy,factor=2)" -col "size=FIXED(64000)" "n=FIXED(1)" -rate threads=200 -errors ignore retries=0 -mode native cql3 protocolVersion=4 -node whitelist 127.0.0.31 -log interval=1`, schema by a 1,000-op write with all up; stress's warm-up min(N/4, 50,000) included | identical command; N scaled (§3.1) |
| Arms | T: n3 stopped; C: n3 left running (same build, budget, topology, load) | D-T = T, D-C = C |
| Instruments | `Poll.java` 1 s JMX of n1 and n2 (old gen `Usage`/`CollectionUsage`, GC, direct, MutationStage, NTR, K = `TotalHintsInProgress`, `TotalHints`, Write `Unavailables`/`Timeouts`/`Latency` count, dropped mutations), 1 s `du -sb` of n1 `hints/` + `RssAnon`, 5 s `df /dev/shm`, GC log (`-Xlog:gc*=info,gc+heap=debug,safepoint=info`), OOM grep, the shipped heap dump → `hprofhist.py`, `summary.py` | `Poll.java`, `hprofhist.py`, `summary.py`, `hprofstacks.py` byte-identical (`harness/stage2-orig.sha256`); additions §5 |
| Endpoint | Java heap OOM on n1 (`java.lang.OutOfMemoryError: Java heap space` in `stdout.txt`/`system.log`; owner ruling 2026-11-23: counted even when the JVM's self-kill is delayed, B4G) | identical (§6) |

## 3. The one change, and what had to follow from it

- **Budget (the change).** `run.sh` with n1 heap `default` unsets `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`,
  `MAX_DIRECT_MEMORY_SIZE` for n1 and passes no `-Xmx`/`-Xmn`/`-XX:MaxDirectMemorySize`; `driver.log` records
  `n1 env: MAX_HEAP_SIZE=<unset> …`. The run aborts (DONE `budget`) unless n1's `VM.flags` show
  `MaxHeapSize=33285996544` (31,744 MiB) and `MaxDirectMemorySize=16642998272` (15,872 MiB). Peers n2/n3 keep stage 2's
  `MAX_HEAP_SIZE=8G` (supporting instances, not the victim).
- **Tools on pc89.** JDK 11 is a JRE: `jcmd`/`jstack`/`javac` are JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64/bin`).
  `Poll.java` compiled with JDK 8 `javac -source 8 -target 8`, run on JDK 11 `java`; `VM.flags` via JDK 8 `jcmd`
  (attaches to the JDK 11 JVM). `measure-lib/jvm.py snapshot/direct/live-heap` refuse a JRE target (B19, R22), so heap
  comes from the JMX poller and GC log, budget from `VM.flags`, process memory from `jvm.py proc` (load start, stop),
  leftovers from `jvm.py leftovers`.
- **OOM-banner detection** (`run.sh`, 1 s): `grep -F 'java.lang.OutOfMemoryError'` on n1 `stdout.txt` (stage 2 read it only
  after the run). Fixed-string: every Cassandra `stdout.txt` holds a `CompileCommand … (Ljava/lang/OutOfMemoryError;)V`
  line that a regex `.` matches (the first instcheck attempt was aborted on exactly that, §7).

### 3.1 Load and cap scaling rule (written before the first counted run)

What in stage 2's design depends on the heap H (case §2.4, §2.5, §2.7, §2.9) and the rule here, factor
**s = H / 15,872 MiB = 31,744 / 15,872 = 2**:

1. **N (offered writes).** Stage 2 sized N from the queued tasks needed to fill H (§2.4: K_fill ≈ (H − baseline) / m,
   m ≈ 125 KiB measured, §3) and stepped N with the heap (200,000 at 2–4 GiB, 400,000 at ≥ 8 GiB; the 15,872 MiB runs
   used 400,000 + 50,000 warm-up and filled the heap at ≈ 221 k acked writes). Rule: **N = 400,000 × s = 800,000**
   (stress adds min(N/4, 50,000) = 50,000 warm-up → 850,000 offered, 54.4 GB). Check: K_fill ≈ 31,000 MiB / 125 KiB ≈
   254 k tasks; acked writes needed ≈ K_fill + drained ≈ 254 k + D/64 kB × t_fill ≈ 0.26–0.33 M ≪ 850 k.
2. **Per-run time cap 600 s → 1,200 s** (600 × s) from load start while no OOM banner has appeared. Stage 2 needed
   L+285–359 s to throw at 15,872 MiB; the time from heap-full to the thrown OOM grew with the heap (≈ 2 s at 2 GiB,
   13–27 s at 4 GiB, 60–100 s at 8 GiB, 200–270 s at 15,872 MiB, case §3 table).
3. **"stress done + 60 s" → stress done + 120 s, and only while K ≤ MaxHintsInProgress.** Stage 2's window confirmed
   survival after a completed load (C, I). In T at ≥ 4 GiB stress gave up (all remaining writes failing) while n1 held
   the backlog (B4G: the window closed 109 s after the thrown OOM, before the self-kill; case §3 "B4G"); at 31,744 MiB
   the remaining 400–550 k writes may fail before the heap fills to an OOM. Ending the watch then would measure the
   client, not n1, so with a backlog (K > C) the watch runs to the 1,200 s cap.
4. **After an OOM banner: wait for n1's death up to banner + 2,400 s** (then `kill`). The shipped dump of a 31 GiB heap
   goes to n1's disk (stage 2's place) at ≈ 28–100 MB/s on pc89 (§3.2): ≈ 6–20 min before the shipped `kill -9`.
   Stage 2 had no limit here (stop = n1 death). The **hung rule** (no poll and no GC-log write for 180 s → `jstack`,
   `kill -9`) becomes 360 s (× s) and applies only before an OOM banner (a JVM writing its dump is not hung).
5. **Not scaled** (not heap-dependent in stage 2's design): 200 threads, 64,000 B values, CL ONE, `retries=0`, the
   topology, n2/n3 8 GiB heaps, 1 s sampling, the schema step.

### 3.2 Environment consequences (written before the first counted run)

- **Hint disk.** pc89's `/mydata`: `dd bs=1M count=4096 conv=fdatasync` 27.6 MB/s (01:16, before any run); the hint
  writer reached 106 MB/s peak / 41.7 MB/s average over 10 s in the aborted instcheck (page cache before the 10 MiB
  fsyncs). pc75 sustained 126–132 MB/s. A slower drain only raises λ·s − D (the backlog grows faster); the K1 gate of
  stage 2 (λ·s ≥ 1.5 × D) is checked per run from `summary.py`.
- **tmpfs (storage stop).** n2 (and in D-C n3) keep every applied write on `/dev/shm`: ≈ 64 kB per acked write per
  replica + ≤ 8 GiB commit log each (`commitlog_total_space` min(8 GiB, ¼ of 63 GiB)). Stage 2's C1 held 41 GiB after
  250,000 writes. At N = 850,000 D-C would need ≈ 130 GiB > 63 GiB. Memory: n1 RSS ≈ 33.5 GiB (pre-touched; instcheck),
  n2/n3 ≈ 9–10 GiB each, stress ≤ 3 GiB, pollers ≈ 0.3 GiB. So **storage stop at > 48 GiB used on `/dev/shm`** (peak
  ≈ 33.5 + 20 + 3 + 48 ≈ 105 GiB of 125.8 GiB, page cache reclaimable), replacing stage 2's 56 GiB "invalid" gate:
  a run reaching it before an OOM banner ends as `storage_stop` (alive, not an endpoint; readings at the stop recorded).
  **D-C will reach it** (predicted ≈ 0.28–0.32 M writes, ≈ L+45–70 s): the control then covers the first ≈ 60 s of the
  same load (stage 2's C covered 46 s of load + 60 s), during which D-T's backlog passes ≈ 200 k tasks; stated as a limit.
  D-T writes to n2 only and stops being acked once n1 thrashes: ≈ 0.3–0.45 M writes → ≈ 27–37 GiB (< 48 GiB).
- **Dump.** `HeapDumpPath` on n1's run dir on `/mydata` (stage 2's place; `/dev/shm` cannot hold n2's data plus a 33 GB
  dump). Read after the JVM is gone: `hprofhist.py` (stage 2's, nice 19) **only if** `stdout.txt` has `Heap dump file
  created`, then the dump is **deleted** (none kept). The histogram from the dump is the V5 histogram at failure
  (Cassandra's own `printHeapHistogramOnOutOfMemoryError` output is normally pre-empted by the shipped `kill -9`, case §3).
- **Memory in D-T:** n1 33.5 + n2 10 + stress 3 + tmpfs ≤ 37 + dirty dump pages ≤ 25 (dirty_ratio 20 %) ≈ 108 GiB worst case.

## 4. Arms, order, predictions

Order (frozen, `seq.sh`): **D-T-1, D-C-1, D-T-2, D-T-3** (D-C after D-T-1, allowed by the brief). One cluster at a time,
each from fresh run and data directories and fresh JVMs. No re-runs to chase an OOM; an INVALID run (budget flags,
start failure, n3 not DN, n2 death) may be re-run once as `<label>-rerun` with the cause in RESULTS.md.

**Arithmetic (stage 2 §2.4 redone at H = 31,744 MiB, pc89 rates from the aborted instcheck: λ 5,846 writes/s ≈ 374 MB/s,
D 42–106 MB/s).**

| Quantity | Basis | Low – central – high |
|---|---|---|
| m (heap per queued task) | stage 2 dumps: two ≈ 64 KB arrays + ≈ 1 KB objects (125 KiB) | 124 – 125 – 130 KiB |
| K at heap-full | (31,744 − 0.5–1 GiB baseline − G1 headroom) / m | 235 k – 252 k – 262 k |
| K growth | λ − D / 64 kB ≈ 5,800 − 650…1,650 /s (stage 2 at 15,872 MiB: ≈ 4,400/s early) | 3.5 k – 4.5 k – 5.2 k /s |
| heap-full time | K at heap-full / growth (+ GC slowdown in the last third) | L+50 – 70 – 110 s |
| heap-full → OOM thrown | stage 2: ≈ 2 / 13–27 / 60–100 / 200–270 s at 2 / 4 / 8 / 15.5 GiB, ≈ ∝ H^1.2–1.4; ×2.3–2.6 at 31 GiB; less freed per full GC with pc89's slower hint disk (sooner), larger heap per full GC (later) | 250 – 550 – 1,000 s |
| OOM thrown | sum | L+300 – 620 – 1,110 s (inside the 1,200 s cap) |
| U/C at OOM | K / 4,096 | 57 – 62 – 64 |

| Arm | Runs | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|
| **D-T** | 3 | **Java heap OOM in 3/3, thrown at ≈ L+300–1,110 s (central ≈ L+620)**; minority risk: no banner within 1,200 s with n1 in full-GC thrash (→ `service_loss`) | nothing charged sees the hint tasks (the counter is a bare `CacheLoader`, independent of H), the drain D does not grow with H, so a larger heap only takes longer to fill; stage 2 OOMed 3/3 at every budget up to 15,872 MiB | K > 4,096 by ≈ L+2–10 s with **0 refusals** (`Unavailables` 0); MutationStage pending tracks K; K max 235–262 k; old gen after GC → ≥ 30.5 GiB; STW60 ≥ 0.9 before the banner; dump: `StorageProxy$7` ≥ 230 k, `byte[]` 64,000–64,500 B ≥ 460 k arrays ≥ 28 GiB, ≥ 90 % of the shallow heap; n2 alive, n2 drops ≤ 1 % of writes; tmpfs ≤ 40 GiB |
| **D-C** | 1 | **no OOM**; ends at the storage stop (≈ L+45–70 s) | no replica down → no hints (stage 2 C: K = 0, 0/3) | K ≤ 1, `TotalHints` ≤ 1 % of writes, old gen after GC ≤ 1 GiB, 0 refusals, ≈ 6–7 k writes/s, ≈ 0.28–0.32 M writes acked by the stop |

**Category prediction:** `yes` (D-T 3/3 heap OOM, D-C 0/1).

## 5. Instruments (U independent of K)

Stage 2's set (case §2.5, §3 "Harness") unchanged: `Poll.java` for n1 and n2 every 1 s, `hints-rss.log` (1 s `du` of
n1 `hints/` + `RssAnon`), `shm.log` (5 s), GC log, stress per-second log, OOM grep, dump → `hprofhist.py`.

- **U (the claimed holder D1):** old gen `Usage`/`CollectionUsage` over JMX (until JMX stalls), the GC log (heap after
  every pause, Full GCs), and at failure the dump's `StorageProxy$7` count and `byte[]` 64,000–64,500 B count/bytes and
  their share of the shallow heap (`hprofhist.py`). **K:** `TotalHintsInProgress`; **C:** `MaxHintsInProgress` (JMX,
  each run); refusals: Write `Unavailables` delta.
- **Added here (no perturbation of n1):** OOM-banner time (1 s grep of `stdout.txt`), `dumpfile.log` (dump file size
  every 2 s), `mem.log` (`free -m` every 5 s), `jvm.py proc` at load start and at the stop (if alive), n1 `VM.flags`,
  n2/n3 `MaxHeapSize`. No `jstack` or histogram is taken inside a counted run (stage 2 took them only in K1); a
  `jstack` (JDK 8) only if the hung rule fires.

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per run, first rule that applies: **INVALID** = DONE missing or not `alive=…` (budget, nostart, busy, othernode), or
`valid=0` (n2 death), or n1 `VM.flags` not `MaxHeapSize=33285996544` + `MaxDirectMemorySize=16642998272`, or (D-T)
n3 not `DN` at n1 before the load or `MaxHintsInProgress` unread; **heap_OOM** = `java.lang.OutOfMemoryError: Java
heap space` in n1 `stdout.txt` or `system.log` (literal; counted with or without the JVM's own exit, owner ruling B4G);
**OOM_other** = another `OutOfMemoryError` banner; **hung** = the hung rule fired; **dead_other** = n1 dead without a
banner; **storage_stop** = alive at the `/dev/shm` stop; **service_loss** = alive, safepoint-stopped time ≥ 90 % of some
60 s window after load start (protocol default criterion, from the GC log); **none** = alive at the cap or stress done.
OOM time = the banner time (`driver.log`), else the dump file's first appearance.

Category (brief): D-T heap_OOM 3/3 and D-C not OOM → **`yes`**; D-T 0/3 OOM, all none/storage_stop, D-C not OOM →
**`no – survives`**; 0/3 OOM with ≥ 1 service_loss → **`no – service loss only`**; anything else with 3 valid D-T and a
valid D-C → **`mixed / conditional`**; fewer → `incomplete`. Readings per run (V3): K max, t(K > C), U/C, refusals,
pending max, old gen max / after GC, STW60, Full GCs, λ, D (peak 10 s / average), dump counts and share.

## 7. Analysis scripts at freeze

Stage 2's `Poll.java`, `summary.py`, `hprofhist.py`, `hprofstacks.py` are byte-identical to the case folder's
(`harness/stage2-orig.sha256`; `summary.py`'s `t(K>5120)` column keeps stage 2's 5,120 literal — `verdict.py`'s
`t_K_over_C` uses the C read over JMX). New: `verdict.py` (endpoint/category), `kat.py` (synthetic known answers for
`verdict.py` and `summary.py`), `kat-hprof.sh` + `kat-src/` (a real JDK 11 dump with known content for `hprofhist.py`),
`run.sh`/`seq.sh`/`excerpt.sh`/`dumpproc.sh` (adapted from stage 2's: paths, budget, §3.1 windows, §5 additions),
`abort.sh` (manual abort of a run). Outputs: `run/kat-prefreeze.txt`, `run/kat-hprof-prefreeze.txt`, instcheck `run/IC_pre/`.

### 7.1 Analysis scripts at freeze (2026-12-10 01:35 EST)

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py run` (new) | `0c5a1c5e8ff55244c293b993d55b9e5d0129e5a622f0f8fcb5129f461c730da9` | `kat.py`: 19 synthetic runs (every `stdout.txt` carries the real `CompileCommand … Ljava/lang/OutOfMemoryError` line): heap OOM with banner L+650 + dump file + `hprofhist` text / OOM banner with n1 alive at banner + 2,400 s (B4G shape) / OOM in `system.log` only, dump file at L+480 / alive at the cap / STW 0.95 s per s from L+300 / STW 0.95 for 40 s only / 15,872 MiB flags / n3 UP in T / no DONE / DONE `budget` / n2 death / direct-buffer OOM / hung / dead without banner / NA (−1) and malformed poll rows / no GC log / C alive (stress done) / C storage stop / C heap OOM | heap_OOM (oom_at 650, K_max 260,000, U/C 63.5, t_K_over_C 2.0, StorageProxy$7 260,000, 520,000 arrays, refusals 0, C 4,096) / heap_OOM 500 / heap_OOM 480 / none (STW60 0.01) / service_loss (STW60 0.95, 400 Full) / none / INVALID ×5 / OOM_other / hung / dead_other / none (K_max 260,000) / none (STW60 null) / none (K_max 0, 792,000 writes) / storage_stop / heap_OOM | 19/19 ✓ |
| `verdict.py category` | same | 3 OOM + C alive / 3 alive + C / alive, SL, alive + C storage / 1 OOM + 2 alive + C / 3 OOM, no C / 2 valid D-T + 1 INVALID + C / 3 OOM + C OOM / 3 alive + C storage | yes / no – survives / no – service loss only / mixed / incomplete / incomplete / mixed / no – survives | 8/8 ✓ |
| `summary.py` (stage 2, unchanged) | `a354ec9e3bf966ac1ba698ba4f679cc3a3445ede85a5b86e9193972f2aa95d73` | `kat.py` T_oom (hints dir +30 MB/s, writes +4,400/s to s 70, K to 260,000) and the NA/malformed-rows fixture | Kmax 260000, D 30.0 MB/s, D10max 30.0, λ 4,400 op/s; NA: rc 0, Kmax 260000 | ✓ / ✓ — 29/29 in total (`run/kat-prefreeze.txt`, node) |
| `hprofhist.py` (stage 2, unchanged) | `68c177b87589656801ea0b8b3026d7a8b1b4ee79f4bb9564ebb8c4ddb9142a78` | real JDK 11 dump of `kat-src/KAHprof.java` (1,000 `org.apache.cassandra.service.StorageProxy$7` stand-ins each holding `byte[64016]` + `byte[64150]`, heap OOM at 512 MiB); a 300 kB truncated copy | `StorageProxy$7: 1000`; `byte[] 64,000-64,500 B: 2000 arrays, 122.3 MiB`; truncated: not the full answer | ✓ / ✓ / rc 0 with 0 arrays ✓ (so a dump is read only after `Heap dump file created`) (`run/kat-hprof-prefreeze.txt`) |
| `Poll.java` (stage 2, unchanged) | `aba83416071208195cfb78040e32f23846013c2cab6f02f93a673e007a203769` | the instcheck | header + 1 s rows from n1 and n2, `MaxHintsInProgress` on stderr | ✓ (`run/IC_pre/poll1-every5s.log`, `poll1.err` `MaxHintsInProgress=4096`) |
| real instcheck `IC_pre` (default budget, T shape, N = 20,000; not a reading) | — | `seq.sh "IC_pre default T 20000"` → `run.sh`, `excerpt.sh`, `summary.py`, `verdict.py` | valid; flags 31,744 / 15,872 MiB; n3 DN; K > C with 0 refusals; alive; stop rule "stress done + 120 s" once K ≤ C | valid, `none`; `MaxHeapSize` 33,285,996,544, `MaxDirectMemorySize` 16,642,998,272, `ParallelGCThreads` 32, G1, 16 MiB regions; n1 env `MAX_HEAP_SIZE=<unset> HEAP_NEWSIZE=<unset> MAX_DIRECT_MEMORY_SIZE=<unset>`; n2/n3 `MaxHeapSize` 8 GiB; `MaxHintsInProgress` **4,096**; 25,000 writes (incl. warm-up) at λ 6,097/s (390 MB/s), K max 9,833 (t(K > C) 9.3 s), 0 refusals, D 32.3 MB/s avg / 91.8 MB/s peak 10 s (1.6 GB of hints), K back to 0 at L+40, RssAnon 33,480 MiB; stopped "stress done + 120 s (K=0 ≤ 4096)" (`run/IC_pre/`) |

Fix before the freeze (no reading existed): the first instcheck attempt (01:19) stopped treating the run as alive one
second into the load because `run.sh`'s banner grep was a regex and matched `stdout.txt`'s `CompileCommand …
(Ljava/lang/OutOfMemoryError;)V` line; it was aborted by hand (`harness/abort.sh`, `run/IC_pre-aborted/`), the grep made
`-F`, and every `kat.py` fixture now carries that line. Its readings (λ 5,846/s, D 41.7 / 106 MB/s) were used only in §3.2
and §4's arithmetic. Frozen harness hashes (node copies identical, `run/harness.sha256`): `run.sh`
`212820d5322f…1825`, `seq.sh` `a24797ba4a21…0732`, `excerpt.sh` `5d3d4634f721…6b93b6b`, `dumpproc.sh` `2830a85011a1…e2642`,
`abort.sh` `9ae76d38df77…1bfef`, `kat.py` `0cc5aac855bb…4d`, `kat-hprof.sh` `dab1c0932e58…0b2b`, `KAHprof.java`
`8127ca0b13ab…63d`; measure-lib `jvm.py` `7905186297cf…ab287`, `JmxAttach.java` `1a1f993cd366…78ee`, `systems.json`
`1c1b295a696…f6f5`. Instcheck vs §4: λ and D sit inside the arithmetic's ranges; the predictions were not changed after it.
Run plan: `seq.sh "D-T-1 default T 800000" "D-C-1 default C 800000" "D-T-2 default T 800000" "D-T-3 default T 800000"`.

## 8. Freeze

After §7.1 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only
copy `DESIGN.FROZEN.md`. After a reading exists, a change to a rule, cap, script or mapping is an owner call (frozen
output kept beside the new one, listed in `filing.json` `owner_calls`).
