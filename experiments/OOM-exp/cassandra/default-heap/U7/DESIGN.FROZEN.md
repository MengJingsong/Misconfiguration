# U7 at the shipped default heap (A11 batch B, W1) — design

*Written 2026-12-17 22:45–23:20 EST by a fresh worker (did not design, run or analyse U7's stage 2). Node `pc75`
(`node3.jason92-326665`, Intel Xeon E5-2660 v2, 40 logical CPUs, MemTotal 131,943,324 kB = 125 GiB, 8 GiB swap, `/mydata`
691 G free on one rotational RAID volume `sda`), lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 U7 (A11 default-heap
batch B; node pc75; 2026-12-17T22:41:29-05:00)` (checked 22:44; `run.sh`, `seq.sh` and `setup.sh` refuse to start unless
it names U7). Run data `pc75:/mydata/jingsong-oom/a11-U7/`. Final place of this file:
`experiments/OOM-exp/cassandra/default-heap/U7/`.*

Case file: [`../../cases/in_select_cartesian_product--modification-IN-product-row-build/in_select_cartesian_product--modification-IN-product-row-build.md`](../../cases/in_select_cartesian_product--modification-IN-product-row-build/in_select_cartesian_product--modification-IN-product-row-build.md)
(below `case.md`: §2 frozen design, §3 runs, §4 verdict; excerpts in its `logs/<run>/`); stage 3-b
[`../../stage3b-client-trigger/U7.md`](../../stage3b-client-trigger/U7.md) (not needed for this arm: it changes the
authorizer); paper check of 2026-12-17 (coordinator's file `a11-batchB/paper-check/U7.md`, below `PC`; an input, verified
below). Shape follows [`../U17/DESIGN.md`](../U17/DESIGN.md) and [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does U7's **verified test arm T** — one prepared `UPDATE u7.t SET v = ? WHERE k IN ? AND c IN ?` whose bound lists make
the coordinator build all P × Q rows on one Native-Transport-Requests thread before any mutation exists — reach its
endpoint **`java.lang.OutOfMemoryError: Java heap space`** when the only changes are the budget (Cassandra's shipped
default on a 125 GiB node: `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE` unset, so `conf/cassandra-env.sh:51-68`
resolves G1's min(½ RAM, 31,744 MiB) heap and 15,872 MiB direct) and the load scaled to that budget?

**The reading so far, traced.** No U7 run at 31,744 MiB exists: stage 2's `BA` (auto heap) was skipped by its §2.7 rule
(`case.md:438`). `_INDEX.md:141` gives "largest failing heap 4 GiB": that is stage 2's **search arm S**
(P 40,000 × Q 20,000, 480 KB) at 4 GiB (B4, R-1, R-2, 3/3; `case.md:427`, `:434-435`), not the verified test arm T
(P 2,000 × Q 20,000, 176 KB) at 2 GiB (T-1..3, 3/3; `case.md:418-420`). The same S request at 8 and 16 GiB ended in GC
service loss without an OOM within the 10- and 25-min caps (B8b, B16; `case.md:429`, `:431`). V1 at the verified
budget is T-1..3 at 2 GiB. Stage 2 ran on `ms0625` (aarch64 m400, 8 cores); this node is x86-64: these runs are **not
pooled** with stage 2's readings (`case.md:194`).

## 2. What is identical to stage 2's T / L (+ M)

| Item | Stage 2 (`ms0625`, 2026-11-18) | Here (D-T, D-C, `pc75`) |
|---|---|---|
| Build | `cp -a /mydata/s4/cassandra-base` (5.0.9-SNAPSHOT), no patch | `cp -a pc75:/mydata/s4/cassandra-base` → `a11-U7/cassandra`, never modified; jar sha256 `570b5249d9b9…bea90176e` (pc75's build of the pinned source; the jar of stage 2 U17's pc75 runs) (`run/setup.txt`) |
| conf | shipped `conf/` unchanged; md5 yaml `714ee9bf…`, jvm11 `fbad82a8…`, env `8be0588e…`, jvm-server `26a957bf…` (`case.md:162-165`) | **identical md5s** (`run/setup.txt`); data, commit log, hints under the copy's `data/` (shipped default paths), as stage 2 |
| JVM / GC | OpenJDK 11.0.33 (aarch64), shipped G1 options (16 MiB regions, `G1NewSizePercent=50`, `MaxGCPauseMillis=300`, IHOP 70), `AlwaysPreTouch`, `OnOutOfMemoryError=kill -9 %p`; `-XX:-HeapDumpOnOutOfMemoryError` in the ≥ 8 GiB search arms | OpenJDK 11.0.33 (x86-64, full JDK: `jcmd`, `javac` 11), same options; `-XX:-HeapDumpOnOutOfMemoryError` as stage 2's ≥ 8 GiB arms (§3.2) |
| Process | `ulimit -n 100000`; `systemd-run --user --scope -p MemorySwapMax=0`, no `MemoryMax`; linger on | identical (linger enabled for the session, disabled at the end) |
| Topology, schema | one node 127.0.0.1, RF 1, `u7.t (k int, c int, v int, PRIMARY KEY (k, c))`, shipped `AllowAllAuthenticator` (every client a superuser; guardrails skipped) | identical (`u7.py ddl`) |
| Capacity settings (V6) | all shipped (case §2.3: guardrail −1/−1, `max_mutation_size` 16 MiB, message 16 MiB, in-flight heap/10, heap/40, NTR 128, memtable heap/4, `write_request_timeout` 2 s, `native_transport_timeout` 12 s) | same file; heap-derived values move by themselves, read from `system_views.settings` (instcheck `IC-1/settings.txt`): in-flight 3,328,599,654 B / per IP 832,149,913 B, `memtable_heap_space` 7,936 MiB; the rest as stage 2 |
| Client | `u7.py` (bundled driver 3.29.0, protocol v4, one connection, prepared, CL ONE, `timeout=1800`) | **byte-identical except the tree path** (`TREE`, line 12; `harness/stage2-orig.sha256`) |
| Runner | `run.sh`: pre-flight, start, `VM.flags`, settings, DDL, monitors, 20 s baseline, steps in order; a client that loses its connection does not end a step (amendment 2); OOM endpoint = OOM line (no dump) then 30 s, stop (amendment 3); counts after a step that ends | adapted (`harness/run.sh`, header lists each change; §7) |
| Instruments | `monitor.sh`: `GC.heap_info` + RssAnon 2 s, `Thread.print` 5 s (`threadtop.py`), `Jmx.java` 2 s (RequestsSize, Paused, memtable, MutationStage, NTR, direct, heap), df 10 s; one forced `GC.class_histogram` at the first sample ≥ 75 % used (no-dump runs); `summarize.py` | **byte-identical** (`monitor.sh`, `threadtop.py`, `Jmx.java`, `summarize.py`); additions §5 |
| Endpoint | `Java heap space` OOM; service loss (≥ 90 % STW over ≥ 60 s) recorded separately | identical; plus the owner's 2026-12-10 VM-limit ruling (§6) |

## 3. The one change, and what had to follow from it

### 3.1 Budget (the change)

`run.sh <rid> base auto …` starts `bin/cassandra` under `env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE`
and passes no `-Xmx/-Xmn/-XX:MaxDirectMemorySize` (`run.meta`). On pc75 `cassandra-env.sh` computes ½ × 128,850 MiB =
64,425 MiB > 31,744 MiB → heap 31,744 MiB, direct 15,872 MiB. Budget gate: the run is **INVALID** unless `jcmd VM.flags`
shows `MaxHeapSize=33285996544` and `MaxDirectMemorySize=16642998272`. Instcheck IC-1 (22:50 EST): both present,
G1, 16 MiB regions, `AlwaysPreTouch`, `-HeapDumpOnOutOfMemoryError`; RssAnon 33.3 GiB after pre-touch
(`run/IC-1/vm-flags-excerpt.txt`, `summary.txt`). pc75 has a full JDK 11, so `jcmd` and measure-lib `jvm.py` attach
directly (no JDK 8 fall-back needed; IC-1 `snap-base.json` read live heap 68.1 MB and BufferPool direct 50.3 MB).

### 3.2 Load scaling rule (frozen before the first counted run)

**What holds the memory** (case §2.1, `ModificationStatement.java:745-750`, `:790-816`): all P × Q rows of the request in
P `PartitionUpdate.Builder`s at once; held heap U ≈ B + r × rows_built, rows_built ≤ P × Q. Nothing else in T's path
depends on the heap: the request size is ≈ 8 B per bound value (wire), the guardrail is off, `max_mutation_size` and the
timeouts act only after the build (`PC` §3; verified: `case.md:146-152`, stage 2 B16 built for 1,220 s with memtable 0 and
MutationStage 0). So the only quantity to scale is the number of rows, and only through P (Q = 20,000 kept, as every
stage-2 UPDATE arm did; the per-key structure and the per-mutation size ≈ 0.3 MB stay as in T).

**The threshold.** Rows that fill a heap H: N_fill(H) = (H − B) / r. At 2 GiB this predicts (2,048 − 75) MiB / 110.6 B
= 1.871 × 10⁷ against the measured rows at OOM 1.882–1.884 × 10⁷ (T-1..3 histograms, `case.md:418-420`: +0.7 %),
with B = 75 MiB (T-1..3 baseline after-GC 80 / 65 / 79 MiB, `logs/T-*/summary.txt`) and r = 110.6 B/row (B8, B8b, B16
histograms; T 109.6–110.4 B, `case.md:418-431`). **T's margin** over its threshold: k_T = 4 × 10⁷ / 1.883 × 10⁷ = 2.124
(mean of T-1..3's rows at OOM).

**Rule (r cancels):** s(H) = (H − B) / (2,048 − B), B = 75 MiB; every stage-2 P is multiplied by s and rounded up; Q is
unchanged; the matched-wire control M keeps its role (same wire bytes as the test) by Q_M = P_T(H) + Q − 1.

| Arm (stage 2 at 2 GiB) | Stage-2 shape | Here, H = 31,744 MiB, s = 31,669 / 1,973 = **16.051** | Rows | vs N_fill(31,744) = 3.0025 × 10⁸ |
|---|---|---|---|---|
| T → **D-T** | update P 2,000 × Q 20,000 (176,054 B wire) | update **P 32,103** × Q 20,000 (wire est. 416,878 B) | 6.421 × 10⁸ | k = 2.138 (T: 2.124) |
| L → **D-C** step 1 | update 100 × 20,000 (2 × 10⁶ rows, 10.3 % of the heap's row capacity) | update **P 1,606** × Q 20,000 | 3.212 × 10⁷ | 0.107 (L: 0.106) |
| M → **D-C** step 2 | update 1 × 21,999 (= T's wire bytes) | update **1 × 52,102** (= D-T's wire bytes, K0 100,000) | 52,102 | ≈ 0 |

Checks: the D-T body (≈ 417 KB) is 2.5 % of the 16 MiB message limit and 0.05 % of the 832 MB per-IP in-flight limit
(no pause, no refusal, as in T); the D-T build can never finish (6.4 × 10⁸ rows ≈ 66 GiB > heap), so k matters only by
being > 1, as in T. **Where I differ from the paper check:** `PC` §4 proposes sending stage 2's S request unchanged
(40,000 × 20,000, k = 2.66); the brief asks for T's margin, so P = 32,103 (k = 2.14) is frozen instead (both are
"never completes"; S was a search arm, not the verified arm). `PC`'s control P ≈ 1,550 scales by H / 2,048 instead of
(H − B) / (2,048 − B) (3.5 % apart); `PC` keeps M at 1 × 21,999, which no longer matches the test's wire bytes, so M is
scaled here. `PC`'s N_fill ≈ 3.0 × 10⁸ and r = 110.6 B are confirmed against the case file.

### 3.3 Time cap and hold (frozen)

Stage 2's per-run cap from the first send was 600 s at 2–8 GiB and **1,500 s at 16 GiB and at the auto heap**
(`case.md:247-248`; `run.sh` `CAP=1500` for `16G|auto`). Scaling stage 2's 2 GiB cap linearly with the heap
(600 s × s ≈ 9,600 s per run) does not fit the brief's 4–6 h for 3 + 1 runs. Rule used: **CAP = 3,600 s after the first
send** = 2.4 × stage 2's own cap for this budget, as the coordinator's note asks ("≥ 3,600 s"). Reason: at 16 GiB
(m400) the heap filled in ≈ 5 min and full GCs then took ≈ 24 s each (B16 `gc-tail.txt`); at 31,744 MiB the fill alone
may take 5–15 min, so 1,500 s would leave the last-region squeeze, where the 4 GiB OOMs came (R-1 +7.0 min, R-2 +9.0 min,
13–77 full GCs), only a few full GCs. The result is also reported at 1,500 s (stage 2's cap: `oom_by_1500`, `mark1500`).
A run that reaches 3,600 s without the endpoint is "no OOM within 3,600 s" (brief), recorded with what the node reached.
The client's own `timeout=1800` is unchanged (stage 2); by amendment 2 a client that times out or loses its connection
does not end the step.

**D-C hold: 900 s after the first send.** Stage 2's L run ended after its steps and the counts. At 31,744 MiB the L step's
1,606 mutations are applied after the coordinator answers (a 2 s `WriteTimeout` in stage 2 L), so the daemon is kept up,
watching for the endpoint, until first send + 900 s (`HOLD`, ≥ 1.5 × stage 2's 600 s cap for L). This only lengthens the
observation; the load is the scaled L + M.

### 3.4 Environment consequences

- **Memory.** Victim RssAnon ≈ 33.3 GiB from start (pre-touched heap, IC-1), + direct in use ≈ 50 MB (IC-1 BufferPool;
  15,872 MiB limit) + metaspace/threads < 1 GiB; client (Python, one 417 KB request) < 0.3 GiB; `Jmx.java` poller and
  `jcmd`s < 0.5 GiB: < 36 GiB of 125 GiB, swap off for the victim (`MemorySwapMax=0`). No other JVM runs (`run.sh` refuses
  if a `CassandraDaemon` runs or ports 7000/7199/9042 are busy). No peers (one node).
- **Disk.** No dump; D-C writes ≈ 3.2 × 10⁷ rows (≈ 0.5–1 GB commit log + flushes) to the rotational volume; disk guard
  stops a run below 20 GiB free (691 G free).
- **Dump: off** (`-XX:-HeapDumpOnOutOfMemoryError`), as stage 2's ≥ 8 GiB arms. V5 instead: the OOM line and its
  thread/stack in `system.log` (Cassandra's `JVMStabilityInspector` logs it), the stage-2 forced histogram at 75 % used,
  non-forcing `-all` histograms every 900 s after it, right after an OOM line (if alive) and at the stop (§5).

## 4. Arms, order, predictions

Order (frozen, `run/list-main.txt` for `seq.sh`): **D-T-1, D-C-1, D-T-2, D-T-3** (D-C after D-T-1, allowed by the brief).
Each from a clean start (fresh `data/` and `logs/`, new JVM). No re-runs to chase an OOM; an INVALID run (budget gate,
start failure, DDL) may be re-run once as `<rid>-rerun`, with the cause in RESULTS.md. Cut-off: no run starts at or after
03:30 EST (`seq.sh CUT`; start + ≈ 5 h). Time per D-T ≈ 65 min, D-C ≈ 17 min.

| Arm | Steps (`kind:P:Q:K0`) | CAP / HOLD | Runs | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|---|---|
| **D-T** | `update:32103:20000:0` | 3,600 s / – | 3 | **GC service loss in 3/3** (≥ 90 % STW over ≥ 60 s from the heap fill, ≈ +5–15 min, to the cap); **heap OOM by 3,600 s in 0–1 of 3** (most likely 0); no OOM by 1,500 s | the build cannot finish (k = 2.14); every allocation is small (≤ 128 KiB row arrays, `PC` §2, so no humongous step); stage 2 moved from OOM at 4 GiB to service loss at 8/16 GiB as full GCs lengthened and the per-GC creep stalled 52/31 MiB short; the A17 slow-creep cases at this budget (U17, B23, R20) ended in service loss | NTR thread in `addUpdateForKey` / `BTreeRow$Builder.build` / `addUpdates` / `addCell` in the thread samples; at-75 % histogram `BTreeRow` ≈ `BufferCell` ≈ `Object[]` ≈ 2.0–2.2 × 10⁸, 110–111 B/row; after-Full live ≥ 31,600 MiB from the fill, headroom ≤ 100 MiB; K (RequestsSize) ≈ 417 KB throughout; memtable 0, MutationStage 0; client loses its connection (heartbeat) |
| **D-C** | `update:1606:20000:0`, then `update:1:52102:100000` | 3,600 s / 900 s | 1 | **no OOM; no service loss; alive at +900 s** | the L build holds ≈ 3.3 GiB (10.7 % of the row capacity, as L at 2 GiB); its mutations then go to memtables ≤ 7,936 MiB; M is one partition of 52,102 rows | L: `OK` or `WriteTimeout` (2 s) within ≈ 1–3 min; counts 20,000 for k 0 and 1,605, 52,102 for k 100,000; heap after GC ≤ 50 % of the heap; 0–few Full GCs; STW max60 < 50 %; K ≈ 0.4 MB |

**Category prediction:** `no – service loss only` (D-T 0/3 heap OOM with service loss, D-C no OOM); `mixed / conditional`
(1–2 of 3 OOM) plausible; `yes` unlikely. A heap-space OOM thrown on a bystander thread (RMI/JMX, Netty) while the rows
fill the heap, as in stage 2's B4, R-1, R-2, counts as the endpoint (the thread is recorded).

## 5. Instruments (U independent of K)

K = the request's wire bytes (client estimate per step; JMX `Client.RequestsSize`). U, independent of K:
- **Heap:** the second GC log `gcA/gc.log` (`-Xlog:gc*=info`, `time,uptime,level,tags`, 10 × 50 MB) — the reading for
  `gcwin.py` (service-loss criterion) and `gctrend.py` (live after every Full GC over time, headroom, slope). Added
  because the shipped `gc.log` (`heap*=trace`, 10 × 10 MB) wrote 3.5 MB for 8 GCs in IC-1 (≈ 440 KB per GC) and would
  rotate away the early part of a 1-hour run; the shipped log is still written and copied (stage 2's `summarize.py`
  reads it). `GC.heap_info` 2 s and JMX heap 2 s (stage 2).
- **Holder:** stage 2's forced `GC.class_histogram` at the first `heap_info` sample ≥ 75 % used (`class-histo.txt`, top 45);
  **added:** non-forcing `GC.class_histogram -all` (top 45 + `Total`) every 900 s after it, right after an OOM line if
  the JVM lives, and at the stop if alive (`histo-p<s>.txt`, `histo-oom.txt`, `histo-end.txt`). Rows built = `BTreeRow`
  instances; r = (`BTreeRow` + `BufferCell` + `Object[]` bytes) / rows (`verdict.py`). `-all` counts unreachable objects
  too; in the full-GC regime they are few (stated, not corrected).
- **Attribution:** `Thread.print` every 5 s, NTR threads in `ModificationStatement` with their top frame (`threadtop.py`).
- **Process / leftovers (measure-lib `jvm.py`, version `7905186297cf…ab287`):** `snapshot` after the DDL (forces GC on
  the idle node; live heap, BufferPool direct, proc) and `proc`; at the stop if alive `proc` and `direct`; `leftovers`
  after the series (not inside `run.sh`: its own shell would count).
- **Endpoint timing:** `oom.banner` (first sighting of `java.lang.OutOfMemoryError` in `stdout.txt`, ≤ 2 s poll),
  `death`, `mark1500`; all as seconds after `load.t0` (epoch of the first send).
- **Client:** `client.txt` (send/end/outcome per step, counts).

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per run, first rule that applies: **INVALID** = an `INVALID:` line in `driver.txt` (lock, pre-flight, start, budget, DDL)
or `vm-flags.txt` without `MaxHeapSize=33285996544` and `MaxDirectMemorySize=16642998272`; **heap_OOM** =
`java.lang.OutOfMemoryError: Java heap space` (fixed string) in `stdout.txt` or `system.log`, on any thread (recorded);
**vm_limit** = `Requested array size exceeds VM limit` without a heap-space line — recorded, **not counted** as a heap OOM
(owner ruling 2026-12-10, `paper/a11-columns/vm-limit-cases.md`); **OOM_other** = another `OutOfMemoryError: ` line;
**dead_other** = victim died without an OOM line; **service_loss** = alive at the stop and `gcwin.py`'s longest window
with ≥ 90 % STW ≥ 60 s (protocol default criterion; owner 2026-12-10: its own outcome, not an OOM); **none** = otherwise.
The service-loss criterion is also recorded for OOM runs (`service_loss_criterion_met`). t_endpoint = `oom.banner`, else
`death`; `oom_by_1500`, `oom_by_3600`.

Category (brief): D-T heap_OOM 3/3 and D-C not heap_OOM → **`yes`**; 0/3 with all none/vm_limit → **`no – survives`**;
0/3 with ≥ 1 service_loss (rest none/vm_limit/service_loss) → **`no – service loss only`**; anything else with 3 valid
D-T and a valid D-C → **`mixed / conditional`**; fewer → `incomplete`.

## 7. Analysis scripts at freeze

Stage 2's `monitor.sh`, `summarize.py`, `threadtop.py`, `Jmx.java`, `hprof-histo.py`, `hprof_oome_thread.py` are
byte-identical (`harness/stage2-orig/`, `harness/stage2-orig.sha256`); `u7.py` differs only in `TREE` (line 12).
`gcwin.py` is A17 U17's (stage 2 U17's linear-time service-loss check, unchanged). Adapted: `run.sh` (header lists every
change: path, lock, budget gate, `env -u`, `JVM_EXTRA_OPTS`, CAP/HOLD, measure-lib calls, histograms, endpoint files,
post-run analysis), `gctrend.py` (U17's; marks to 3,600 s). New: `verdict.py`, `kat.py`, `seq.sh`, `setup.sh`,
`excerpt.sh`. Not used: stage 2's `series.sh` (replaced by `seq.sh`: no dumps to parse), the `conf-i/a/g` arms.

### 7.1 Analysis scripts at freeze

Frozen 2026-12-17 ≈ 23:20 EST. Hashes `run/harness.sha256` (node copies identical); measure-lib `jvm.py`
`7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287`, `JmxAttach.java` `1a1f993cd366…78ee`,
`systems.json` `1c1b295a6963…f6f5`.

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py run` (new) | `bd7ebcf9655a40ca0a5038d9c07f6bfac2de3af9958697152cacb653404fff85` | `kat.py`: 18 synthetic runs — heap OOM line at 1,900 s after 1,300 s of thrash (NTR thread, histograms) / at 900 s / on an RMI thread (stdout form) / alive in continuous Full GC 600–3,600 s / light GC / 40 s of thrash only / 15,872 MiB flags / no `vm-flags.txt` / `INVALID:` driver line with an OOM / VM-limit only / VM-limit + heap space / direct OOM / `CompileCommand … Ljava/lang/OutOfMemoryError` only / dead without OOM / malformed+NA (`gcwin.txt` garbage, `gctrend.txt` not JSON, `NA` histograms, garbage GC lines, empty banner) / no GC log | heap_OOM t 1,900 (`oom_by_1500` false, `oom_by_3600` true, thread `Native-Transport-Requests-1`, frame `addUpdateForKey`, rows 2.8 × 10⁸, r 110.6) + criterion met / heap_OOM by 1,500 / heap_OOM thread RMI / service_loss (longest ≥ 2,900 s, max60 ≥ 95 %) / none / none / INVALID ×3 / vm_limit / heap_OOM / OOM_other / none / dead_other / none with nulls / none | 18/18 ✓ (`run/kat-prefreeze.txt`, local and on pc75) |
| `verdict.py category` | same | 11 combinations: 3 OOM + C none / all none / 2 SL + 1 none + C / 3 SL + C SL / SL, vm_limit, SL + C / 1 OOM + 2 SL / 3 OOM + C OOM / SL, dead, SL / 2 OOM + INVALID / no C / C INVALID | yes / no – survives / no – service loss only ×3 / mixed ×3 / incomplete ×3 | 11/11 ✓ (same file) |
| `gctrend.py` (adapted) | `3d0763da353449b4f2524c8e4083772c5cf88daaf0ae2b35a79a394f1b5ffd5b` | thrash fixture (after-Full 31,600 + 0.03 MiB/s from 600 s); light / no GC log; garbage lines; **real:** stage 2's B16 `logs/B16/gc-tail.txt` | slope 0.03, first Full 600 s, capacity 31,744 / n_full 0 / no crash / B16: 12 Full, last after-Full 16,353, capacity 16,384, headroom 31 MiB (`PC` §4 "31 MiB short") | 0.0304, 600.0, 31,744 ✓ / ✓ / ✓ / 12, 16,353, 16,384, 31 ✓ |
| `gcwin.py` (U17, unchanged) | `b333898318e2d3ed9db040956e78bfc28716d3c7dc77c0f60df1f57f5f3fdae7` | fixtures; **real:** B16 `gc-tail.txt` (12 Full GCs of ≈ 24 s, 1,123–1,412 s) | fixtures as above; B16 MET with a window ≥ 280 s | ✓; `full_gcs=12 … max60=100% longest>=90%win=320s 1092-1412s (288s paused) … MET` ✓ |
| `verdict.histo` on a real stage-2 histogram | (in `verdict.py`) | `logs/B16/class-histo.txt` | rows 85,216,401, r 110.6 B (`case.md:431`) | 85,216,401, 110.6 ✓ |
| `run.sh`, `seq.sh`, `setup.sh`, `monitor.sh`, `summarize.py`, `u7.py` + `verdict.py` on a real run | `cd167534…cf530b146`, `5e4ba645…1d01ab`, `8ef5a33d…a402`, `9e41fd7a…ef142`, `2df7db33…85cc`, `08ca6724…c94c` | real instchecks **IC-1** and **IC-2** at the default budget (`update:10:20000:0`, then `update:1:20009:100000`; CAP 150 s, HOLD 120 s; not readings) | valid; flags 31,744 / 15,872 MiB; both steps OK; counts 20,000 / 20,000 / 20,009; JMX, heap_info, threads, histogram written; endpoint `none`; nothing left | IC-1: `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, G1, 16 MiB, `-HeapDumpOnOutOfMemoryError`; latency 873 / 77 ms `OK`; counts 20,000, 20,000, 20,009; 75 JMX samples (memtable 55 MiB), 29 thread samples (11 NTR threads), `histo-end` parsed (`BTreeRow` 527,720); `verdict.json` endpoint `none`, criterion not met; `jvm.py snapshot` live 68.1 MB ✓ (`run/IC-1/`). IC-2 (final `run.sh`): as IC-1, `Total` line kept (§7.2) |
| `kat.py` (new) | `c8de1502ff00d1a2ccc7db160e80932ce0fc6811c4bb01198944ad9f04061551` | — | — | KAT 32/32 locally with the real stage-2 inputs, 29/29 on pc75 (no stage-2 logs there) |

**Fixes before the freeze (no reading existed):** after IC-1, `run.sh`'s `-all` histograms keep the `Total` line (they
were cut by `head -45`; `total_b` was null). IC-2 re-ran the instcheck with the final `run.sh`.

### 7.2 IC-2

IC-2 (20:53–20:57 MST = 22:53–22:57 EST, final `run.sh` `cd167534…`): valid; `MaxHeapSize=33285996544`,
`MaxDirectMemorySize=16642998272`; steps `OK` in 868 / 76 ms; counts 20,000, 20,000, 20,009; 76 JMX samples, 29 thread
samples; `histo-end.txt` parsed with `Total` 856,686,168 B (`BTreeRow` 527,720); gcwin `not met`; `verdict.json` endpoint
`none`; `jvm.py leftovers` after the series: clean (no process, no listening port) ✓ (`run/IC-2/`). Also seen in
`vm-cmdline.txt`: `cassandra-env.sh` sets `-XX:ParallelGCThreads=40 -XX:ConcGCThreads=40` (= the node's CPUs) and the
shipped `-XX:+UseNUMA`; recorded, part of the shipped configuration. No rule, cap or prediction changed after IC-1/IC-2.

## 8. Freeze

After §7.2 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only copy
`DESIGN.FROZEN.md`. After a reading exists, a change to a band, rule, cap, script or mapping is an owner call (frozen
output kept beside the new one, listed in `filing.json` `owner_calls`).
