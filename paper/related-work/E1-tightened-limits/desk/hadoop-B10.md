# E1 desk check: Hadoop B10 (SpillRecord whole-index load; int counter wrap)
Src `~/hadoop-3.4.2`; CASE = case .md in `cases/SpillRecord--…/`.

## 1. Knobs
| Knob | Default | Documented range | Charges | Check vs OOM allocation |
|---|---|---|---|---|
| `mapreduce.reduce.shuffle.indexcache.mb` (alias `mapreduce.tasktracker.indexcache.mb`, ConfigUtil.java:291-294) | 10 MiB (IndexCache.java:45-47) | none: absent from mapred-default.xml (DeprecatedProperties.md:211-212); integer MiB | 24 B × records of *finished* entries; loading = 0 (IndexCache.java:191-195) | **after**: file-sized `allocate` + read + CRC (SpillRecord.java:74-86), then the check (IndexCache.java:132); never refuses |
| `mapreduce.shuffle.max.threads` | 0 → 2×cores = 80 (ShuffleHandler.java:335-354; mapred-default.xml:563-569) | ≥ 0 | threads | bounds concurrent loads only |
| `mapreduce.shuffle.max.connections` | 0 = unlimited (mapred-default.xml:555-559) | ≥ 0 | connections | at connect: 429 with Retry-After 1 s (ShuffleChannelHandler.java:152-171) |

No knob bounds the file size: only the `(int)` cast, which caps the payload at 2,147,483,616 B (SpillRecord.java:75). **Wrap** (AtomicInteger, IndexCache.java:34; evicts only while the counter > C, :178-186): the counter wraps when u ≥ 32 B plus one ≈2³¹ B entry. Any C ≥ 1 MiB leaves it intact. Only C = 0 stops the sequential route; that is outside the rule, and a concurrent race could still wrap (untested).

## 2. Tightened values
- indexcache.mb **1**
- max.threads **8**
- max.connections **8** (1/10 of "unlimited" is undefined)

Effect on normal shuffles: 1 MiB means more index misses but stays correct (stage 4 ran at 1 MiB, CASE §1.3). With 8 threads netty still multiplexes connections, so it may be slower. With 8 connections, fetchers back off on 429s. **Control:** stock `sleep -m 80 -r 32` (or a ~10 GB terasort), defaults vs tightened: job time, 429s, fetch failures, legit L1 fetch.

## 3. Prediction at 30.0 GiB
- **Cap = 1 only:** unchanged.
  - T-IF-def: about 60/80 caught OOMs (CASE:580).
  - W-def: n_B = 10, and the 11th entry gives a caught "Java heap space" OOM. About 21.5 GB stays pinned past the app kill with K ≤ 1,048,576: **U/C ≈ 20,000×**, U ≈ 67 % of the heap. NM up, as in the confirmed run (CASE:585).
- **All three tightened:** W unchanged (it is sequential). **T-IF plausibly stopped:** at most 8 × 1.07 GB ≈ 8.6 GB in flight, while the confirmed run fit about 20 such loads at once. Predict **0/80 OOM**. With 8 threads no trigger restores T at 30 GiB: 2 GiB files give 8 × 2.15 GB ≈ 17 GB, which probably still fits.

## 4. Harness
Reuse `harness/` (spec `T-IF-def`, `W-def`). Changes:
- (a) `run.sh:28-32` has no hook for extra properties; put the keys in `yarn-site.xml`.
- (b) `Fetch.java:22` hardcodes `C = 10 MiB` (used at :91, :194, :224); make it a parameter.
- (c) `burst` must retry 429s.
- (d) Verify the NM log reads "IndexCache created with max memory = 1048576", and check the worker-thread count (jstack).

Confirmed runs: **pc75** (40 cores). T-IF-def took about 6 min per run and W-def 18–24 min (logs/batch-main.log:31-36, 53-58, 93-94). Proposed: cap-only and all-three, each × {T-IF-def, W-def}, plus the control: about 1.5–2 h.

## 5. Risks
- At 30 GiB the endpoint is a caught OOM plus retention, not an NM exit: the frozen policy reached an even n_B (CASE:622).
- 8 threads may slow normal shuffles on 40 cores.
- A reviewer may propose `indexcache.mb = 0`.
- GC packing is nonlinear: n_OOM was already above its band (O8).
- pc75 must be free.

## 6. Verdict: KEEP (strong), led by W
The cap charges 24 B per record of finished entries in a 32-bit counter, not the memory held. Loading buffers count 0, and the wrap hides retained arrays. A 10× tighter cap changes neither T nor W, and the thread and connection limits leave W's ≈21.5 GB pinned. This directly supports the bypass sentence. Honest counterpoint: tightening concurrency to 8 plausibly removes the in-flight T variant at the shipped heap, and the paper should say so.
