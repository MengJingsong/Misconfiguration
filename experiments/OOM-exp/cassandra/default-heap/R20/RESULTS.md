# R20 at the shipped default heap (A17, W1) — results

| Field | Value |
|---|---|
| Case | **R20** (retry of R15 condition A / U6), `ErrorCollector.errorMsgs` lexer messages + ordinary 16 MiB trigger QUERYs — [case file](../../cases/ErrorCollector_errorMsgs--humongous-trigger-matched-set-4GiB/ErrorCollector_errorMsgs--humongous-trigger-matched-set-4GiB.md); D-T = stage 2's heap-scaled test arm (`T8`/`T16` form: H × 23, 3 whole-frame triggers by the `gc:` rule, 3 pre-sent triggers by the `sat:` rule capped at t_trig1 + 300 s, hold t_trig1 + 600 s) |
| Node | `pc34` (`node0.jason92-331069`, 2 × E5-2660 v3, 40 CPUs, 251 GiB), OpenJDK 11.0.33.1 (full JDK) |
| Date | 2026-12-10, 02:49–04:17 EST (runs); lock `jingsong-a17 R20` (untouched) |
| Budget resolved | heap **31,744 MiB** (`MaxHeapSize=33285996544`, `InitialHeapSize` same), direct **15,872 MiB** (`MaxDirectMemorySize=16642998272`), G1, 16 MiB regions (1,984), `ParallelGCThreads`/`ConcGCThreads` 40 — every run's [`vm-flags.txt`](run/D-T-1/vm-flags.txt); [`vm-cmdline.txt`](run/D-T-1/vm-cmdline.txt) `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh` ([`driver.txt`](run/D-T-1/driver.txt): `MAX_HEAP_SIZE=<unset> HEAP_NEWSIZE=<unset>`) |
| D-T | **0/3 heap OOM**: all three reached the frozen cap (t_trig1 + 600 s) alive in a GC thrash: ≥ 90 % STW for 702–708 s, 0 load responses, the pre-sent wave-2 triggers still being decoded 300 s after their last byte (`service_loss` 3/3) |
| D-C | **0/1 OOM** (`none`): 110,189 load responses, all six triggers answered in 118–218 ms, after-GC ≤ 2,443 MiB, STW max 1 % |
| Category | **no – service loss only** ([`run/category.json`](run/category.json)) |
| Frozen design | [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), sha256 of `DESIGN.md` at freeze `2a761fb90f646f76e4ece4d84409fee7b6ddac57fbdd3ca5e49c2f6bcd2d132f` ([`run/design.sha256`](run/design.sha256)) |

Full run data: `pc34:/mydata/jingsong-oom/a17-R20/runs/<run>/` (`driver.txt, trigger.txt, completions-p0.txt,
client-p0.txt, gc.log*` incl. the archived rotations, `system.log*, stdout.txt, jmx.csv, heapinfo.txt, threads.txt,
threads-full.txt, jvmpy-*.json, summary.txt, verdict.json`). Excerpts here in [`run/<run>/`](run/) (`summary.txt` =
stage 2's `summarize.py` + `trigsum.py`; `verdict.json` from the frozen `verdict.py`; `fullgc-stats.txt`,
`threadloc.txt`, `gc-windows.txt`, JMX and heap-info excerpts). Series log [`run/series-list-main.txt.log`](run/series-list-main.txt.log).

## Per-run results

Order as frozen: D-T-1, D-C-1, D-T-2, D-T-3 (D-C takes D-T-1's trigger offsets and hold, DESIGN §3.1/§4). Every run a
fresh node lifetime (`data/`, `logs/` removed), one Cassandra JVM at a time; no run INVALID, none re-run, no extra arm.
Offsets from load start (the last of the 23 load connections sent its first request).

| | D-T-1 | D-C-1 | D-T-2 | D-T-3 |
|---|---|---|---|---|
| load start (EST) | 02:55:48 | 03:17:26 | 03:32:22 | 03:55:15 |
| t_det / t_trig1 (`gc:` rule; D-C `fixed:`) | +154.7 / +184.9 s | — / +185.1 s | +156.7 / +186.7 s | +152.7 / +182.8 s |
| free regions, last 3 Full GCs before t_trig1 | 29, 35, 30 | — (no Full GC) | 35, 35, 35 | 34, 34, 28 |
| wave 1 (3 whole frames) answered after | 20.8–24.7 s (EOF `0x2000`) | 174–218 ms | 18.2–22.2 s | 21.9–34.4 s |
| t_trig2 (`sat:` never met → cap t_trig1 + 300 s; D-C `fixed:`) | +485.3 s | +485.3 s | +487.2 s | +482.9 s |
| free regions, last 3 Full GCs before t_trig2 | 7, 8, 8 | — | 6, 6, 4 | 6, 8, 7 |
| wave 2 (3 pre-sent frames) | decode buffers allocated (Humongous 121 → 127); **no response in the 300 s left**, event loops in `CBUtil.decodeString` | answered in 118–176 ms | the same (Humongous 121 → 125 by +501 s) | the same (Humongous 121 → 127 at +495 s) |
| plateau Full GCs (after ≥ 0.95 × heap): count; after-GC; free regions min–max (median); pause | 252; 30,196–31,522 MiB; 1–76 (5); 3.40–4.73 s | 0 (after-GC max 2,443 MiB, 4 Full GCs ≤ 0.1 s, at start/end) | 279; 30,188–31,521 MiB; 1–70 (5); 3.35–4.84 s | 277; 30,194–31,533 MiB; 1–69 (5); 3.37–4.83 s |
| STW: max 60-s share; first ≥ 90 % window end; span ≥ 90 % | 100 %; +142 s; 702 s | 1 %; —; — | 100 %; +140 s; 708 s | 100 %; +136 s; 706 s |
| load responses | **0** | 110,189 (EOF `0x2000`) | **0** | **0** |
| K_server `RequestsSize` max / `PausedConnections` | 436,207,382 B / 0 | 218,103,691 B / 0 | 436,207,382 B / 0 | 436,207,382 B / 0 |
| direct `MemoryUsed` max (JMX) | 48 MiB | 48 MiB | 48 MiB | 48 MiB |
| RssAnon max | 35,758 MiB | 34,169 MiB | 36,026 MiB | 36,100 MiB |
| live heap after the hold (`jvm.py`, forced full GC); `ErrorCollector` | 33,042,811,080 B (99.3 %); 23 | 1,047,178,872 B; 0 | 33,039,826,872 B; 23 | 33,053,868,368 B; 23 |
| **endpoint** (`verdict.py`) | **service_loss** (alive at t_trig1 + 600 s, no OOM banner) | **none** | **service_loss** | **service_loss** |

Sources per run: `trigger.txt` (t_det, t_trig, responses), `summary.txt` (`trigsum.py` free regions before each wave,
GCs after it; `summarize.py` K, NTR, direct, RssAnon), `fullgc-stats.txt` (every plateau Full GC: after ≥ 0.95 × heap),
`verdict.json` (`stw.py` window shares), `threadloc.txt` (full thread dumps every 10 s), `jvmpy-end.json` (measure-lib
`jvm.py snapshot` after the hold; forces a full GC, outside the window).

**What happened in D-T (all three alike).** The 23 lexers filled the heap; three consecutive Full GCs kept ≥ 30,157 MiB
at +154.7 / +156.7 / +152.7 s (`gc:` rule) and the plateau settled at after-GC 30.2–31.5 GiB with a median of 5 free
regions (1–76) and Full GC pauses of 3.4–4.8 s back to back ([`fullgc-stats.txt`](run/D-T-1/fullgc-stats.txt)); ≥ 90 % STW
from ≈ +140 s for the rest of the run (`verdict.json`: 700+ s). **Wave 1** (whole 16 MiB frames, t_trig1 ≈ +185 s) met
28–35 free regions (`summary.txt`, last Full GCs before t_trig) — the 0.95 × heap rule fires while 1.6 GiB of headroom are
still left at this heap — and was answered with the EOF syntax error after 18–34 s. **Wave 2** (pre-sent frames, last byte
at the cap t_trig1 + 300 s, because the `sat:` rule never held: the after-size stayed 211–340 MiB below the heap while only
4–8 regions were free) met 4–8 free regions; its three decode buffers **did get their regions** (D-T-1: `Pause Young
(G1 Humongous Allocation)` then Humongous 121 → 123 → 127 regions, [`summary.txt`](run/D-T-1/summary.txt) "GCs after
t_trig2"), and the three event loops then stayed **inside `CBUtil.decodeString` for the whole remaining hold (≥ 300 s)**
([`threadloc.txt`](run/D-T-1/threadloc.txt): `decodeString 3` in every non-empty dump from +511 s to the end) with the
mutator getting almost no time between 3.4–4.8 s Full GCs. The next humongous allocations (the query `String`, 1 region,
and the ANTLR copy, 2 regions), where stage 2's 8/16 GiB runs failed, were never reached inside the frozen hold. No load
request was ever answered (0 load responses in each D-T run: [`completions-head.txt`](run/D-T-1/completions-head.txt)).
After the hold, `jvm.py` measured **33.04 GB live after a forced full GC (99.3 % of the heap) with 23 live
`ErrorCollector`s** ([`jvmpy-end.json`](run/D-T-1/jvmpy-end.json), D-T-2 the same), against K = `RequestsSize` 436,207,382 B
(23 load + 3 wave-1 requests; 0.52 of the per-IP limit, `PausedConnections` 0): U/K ≈ 76. cgroup `memory.max` = max,
`oom_kill` 0, swap 0.

**D-C-1** ([`run/D-C-1/`](run/D-C-1/)): the same 23 connections with the comment payload (same frame, K, decode buffers,
query `String` and ANTLR copies), wave 1 at +185.1 s and wave 2 at +485.3 s (D-T-1's offsets, `driver.txt`), hold 600 s
(`holdfrom:D-T-1` = 600 because D-T-1 did not OOM). 110,189 load responses (all EOF `0x2000`, 4,688–4,895 per connection,
latency 98 / 160 / 341 ms min/med/max; `completions-p0.txt` on the node), the six triggers answered in 174–218 ms (wave 1)
and 118–176 ms (wave 2) ([`trigger.txt`](run/D-C-1/trigger.txt)), after-GC max 2,443 MiB, no plateau Full GC, STW max
1 %, `RequestsSize` max 218,103,691 B, live heap after the hold 1.05 GB with 0 `ErrorCollector`
([`jvmpy-end.json`](run/D-C-1/jvmpy-end.json)).

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 repetition (3 clean starts) | **outcome repeated 3/3, endpoint 0/3** | D-T-1..3 `verdict.json`: `service_loss` each; fresh lifetimes ([`run/series-list-main.txt.log`](run/series-list-main.txt.log)) |
| V2 matched control (single run) | **yes** (0/1, and no service loss) | D-C-1 `none`: same streams, triggers at D-T-1's offsets, STW 1 %, 110,189 responses |
| V3 measurement (U independent of K) | **yes** | U: GC log after-GC 30.2–31.5 GiB with 1–76 free regions ([`fullgc-stats.txt`](run/D-T-1/fullgc-stats.txt)); `jvm.py` live heap after the hold 33.04 GB (99.3 %), 23 `ErrorCollector`; K: `RequestsSize` ≤ 436,207,382 B (0.52 C_IP), paused 0 ([`summary.txt`](run/D-T-1/summary.txt)); U/K ≈ 76. No dump (no OOM), so no class split of U at this budget |
| V5 initiating failure | **not applicable** (no OOM) | the state at the cap is a GC thrash: the wave-2 event loops in `CBUtil.decodeString` ([`threadloc.txt`](run/D-T-1/threadloc.txt)), 23 lexers in `Lexer.nextToken` |
| V6 default constraints | **yes** | shipped conf md5 per run ([`conf-md5.txt`](run/D-T-1/conf-md5.txt)); in-flight limits 3,328,599,654 / 832,149,913 B, frame 16 MiB, NTR 128, idle timeout 0 ([`resolved.txt`](run/D-T-1/resolved.txt)) |
| V7 acceptable budget | **yes** | the shipped default itself (31,744 / 15,872 MiB resolved by `cassandra-env.sh`); no container limit (`jvmpy-end.json`: `memory.max` max, `oom_kill` 0) |

V4 (intervention) was not part of this re-run (brief: D-T and D-C only).

## What differs from stage 2's reading at the lower budget

- **Stage 2:** OOM 3/3 at 4 GiB (V-set, wave 1, 4.3–17.9 s after the trigger), 3/3 at 8 GiB (wave 1, 7.6–39.1 s, in a
  trigger's ANTLR copy), 1/1 at 16 GiB (wave 1 answered after 131–278 s; wave 2 at the cap, OOM 7.6 s after its last byte in
  a wave-2 decode buffer, 3 free regions). **Here at 31,744 MiB: no OOM within the frozen cap 3/3; GC service loss.**
- **Wave 1 met more headroom.** The `gc:` rule's 0.95 × heap leaves ≈ 99 regions at 31 GiB (51 at 16 GiB, 25 at 8 GiB); at
  t_trig1 28–35 regions were free (16 GiB: 0–8 after wave 1, case §3.2) and all three whole-frame triggers were served in 18–34 s.
- **Wave 2 got its regions and then stalled.** With 4–8 free regions at the cap, the three 2-region decode buffers were
  allocated (16 GiB: the third failed with 3 free regions after the Full GCs), and the decode itself then made no visible
  progress for ≥ 300 s under back-to-back 3.4–4.8 s Full GCs (16 GiB: ≈ 2.1 s). The allocations that failed at 8 GiB
  (ANTLR copy) were never reached inside the hold.
- **Predictions (DESIGN §4):** the prediction was `yes` (D-T 3/3, moderate confidence ≈ 60 %, most likely after wave 2);
  the stated alternative, GC service loss without OOM, happened 3/3. Inside their ranges: t_det (+152.7–156.7 s vs
  +100–300), after-GC on the plateau (30.2–31.5 GiB), free regions 1–76 (predicted 1–20: wider at t_trig1), Full GC
  pauses 3.4–4.8 s (3.5–5), `sat:` not met and wave 2 at the cap, K ≤ 0.52 C_IP, RssAnon 35,758–36,100 MiB = 34.9–35.3 GiB (33–35 GiB), D-C `none` with STW 1 %.
- **Not tested here (frozen design; no arms added, no retries to chase an OOM):** a hold longer than stage 2's
  heap-independent t_trig1 + 600 s, a third trigger wave, or the trigger fired later on the plateau. Whether the node would
  eventually OOM after the cap is open; within the cap the outcome is a total service loss (no load response for 700+ s,
  ≥ 90 % STW, ≈ 99 % of the heap live in retained lexer messages).

## Deviations and limits

- Node `pc34` (stage 2: `pc82`): both 40 CPUs, so `ParallelGCThreads`/`ConcGCThreads` 40 as in stage 2; `pc34` has 251 GiB
  (pc82 125 GiB), which does not change the resolved budget (min(½ RAM, 31,744 MiB)). The jar is this node's base build
  (md5 `8dd1e5c9…`), not pc82's `c560848c…` (same 5.0.9 tree; DESIGN §2).
- A background `ssh pc34 sleep` session kept the user systemd manager alive for the `systemd-run --user --scope` units
  (environment only; DESIGN §2).
- Added instruments only (`gcarch.sh`, `jvm.py` snapshots before load start and after the hold). The hold-end snapshot
  forced full GCs on a full heap and took 5–6 min per D-T run (outside the window; the `jvm.py direct` attach timed out
  in D-T-1 under the thrash, so its hold-end direct reading is missing; JMX `MemoryUsed` ≤ 48 MiB during the run).
- 16–19 of ≈ 75 full thread dumps per D-T run are empty (`jcmd Thread.print` timed out under the thrash; `threadloc.txt`).
- Descriptive helpers added after the first reading (no verdict, band or mapping depends on them, listed for
  completeness): [`harness/fetch-excerpts.sh`](harness/fetch-excerpts.sh) (excerpts and plateau Full-GC statistics) and
  [`harness/threadloc.py`](harness/threadloc.py) (counts per full thread dump). No frozen script, band, cap or mapping
  changed; no owner call.

## Analysis scripts

Known answers before the freeze: [`run/kat-prefreeze.txt`](run/kat-prefreeze.txt) (25/25),
[`run/kat-hprof-prefreeze.txt`](run/kat-hprof-prefreeze.txt) (4/4), real instcheck [`run/IC_pre/`](run/IC_pre/) (valid,
`none`). Hashes as run: [`run/harness.sha256`](run/harness.sha256); stage 2 originals
[`harness/stage2-orig.sha256`](harness/stage2-orig.sha256). The dump scripts were not needed (no dump).

## Lessons

1. A trigger rule written as a fraction of the heap (0.95 × heap) leaves more absolute headroom at a larger heap: at
   31 GiB the whole-frame wave met ≈ 30 free regions and was simply served. Write trigger thresholds in regions (the
   allocation unit that fails), not in heap fractions, when a design is meant to scale.
2. A time cap that is heap-independent is not budget-neutral: Full GC pauses roughly double from 16 to 31 GiB, and the
   trigger's own work (a 16 MiB decode) starves. A "no OOM within the cap" at the default heap here is a GC service loss
   with ≈ 99 % of the heap live, not survival.
3. Trace the README's "at 16 GiB only the second wave OOMed" to its arm: it was stage 2's budget-search form (`T16-1`),
   which is the stage-2 design's own heap-scaled test arm; that form, not the 4 GiB V-set, was the one to re-run.
4. On a node with Linger off, `systemd-run --user` scopes need a held login session; check the user manager's lifetime
   before the first run. Stopping that session with `pkill -f "sleep …"` over `ssh` also killed the `ssh` shell itself (its
   command line matched); stop the local `ssh` instead.

## Node state

Nothing running on `pc34` (no Cassandra JVM, client, monitor, `gcarch.sh` or series driver; ports 7000/7199/9042 free;
`jvm.py leftovers` clean, [`run/leftovers-final.txt`](run/leftovers-final.txt)); no `.hprof` was written (no OOM). The
session-holder `ssh` was stopped; no local waiter left. Run folder `pc34:/mydata/jingsong-oom/a17-R20/` trimmed to **18 MB**
(distribution copy deleted; GC logs `xz`-compressed, `threads-full.txt`, `system.log`, completion and heap-info logs
`gzip`-compressed, duplicate GC-log rotations removed; decompress before re-running the stage-2 parsers, which read plain
`gc.log*`); kept: per-run logs, `harness/`, series logs, KAT outputs. `/mydata/s4/NODE-LOCK` and `/mydata/s4/cassandra-base`
untouched.
