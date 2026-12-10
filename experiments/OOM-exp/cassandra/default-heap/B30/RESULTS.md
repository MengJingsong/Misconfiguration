# B30 at the shipped default heap (A17, W1) — results

| Field | Value |
|---|---|
| Case | B30 (OC-738), [case file](../../cases/Message.deserializeParams--forged-peer-declared-count-before-size-check/Message.deserializeParams--forged-peer-declared-count-before-size-check.md); re-run of stage 2's O-multi arm (`OMULTI_r1`, 1/1 exploratory) |
| Node | `pc91` (x86_64, 32 cores, 128,850 MiB, OpenJDK 11.0.33), lock `jingsong-a17 B30` (untouched) |
| Date | 2026-12-10, runs 04:38–04:55 EST |
| Budget resolved | **heap 31,744 MiB / direct 15,872 MiB** (`VM.flags` `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, G1, 16-MiB regions, compressed oops; no `MAX_HEAP_SIZE`/`HEAP_NEWSIZE` in the launch env) in all 5 lifetimes ([`run/runs/DT-1/resolved.txt`](run/runs/DT-1/resolved.txt), [`launch-env.txt`](run/runs/DT-1/launch-env.txt)) |
| D-T | **3/3 `java.lang.OutOfMemoryError: Java heap space`** at t_send + 4.06 / 4.17 / 4.12 s, OOM thread at `ForwardingInfo.java:103`, `kill -9` (exit 137) after the dump |
| D-C | **0/1** (alive, no OOM line; 2 × 12 GiB allocated and released, connections closed and reopened, 12/12/0 processed, probe 100 %) |
| Category | **yes** (`verdict.py`: [`run/runs/verdict.json`](run/runs/verdict.json)) |
| Frozen sha256 | `018421d48791be8740aa35ba8e34207b5b3221c2ebdd5c6d728cbbb0f638150e` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), [`run/design-freeze-sha256.txt`](run/design-freeze-sha256.txt)) |

Trigger in every D-T run: a forged, unauthenticated internode peer (`from` 192.0.2.19:7000) opens **2 connections** to
10.10.1.1:7000 and sends **one 27-byte `READ_RSP` frame on each, back to back** (same millisecond), each with one `FORWARD_TO`
header parameter declaring n = 2,147,483,645 (the largest count HotSpot accepts; no VM-limit line). Frames, connections and
n were fixed by the §4 rule before the first run (k = ⌊(1,984 − 4)/1,024⌋ + 1 = 2; scaling factor 1 from O-multi).

## Per-run table

| Run | Order | Kind × conns | Endpoint (`verdict.py`) | t_banner − t_send | t_death − t_send | Key readings | Probe after t_send | Files |
|---|---|---|---|---|---|---|---|---|
| IC-1 | pre-freeze instcheck, not a reading | WF (3 well-formed `FORWARD_TO`) × 2 | NONE | — | alive | flags 31,744 / 15,872 MiB; B = 61.8 MB live (4 regions); 12/12/0 | 181/181 | [`IC-1/`](run/runs/IC-1/) |
| **DT-1** | 1 | FMAX × 2 | **HEAP-OOM** | **4,056 ms** | 15,870 ms | S1 2/2, S2 6/6/0; `Pause Young (G1 Humongous Allocation) 16650M->16447M`, 2 × `Pause Full (G1 Humongous Allocation) 16447M->16445M->16442M(31744M)` with `Humongous regions: 1024->1024`; JVM-wide stop 4.03 s (stopping threads 3.75 s) before them; OOM thread `ForwardingInfo$1.deserialize(ForwardingInfo.java:103)` ← `Message.java:999` ← `:1022` ← `:851` ← `InboundMessageHandler.java:126`; dump 8,701,822,476 B in 9.1 s; `kill -9`, exit 137 | 0/36 (first failure + 77 ms) | [`DT-1/`](run/runs/DT-1/) |
| **DC-1** | 2 | FH30 (n = 2³⁰) × 2 | NONE | — | alive (SIGTERM at end, 143) | JFR: `long[]` 8,589,934,608 B at `:103` on `Messaging-EventLoop-3-2` (+2.04 s) and `-3-1` (+2.06 s); `Object[]` 4,294,967,312 B at `ArrayList.<init>` ← `:104` on both (+3.02 / +3.04 s); ERROR "… terminating connection" with `EOFException` at `ForwardingInfo.java:108` × 2; `PEER_CLOSED` × 2 at + 3.05 s; JMX mid 6/6/0 (payload counted nowhere), `RECONNECT_OK` × 2, post 12/12/0, `ReceivedBytes` 336; heap used 26.3 GB at the post read; one JVM-wide stop of 2.04 s | 178/178 ok (max 1,975 ms) | [`DC-1/`](run/runs/DC-1/) |
| **DT-2** | 3 | FMAX × 2 | **HEAP-OOM** | **4,166 ms** | 16,983 ms | as DT-1: `16666M->16447M`, 2 full GCs → 16,442 MiB, `1024->1024`; stop 4.11 s; OOM thread `:103` (same stack); dump 8,693,368,162 B in 10.2 s; exit 137 | 0/35 (+ 79 ms) | [`DT-2/`](run/runs/DT-2/) |
| **DT-3** | 4 | FMAX × 2 | **HEAP-OOM** | **4,115 ms** | 16,618 ms | as DT-1: `16650M->16447M`, 2 full GCs → 16,442 MiB, `1024->1024`; stop 4.07 s; OOM thread `:103`; dump 8,710,222,875 B in 9.8 s; exit 137 | 0/36 (+ 79 ms) | [`DT-3/`](run/runs/DT-3/) |

Sources per run: `result.txt` (t_send, t_banner, t_death, client and probe summary), `gc-key.txt`/`gc-full.txt`, `oome-thread.txt`,
`hprofhist.txt`, `stdout-oom-tail.txt`, `system-stack.txt`, `jfr-alloc.txt` (DC-1), `jmx-*.txt`, `snap-start.json` (measure-lib
`jvm.py snapshot`: live heap 61.77 MB, BufferPool direct 48.6 MB, RssAnon 34.8 GB at start in every run), `client.log`.
One-line summary: [`run/runs/summary.txt`](run/runs/summary.txt) (its `dt_ms` column is the banner time for the D-T runs, see
Deviations). D-C ran after DT-1 (order DT-1, DC-1, DT-2, DT-3, [`run/runs/seq.log`](run/runs/seq.log)).

**Histogram at failure (V5; `hprofhist.py` on each dump, then deleted):** total shallow 6.2 GiB; top classes `long[]`
4,105.0 MiB and `Object[]` 2,051.6 MiB, both dominated by one array each of **length 2,147,483,645** that HotSpot truncated
in the dump (`cannot dump array of type long[] with length 2147483645; truncating to length 536870909`, same for `object[]`,
[`DT-1/stdout-oom-tail.txt`](run/runs/DT-1/stdout-oom-tail.txt)); next `int[]` ≤ 47 MiB. So at the dump the first
connection's parse held its 16 GiB `long[]` **and** its 8 GiB `Object[]` (513 regions fit in what was left), while the
second connection's 16 GiB `long[]` request at `:103` was the one refused — the claimed holder, on the second
`Messaging-EventLoop` thread (connections on `-3-1` and `-3-2`, `system-excerpt.txt`). Dump sha256 prefixes `8320af77…`,
`677f4221…`, `fc077977…` ([`post.txt`](run/runs/DT-1/post.txt)).

## Predictions (DESIGN.md §5) vs readings

| Arm | Predicted | Read |
|---|---|---|
| D-T | `Java heap space` 3/3 at ≈ 4–10 s; `1024->1024` through ≥ 2 humongous-allocation GCs at ≈ 16.4 GB; JVM stop 3–5 s; OOM at `:103` on a `Messaging-EventLoop` thread; dump 4–17 GB; `long[]` top class (truncated), possibly an 8 GiB `Object[]` too; exit 137; no VM-limit line | all as predicted: 4.06–4.17 s; 16,442–16,447 MiB; stops 4.03–4.11 s; `:103` 3/3; dumps 8.69–8.71 GB with both truncated arrays; exit 137 3/3; no VM-limit line |
| D-C | alive; 2 × `long[]` 8,589,934,608 B + 2 × `Object[]` 4,294,967,312 B on 2 threads; `EOFException` at `:108` × 2; reconnect, 12/12/0; stop ≤ ≈ 3 s; probe ≥ 90 % | all as predicted (stop 2.04 s; probe 100 %) |

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 repetition | **yes, 3/3** from clean starts (fresh `data/`, new JVM each) | DT-1..3 `result.txt`, `verdict.json` |
| V2 matched control (single, per the A17 brief) | **yes, 0/1**: same peer, 2 connections, same 27-byte frame shape and timing, n = 2³⁰ (12 GiB per connection, 24 GiB in all — the total the surviving stage-2 THEAPDEF frame allocated) | DC-1 |
| V3 U independent of K | **yes**: U from JFR (DC-1: 2 × 12,884,902,920 B) and from the GC log/dumps (D-T: 1,024 humongous regions held + a refused 16 GiB request) vs K = per-peer JMX: 6 messages / 168 B before the payload, unchanged after it (DC-1 mid 6/6/0): the 27-byte messages are counted nowhere | `jfr-alloc.txt`, `gc-key.txt`, `jmx-pre.txt`, `jmx-mid.txt` |
| V5 initiating failure | **yes**: first OOM line `Java heap space` (3/3), OOM thread stack in `extractHeader` at `ForwardingInfo.java:103` (3/3 dumps), histogram at failure, GC log; then the shipped `kill -9` | `oome-thread.txt`, `hprofhist.txt`, `stdout-oom-tail.txt` |
| V6 default constraints | **yes**: yaml diff = `listen_address`, `seeds` only; every other conf file md5-identical to the base; internode limits, reserves, authenticator, encryption shipped | [`run/yaml.diff`](run/yaml.diff), [`run/conf-md5.txt`](run/conf-md5.txt) |
| V7 acceptable budget | **yes**: the shipped default as `cassandra-env.sh` resolves it on a 125 GiB node (31,744 / 15,872 MiB) | `vm-flags.txt`, `launch-env.txt` |

(V4 intervention not part of this arm; stage 2's I-VM/I-heap 3/3 stand.)

## What differs from stage 2's reading at this budget

- Stage 2's only heap OOM at 31,744 MiB was `OMULTI_r1` (1/1, exploratory, `MAX_HEAP_SIZE=31744M` set explicitly, dumps
  off, failing frame inferred from the GC log). Here the same trigger gives **3/3** with the budget chosen by
  `cassandra-env.sh` itself, a matched control (0/1), and the OOM frame `ForwardingInfo.java:103` read from 3 dumps.
- Same GC signature as O-multi (`1024->1024`, full GCs 16,447 → 16,442 MiB here vs 16,449 → 16,444 MiB). The banner comes at
  4.1 s; O-multi's 7.94 s was t_death without a dump; here t_death is 15.9–17.0 s because the shipped
  `HeapDumpOnOutOfMemoryError` writes an ≈ 8.7 GB dump (9–10 s) before `kill -9`.
- Under the 2026-12-10 rule the stage-2 T-VM-def 3/3 (VM-limit) does not count; this arm supplies the counted shipped-heap
  OOM: **two 27-byte frames from an unauthenticated peer kill a node at its shipped default heap**.
- The survivable control still stalls the whole JVM for ≈ 2 s (zero-filling 8 GiB arrays delays the safepoint), as stage
  2's THEAPDEF (2–3.4 s).

## Deviations and owner calls

- **Owner call 1 (analysis script changed after readings):** `verdict.py` read `t_death_ms` with `dt_ms=(\d+)`, which also
  matches the new `banner_dt_ms=` line written earlier in `result.txt`, so the frozen output reported t_death = t_banner
  (4,056 / 4,166 / 4,115 ms). Fixed to `(?<![a-z_])dt_ms=` (sha256 `e204e7bb…6640`); KA still 25/25. Only `t_death_ms`
  changed (15,870 / 16,983 / 16,618 ms); no class, count or category changed. Frozen script and output kept:
  [`run/frozen-copies/verdict.py.frozen`](run/frozen-copies/verdict.py.frozen), [`run/runs/verdict-frozen.json`](run/runs/verdict-frozen.json).
  The stage-2 `summarize.py` (unchanged) has the same pattern, so its `dt_ms` column shows the banner time for D-T runs.
- D-T used the shipped `+HeapDumpOnOutOfMemoryError` (O-multi turned it off); decided in the design before the first run
  (§3), instrument only.
- No reruns, no INVALID runs, no extra arms.

## Lessons

- A `result.txt` key that is a suffix of another (`dt_ms` / `banner_dt_ms`) breaks a regex reader; anchor keys and include
  a check of every reported field in the known-answer test, not only the class.
- At a 31 GiB heap HotSpot truncates arrays above the 4 GiB HPROF segment, so a dump of two 16/8 GiB arrays is ≈ 8.7 GB and
  written in ≈ 10 s; the full array sizes must come from the GC log or JFR, the truncation warning names the true length.
- The multi-frame rule (k = ⌊(H_r − B_r)/r(long[n_max])⌋ + 1, one frame per connection, one event-loop thread each) carries
  to other heaps: at the ≈ 16 GiB heap of a 32 GiB machine k = 1.

## Cleanup

Node `pc91:/mydata/jingsong-oom/a17-B30/` trimmed to **2.6 MB** (distribution copy, all `data/`, 3 dumps and JFR files
deleted; `runs/` with logs gzipped, harness, `DESIGN.FROZEN.md`, conf md5s and `yaml.diff` kept). `jvm.py leftovers --ports
7000,7199,9042`: clean ([`run/runs/leftovers-final.txt`](run/runs/leftovers-final.txt)); `ps -u` on the node shows only the ssh
session; no local waiter. `/mydata/s4/NODE-LOCK` untouched.
