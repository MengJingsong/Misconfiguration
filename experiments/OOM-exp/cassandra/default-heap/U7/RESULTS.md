# U7 at the shipped default heap (A11 batch B, W1) — results

| Field | Value |
|---|---|
| Case | U7 — one prepared `UPDATE … WHERE k IN ? AND c IN ?` builds all P × Q rows on the coordinator heap before any mutation exists ([case file](../../cases/in_select_cartesian_product--modification-IN-product-row-build/in_select_cartesian_product--modification-IN-product-row-build.md)) |
| Node, date | `pc75` (`node3.jason92-326665`, Xeon E5-2660 v2, 40 CPUs, 125 GiB, x86-64), 2026-12-17 22:40 – 2026-12-18 00:45 EST; lock `jingsong-a11 U7` checked before every run (`run.sh`, `seq.sh`) |
| Budget resolved | **31,744 MiB heap / 15,872 MiB direct**: `VM.flags` `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, G1, 16 MiB regions, `AlwaysPreTouch`; `cassandra-env.sh` also set `ParallelGCThreads=40`, `ConcGCThreads=40`; env `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE` unset (`run/D-T-1/vm-flags-excerpt.txt`, `run/D-T-1/run.meta`; same in every run) |
| D-T | **3/3 heap OOM** (`java.lang.OutOfMemoryError: Java heap space`, then the shipped `kill -9`) at **+423 / +431 / +491 s** after the send; GC service loss (≥ 90 % STW) for 332–408 s before each OOM |
| D-C | **0/1** (scaled L 1,606 × 20,000 then M 1 × 52,102: both applied, heap after GC ≤ 11,468 MiB = 36 %, alive at +911 s) |
| Category (frozen mapping) | **`yes`** (`run/category.json`: D-T heap_OOM ×3, D-C none) |
| Frozen design sha256 | `ad21847aee14c6703af56e230c85c4f1cf9b0bdc5f6651360522e6cca241a1bb` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), `run/design.sha256`) |
| Full logs | `pc75:/mydata/jingsong-oom/a11-U7/runs/<run>/` (driver, stdout, system/debug logs, both GC logs, JMX, heap_info, threads, histograms) |

Load (frozen rule, DESIGN §3.2): every stage-2 P × s, s = (31,744 − 75) / (2,048 − 75) = 16.051; D-T P 32,103 × Q 20,000
= 6.42 × 10⁸ rows (2.14 × the 3.00 × 10⁸ rows that fill the heap; T's margin at 2 GiB was 2.12); wire body 416,878 B
(K measured 416,883 B). Cap 3,600 s after the send. Not pooled with stage 2's aarch64 readings (platform differs).

## 1. Runs

Order as frozen: D-T-1, D-C-1, D-T-2, D-T-3 (`run/series-list-main.txt.log`), then the supporting arm D-T-V5 (§3). Every
run: fresh `data/`/`logs/` and JVM, shipped `conf/` (md5s as stage 2, `run/<run>/conf-md5.txt`), scope
`memory.events` `oom_kill 0` (`proc-base.json`). Times are seconds after the first send (`load.t0`); GC figures from the
second GC log `gcA/` via `timeline.py` (descriptive, §4) and `gcwin.py` (frozen).

| Run | Endpoint (`verdict.json`) | Holder (at-75 % histogram, forced) | Heap / GC | Other readings |
|---|---|---|---|---|
| D-T-1 | **heap_OOM at +431 s** (`stdout-endpoint.txt`: `# java.lang.OutOfMemoryError: Java heap space`, `Executing /bin/sh -c "kill -9 1526816"`) | +59 s: `BTreeRow` 165,994,063, `BufferCell` 165,994,090, `Object[]` 166,030,324 = **110.6 B/row** (the forced GC took 24,817 → 17,577 MiB) | first allocation Full GC +101 s (after 23,386 MiB); after-GC ≥ 99 % of the heap from +134 s; 63 allocation Full GCs, mean 4.69 s; after-Full 31,704–31,708 MiB in the last 10 (headroom 36 MiB); last three Full GCs `31708M->31708M` (freed nothing); **service-loss window +87 – +432 s (344 s, max60 100 %)** | K 416,883 B; memtable 0, MutationStage pending 0, NTR active 1 (`summary.txt`); NTR in `ModificationStatement` (`addUpdateForKey` 18, `BTreeRow$Builder.build` 15, `addUpdates` 8, `addCell` 7) in 48 of 53 thread samples (`threads.txt`); client lost its connection at +300 s (driver heartbeat, `client.txt`); RssAnon ≤ 33,389 MiB; direct ≤ 48.0 MiB |
| D-C-1 | **none**; alive at +911 s (HOLD 900 s), stopped | no at-75 % sample (heap_info used max 17,326 MiB = 53 %) | 0 allocation Full GCs; after-GC max 11,468 MiB (36 %); STW max60 5 %, criterion not met (`gcwin.txt`) | L: `WriteTimeout` (2 s, CL ONE) after 33.8 s, counts 20,000 / 20,000 for k 0 / 1,605; M: `WriteTimeout` after 2.0 s, count 52,102 (`client.txt`); memtable ≤ 2,402 MiB, MutationStage pending ≤ 1,574; K 172,907 (L) / 416,883 (M) B; stop histogram `BTreeRow` 62.4 M incl. memtable rows (`histo-end.txt`) |
| D-T-2 | **heap_OOM at +423 s** (`kill -9 1562022`) | +60 s: `BTreeRow` 165,860,575, `BufferCell` 165,860,601, `Object[]` 165,896,665 = 110.6 B/row | first allocation Full GC +102 s; ≥ 99 % from +153 s; 62 Full GCs, mean 4.67 s; last after-Full 31,711 MiB (headroom 33); last three `31711M->31711M`; **service loss +89 – +421 s (332 s)** | K 416,883 B; memtable 0, MutationStage 0; NTR in `ModificationStatement` 49 of 54 samples; client connection lost +300 s |
| D-T-3 | **heap_OOM at +491 s** (`kill -9 1571793`) | +58 s: `BTreeRow` 165,728,753, `BufferCell` 165,728,779, `Object[]` 165,765,078 = 110.6 B/row | first allocation Full GC +101 s; ≥ 99 % from +134 s; 76 Full GCs, mean 4.71 s; last after-Full 31,709 MiB (headroom 35); last three `31709M->31709M`; **service loss +81 – +490 s (408 s)** | K 416,883 B; memtable 0, MutationStage 0; NTR in `ModificationStatement` 54 of 60 samples; client connection lost +300 s |
| D-T-V5 (supporting, post-reading, not counted; 60-s histograms) | heap_OOM at +3,145 s (`kill -9 1582564`) | +62 s: `BTreeRow` 164,280,777; then every 60 s (§3) | first allocation Full GC +105 s; ≥ 99 % from +148 s; 402 Full GCs, mean 4.67 s; after-Full 31,694 MiB at +600 s → 31,708 at +3,300 s; last three `31708M->31708M`; gcwin longest ≥ 90 % window only 73 s (the 60-s heap walks are safepoints but not GC pauses; GC pauses 1,915 s = 61 % of the run) | K 416,883 B; memtable 0, MutationStage 0; client connection lost at +390 s |

Sources: `run/<run>/verdict.json`, `timeline.json`, `gcwin.txt`, `summary.txt`, `class-histo.txt`, `client.txt`,
`threads.txt`, `stdout-endpoint.txt`, `gcA-pauses-tail.txt`, `gcA-full-every10.txt`, `jmx-every30s.csv`.

**What the OOM looks like.** In every D-T run the single NTR thread builds rows at ≈ 2.8 × 10⁶ rows/s until the heap is
full (≈ +100–150 s), then G1 runs back-to-back Full GCs of ≈ 4.7 s that each free only a region or two while the
build keeps adding rows; after ≈ 5–6 min of this the after-Full live heap stops moving (31,708–31,711 of 31,744 MiB), the
next Full GCs free nothing, and the allocation fails (`gcA-pauses-tail.txt`). Nothing was applied (memtable 0,
MutationStage 0): the rows exist only inside the one request.

## 2. V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 Repetition (≥ 3 runs, clean starts) | **yes, 3/3** heap OOM at +423–491 s | D-T-1..3 `verdict.json` (`oom_by_1500` true in all three) |
| V2 Matched control (single, as briefed) | **yes, 0/1** — the scaled L (10.7 % of the row capacity) and the matched-wire M (same 416,883 B in flight as D-T) applied and survived | D-C-1 |
| V3 Measurement (U independent of K) | yes: U from the GC log (after-GC ≥ 31,700 MiB, U_peak 31,655 / 31,658 MiB in D-T-1/2, `summary.txt`) and the histograms (1.66 × 10⁸ rows of 110.6 B at +58–60 s; D-T-V5 2.99 × 10⁸ rows = 33.2 GB at +301 s, §3), against K = 416,883 B (1 / 80,000 of the heap) | `summary.txt`, `class-histo.txt`, `jmx-every30s.csv` |
| V5 Initiating failure | **partly**: the OOM line and the shipped `kill -9` are in `stdout.txt` with times; the GC log shows the final Full GCs freeing nothing; the holder is shown by the at-75 % histograms and, near failure, by D-T-V5's periodic histograms (§3). **The throwing thread is not recorded**: the shipped `OnOutOfMemoryError=kill -9` fired within the same second, before Cassandra logged the error, and the frozen after-OOM histogram could not attach (`histo-oom.txt`: connection reset). The last thread samples before each OOM show the NTR in `addUpdateForKey` / `BTreeRow$Builder.build` (`threads.txt`) | `stdout-endpoint.txt`, `gcA-pauses-tail.txt`, `histo-oom.txt`, `threads.txt` |
| V6 Default constraints | yes: shipped `conf/` byte-identical (md5s), `system_views.settings` as stage 2 with heap-derived values at this heap (in-flight 3,328,599,654 / 832,149,913 B, memtable 7,936 MiB), `AllowAllAuthenticator`, guardrail −1/−1 | `settings.txt`, `conf-md5.txt` |
| V7 Acceptable budget | yes: the shipped default itself | `vm-flags-excerpt.txt` |

## 3. Supporting arm D-T-V5 (added after the readings; not counted)

**Why.** V5 asks for a histogram at or near failure. The frozen design planned one right after the OOM line, assuming
stage 2's observation that the shipped `kill -9` never fired (`case.md` §3.2 item 3); here it fired every time and the
histogram could not attach. D-T-V5 is D-T with one instrument change: the non-forcing `-all` histogram every 60 s
instead of every 900 s (`harness/run-v5.sh`, a copy of the frozen `run.sh` with only that interval made a parameter;
`HPERIOD=60`). It is not used by the category and was run once; no retry of any counted arm.

**Result** (`run/D-T-V5/`): **heap OOM at +3,145 s** (`verdict.json`; `kill -9` fired), after 402 Full GCs; nothing
applied. The holder near failure (`histsum.csv`, 51 histograms): 2.527 × 10⁸ rows at +121 s, 2.952 × 10⁸ at +181 s,
then a creep of ≈ 40 rows/s; at **+3,093 s (52 s before the OOM) 300,018,429 `BTreeRow` + `BufferCell` + `Object[]` =
33,174,773,776 B = 110.6 B/row, 99.7 % of the histogram total 33,260,791,888 B** (`histo-p3093.txt`), i.e. the heap
(33,285,996,544 B) is full of the request's rows; the design's N_fill(31,744 MiB) = 3.0025 × 10⁸ (DESIGN §3.2) is met
to 0.1 %. The last thread samples show the NTR in `BTreeRow$Builder.build` / `addUpdateForKey` (`threads.txt`). The
after-OOM histogram again could not attach (`histo-oom.txt`). **The instrument changed the timing:** with a heap walk every
60 s the final squeeze took ≈ 50 min instead of ≈ 5–6 min (after-Full 31,694 → 31,708 MiB), so the time to OOM in the
counted arms (+423–491 s) belongs to the frozen instruments only; why the heap walks slow the creep is not measured.

## 4. What differs from stage 2's reading at the lower budgets

- **Stage 2 (ms0625, aarch64 m400, 8 cores):** OOM 3/3 at 2 GiB (T, +86 s) and 4 GiB (S, +7–9 min); at 8 and 16 GiB the
  S request (8 × 10⁸ rows) ended in GC service loss without an OOM within 10 / 25 min, the after-Full live heap stalling
  52 / 31 MiB short with Full GCs of 12 / 24 s that still freed 16–30 MiB each (`case.md:429-431`, `logs/B16/gc-tail.txt`).
  The auto heap was not run. **Here (pc75, x86-64, 40 GC threads), at 31,744 MiB:** Full GCs take 4.7 s, the heap
  fills in ≈ 2 min, and within ≈ 5–6 min of back-to-back Full GCs they free nothing and the allocation fails: OOM 3/3 at
  +7.0–8.2 min. So the reading at the shipped budget is not the 8/16 GiB service loss; the larger budget did not
  protect. Budget and platform are not separated: 8/16 GiB were not re-run on x86 (not in the brief).
- **The shipped `OnOutOfMemoryError=kill -9 %p` fired** in all three D-T runs (`Executing /bin/sh -c "kill -9 …"`); stage
  2 recorded that it never fired at 2/4 GiB (with heap dumps on). Not investigated (dumps were off here).
- **The paper check's prediction did not hold.** `PC` §4 rated an OOM "unlikely" (likelihood 2) and GC service loss the
  likelier endpoint, by analogy with stage 2's 8/16 GiB stall and A17's U17/B23/R20. Observed: service loss for
  332–408 s, then the OOM, every time. My frozen prediction (service loss 3/3, OOM 0–1 of 3, category `no – service loss
  only`) was wrong in the same way. The load difference from `PC` (P 32,103, k = 2.14, instead of S's 40,000, k = 2.66)
  does not matter for this: neither build can finish.
- **Descriptive helper written after the first reading:** `harness/timeline.py` (GC events relative to the send,
  allocation vs diagnostic Full GCs, the gcwin window in load time). It maps nothing to a verdict. Needed because the
  frozen `gctrend.py` counts the two pre-send diagnostic Full GCs of `jvm.py snapshot` (`first_full_s` −22 s) and its
  `slope_last600_mib_s` spans the fill (meaningless here); its other fields are as frozen (`gctrend.txt`). `summarize.py`
  (stage 2's) reads the shipped `gc.log`, which rotated in every D-T run (10 × 10 MB); hence D-T-3's `U_peak -`. Both as
  foreseen in DESIGN §5; the reading is `gcA/`.
- **Design header times:** DESIGN.md says "written 22:45–23:20" and "frozen ≈ 23:20 EST"; the freeze was at
  22:57:43 EST (`run/design.sha256` mtime), before D-T-1's send (22:58:50 EST). The text was not changed after the freeze.

## 5. Lessons

- A small-allocation build (no humongous step) does not guarantee service loss without OOM at a large heap: with 40
  parallel GC threads the Full GC is short (4.7 s for 33 GB of 110 B objects), the build keeps stealing the freed
  regions, and G1 reaches "Full GC freed nothing" within minutes. The 8/16 GiB stall on 8 aarch64 cores was a
  property of that node's long Full GCs as much as of the heap.
- Do not assume `OnOutOfMemoryError` stays silent because stage 2 saw it silent: plan V5's histogram before the OOM
  (periodic near-full histograms), not after it.
- The shipped `gc.log` (`heap*=trace`) holds only ≈ 230 GCs at a 31 GiB heap; a second compact GC log is needed for any
  long run at the shipped heap.

## 6. Not run / limits

8/16 GiB on x86 (budget vs platform not separated); the DELETE form, the guardrail and authenticator arms of stage 2;
the OOME stack (dump off as stage 2's ≥ 8 GiB arms; kill -9 before logging); D-C repetitions (the brief asks for one).
Instchecks `IC-1`, `IC-2` (not readings): `run/IC-*/`.

## 7. Node state

`pc75:/mydata/jingsong-oom/a11-U7/` **35 MB** (harness, measure-lib copy, `runs/<run>/` logs gzipped incl. both GC
logs, `out/` excerpts, `setup.txt`); the distribution copy, data, commit logs and saved caches deleted; no dumps were
written. Nothing running: `jvm.py leftovers` clean (no process, no listening port; `run/leftovers-final.txt`); linger
disabled again (was `no` before the session). Lock `/mydata/s4/NODE-LOCK` untouched.
Post-reading scripts (not frozen, no verdict depends on them): `run-v5.sh`, `timeline.py`; `excerpt.sh` gained
`timeline.json` in its copy list (`run/harness-post-reading.sha256`).
