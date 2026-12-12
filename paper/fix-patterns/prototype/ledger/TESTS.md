# a18-ledger: tests (2026-12-12)

Jar: `a18-ledger.jar`, sha256 `0584de3ac581286cbdb3cb2aa39a9c27a9b0ccf0b372b3e209d04197154c1592 (F1 erratum build, 2026-12-12; the pre-erratum jar was 9a0e2173…)`
(built by `./build.sh` with javac 1.8.0_514, `-source 8 -target 8 -Xlint:all -Werror`, class file major version 52;
the build is byte-reproducible: two consecutive builds give the same sha256). Design: `DESIGN.md` F1, sha256 7b521eea…
(verified before starting).

## Commands

```
./build.sh                                                     # jar + test classes (JDK 8)
./run-tests.sh /usr/lib/jvm/java-8-openjdk-amd64  jdk8         # -> test-output/jdk8.txt, jdk8.summary.txt
./run-tests.sh /usr/lib/jvm/java-11-openjdk-amd64 jdk11        # -> test-output/jdk11.txt, jdk11.summary.txt
```

The harness is `src/test/java/a18/ledger/LedgerTests.java` (plain `main`, no dependencies). Each group runs in its own
JVM because the node mode and JVM flags are per-process:

| Run | JVM flags | Group | What it covers |
|---|---|---|---|
| unit-parallel / unit-g1 / unit-cms | `-Xmx512m` + `-XX:+UseParallelGC` / `UseG1GC` / `UseConcMarkSweepGC` | `unit` | t01-t21 below, on each collector |
| disable-explicit-gc | `-XX:+DisableExplicitGC` | `disable-explicit-gc` | t30 |
| breaker-parallel / -cms / -g1 | `-Xmx256m` + collector | `breaker` | t40 |
| static-persite | `-Da18.mode=PERSITE -Da18.budget=64m -Da18.out=…` | `static PERSITE` | node ledger from properties, threads, files, JMX bean |
| bench-off | `-Da18.mode=OFF` | `bench-off` | OFF checks + guard micro-benchmark |
| bench-d1 | `-Da18.mode=D1 -Da18.budget=128m` | `bench-d1` | D1 charge+release micro-benchmark |

Unit tests (`unit` group):

| Test | Requirement checked |
|---|---|
| t01 | Mode → active-site table of §2.1 for all 10 modes; mode parsing (`SIMPLE+`, `D1+4`); site registry |
| t02 | charge/grow/shrink/release accounting (used, site, owner); release idempotent (3 calls); grow after release no-op; NOOP; over-budget charge and grow refused with counters unchanged; exception fields; `<= B` admitted |
| t03 | `Scope` nesting and restore; owner null → scope owner / `OTHER:unattributed`; owner removed when closed and empty |
| t04 | PhantomReference release by the reaper after GC; reaper-released bytes; explicit release clears the ref (no double release); < 64 KiB and pooled (null) holders get no ref; a live holder is not released |
| t05 | when-full step 1: drain with `poll()` (reaper off) admits the request; no GC |
| t06 | step 2: reclaimer run once, H-B8-style FIFO eviction "until the request fits" (uses `headroom`); a reclaimer that frees nothing → refused, called exactly once |
| t07 | step 3: gated `System.gc()` on thread `a18-ledger-gc`, bounded wait, admitted; rate limit (no 2nd GC within 2 s, 2nd allowed after 2 s); bounded wait 1+2+…+256 ms measured before refusal |
| t08 | gate closed: phantom bytes < request (no GC, no wait); `mayBlock=false`; `D1_NOGC`; DisableExplicitGC override; detection matches VM flag |
| t09 | refusal line = 8 fields `epoch site owner bytes used budget mode action`; `ledger.csv` header has every §2.1 field, row values; `ledger-recount.log` |
| t10 | D14: largest owner, tie → oldest, SYSTEM excluded; pause; close 5 s after the pause while still largest and full; close releases its charges; requester admitted afterwards; no further victim |
| t11 | D14: resume when no longer full, resume when no longer largest (and the new largest is paused next); close-at-once fallback (R-m14) with at most one victim action per 100 ms |
| t12 | PERSITE (cap B per family, no sum) admits a combined 1.2 B; D1 refuses it and admits each component alone; PARTITION caps each family at B/2 and over-refuses a 0.6 B component alone; site reclaimers still run in PARTITION |
| t13 | registered external pool counters are in the D1 sum and not in PERSITE's per-family caps |
| t14 | transfer of a pooled HB-S8 chunk SYSTEM ↔ region: net zero, works when the budget is full, pooled chunk stays charged, no phantom; region owner removal |
| t15 | Batch: 256 KiB quantum, reserve-ahead, slack < quantum, refused add undone, close releases, one phantom on the request holder releases an abandoned batch |
| t16 | THROWER: explicit release ignored, phantom fallback releases (reaper-released > 0) |
| t17 | Sizes: `array`, `charArray`, `shell`, `g1Humongous` (region/2 threshold, G1 only), R0a constant 2,094 |
| t18 | stress, D1: 32 threads × 20,000 random ops (charge, grow, shrink, transfer, batch, release, concurrent double release) against a 64 MiB budget; a monitor samples `used <= B` millions of times; at quiescence used = Σ live charges = Σ site = Σ owner; all zero after release |
| t22 | F1 erratum: E-Q2 a SIMPLE_COINCIDENT point is NOOP in D1, D1_NOGC and D14 and charged in SIMPLE only; E-Q7 PARTITION cap = B/k for k = 1–4 (`a18.families`), PERSITE ignores k |
| t19 | the same stress for PERSITE (each family ≤ B) and PARTITION (each family ≤ B/2) |
| t20 | OFF instance: every role NOOP, nothing counted, no refs, no files |
| t21 | diagnostic run: one `dumpHeap(live)` the first time used ≥ 0.9 B, not below |
| t30 | `-XX:+DisableExplicitGC`: detected; GC assist skipped; refused at once (no bounded wait) |
| t40 | BREAKER: check-only, charges nothing; ≥ 0.95 × Xmx refused; with eden garbage and a request just over the limit: **G1** runs the filler strategy once and admits, **Parallel/CMS** refuse (used heap includes garbage) |

## Results

All groups pass on both JDKs (`== RESULT … fail=0` for every run; exit status 0). Full logs:
`test-output/jdk8.txt`, `test-output/jdk11.txt`; summaries `test-output/jdk{8,11}.summary.txt`.

| Run | JDK 8 (1.8.0_514) | JDK 11 (11.0.33.1) |
|---|---|---|
| unit-parallel | 338 pass / 0 fail | 338 / 0 |
| unit-g1 | 338 / 0 | 338 / 0 |
| unit-cms | 338 / 0 | 338 / 0 (CMS deprecation warning) |
| disable-explicit-gc | 6 / 0 | 6 / 0 |
| breaker-parallel | 8 / 0 (refused, 0 G1 runs) | 8 / 0 (same) |
| breaker-cms | 8 / 0 (refused, 0 G1 runs) | 8 / 0 (same) |
| breaker-g1 | 8 / 0 (admitted after filler GC) | 8 / 0 (same) |
| static-persite | 7 / 0 | 7 / 0 |
| bench-off | 7 / 0 | 7 / 0 |
| bench-d1 | 8 / 0 | 8 / 0 |

Repeat check: the `unit` group under G1 was run 3 more times on each JDK (earlier jar build, same sources except the
jar writer): 318/0 each time (before the erratum; the erratum build adds t22, 20 checks, 338/0 on every unit run).

### Micro-benchmarks (numbers only; not a §6 overhead measurement)

40-core node, idle; loop body = one multiply/xor (`work(i)`), 2×10^8 iterations per run, 7 runs, median.

| Measure | JDK 8 | JDK 11 |
|---|---|---|
| OFF: loop body alone | 1.011 ns/op | 1.008 ns/op |
| OFF: loop body + `if (Ledger.on(SITE)) { charge; release }` | 1.010 ns/op | 1.009 ns/op |
| OFF: guard delta | −0.001 ns/op (−0.05 %) | +0.002 ns/op (+0.15 %) |
| D1: charge + release, 1 thread (2×10^7 ops, 5 runs) | 114.1 ns/op | 112.6 ns/op |
| D1: charge + release, 8 threads on one budget | 3,871 ns/op/thread | 1,559 ns/op/thread |

(An earlier full run on the previous jar build gave OFF deltas of +0.22 % / −0.06 % and 8-thread D1 values of
2,054 / 1,699 ns: the 8-thread number varies run to run; it is a worst case of 8 threads doing nothing but
charge/release on the one `AtomicLong`.)

Stress info (t18/t19, per run): 32 × 20,000 ops in 150-313 ms with 110-122 k refusals; 0 cap violations in
0.3-7 M monitor samples.
