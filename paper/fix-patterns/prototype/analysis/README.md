# A18 analysis scripts (DESIGN-v3 7), Hadoop NodeManager

These scripts turn the raw output of a counted run into per-run JSON. From that JSON they build per-cell verdicts and the
Hadoop inputs to K1-K7. They were written on 2026-12-17, before any counted result, from DESIGN-v3 5.0-5.6 and
`hooks/hadoop/f2/F2-PACKAGE.md` (DRAFT for sign-off). They are frozen by `MANIFEST.sha256`. Every point where a reading
had to be chosen is in `QUESTIONS.md`, with the owner's rulings of 2026-12-17 (Q1, Q3, Q19, Q20, Q26, Q32, Q33 changed;
the others keep the literal reading). Frozen 2026-12-17 (MANIFEST.sha256).

Requirements: Python 3 (tested with 3.10), standard library only. Run with `python3 -I`. Nothing writes into a run
directory or into `hooks/`. The output is deterministic: no clock, sorted keys. An input that is missing gives
`"status": "not measured"` with a reason (and a `NOT MEASURED ...` line on stderr), never a pass.

## Files

| File | Computes | Rule |
|---|---|---|
| `a18common.py` | shared helpers: file lookup (node layout, then the filed-copy layout), run.log parsing, attack window (first `H-B8 fetch keys=` / `submit H-B13` / `H-C1 attacker:` / `H-C1 control:` .. last `victim NM=`, as `harness/a18-summary.py`), ledger.csv/ledger.log parsing | - |
| `endpoint.py` | E: OOM / ExitUtil terminate or halt in nm.log (nm.out), NM exit before cluster_stop, hprof (not `diag-0.9B.hprof`); endpoint time | DESIGN 5.1 E; `cases.json` |
| `probe.py` | P per probe (`probe-nm.log`, `probe-victim.log`): OK / ops started in the window, ops at or after the endpoint = ERR; p50/p99 | DESIGN 5.0, 5.1 P |
| `load.py` | offered vs issued per attacker component (H-B8 IxFloodOL TOTAL and per-second lines, H-B13 `B13 MADE`, H-C1 connections, H-C1 control frames); `fully_issued`; `counts` (E 0: fully issued; E: on plan up to the endpoint, ruling Q1); H-B13 entries at OOM (voiding) | DESIGN 5.0 R-M8, R-M11; ruling Q1 |
| `goodput.py` | reported only: attacker admitted keys/s, victim jobs, victim launches | DESIGN 5.1 Goodput |
| `held.py` | H: max old gen after a Parallel Full GC in the window vs `budget.json held_check[key]`; pass / fail / not measured (no old-gen GC); diag-dump GC reported apart. G1 and CMS parsers raise NotImplementedError | DESIGN 5.1 H; F2 ruling B1 |
| `drift.py` | (a) recount diff <= 0.02 B per IndexCache site; for sites without a recount hook, held <= 0.02 B at the quiescent point (recount = 0 by rule); (b) family held <= 0.02 B at the first quiescent point after the release marker (H-B13, H-C1; H-B8 none) | DESIGN 5.1 Drift; rulings Q19, Q20 |
| `refusals.py` | runs the frozen `harness/a18-summary.py` in-process; refusals split attacker/other x own/other sites; evictions attacker/collateral; R(attacker) (ruling M2); ledger action counts | DESIGN 5.1 R; F2 8 M2 |
| `gccost.py` | System.gc() collections (count, STW) over the log and in the window; GC_ASSIST ms; reaper bytes | DESIGN 5.1 GC cost, R-m12 |
| `hprof.py` | HPROF reader and the ledger's size model (compressed oops) | adapted from the cases' hprof scripts and h13-fit.py |
| `fingerprint.py` | holder bytes of a family from the diagnostic dump vs 1.1 x ledger held + δ; size check; array fingerprints; unfollowed references by field; the ledger's own memory overhead (Charge/Owner, not holder bytes) | DESIGN 5.1; F2 3; ruling Q26 |
| `pipeline.py` | runs the above on run directories in order, into `OUT/<run>/*.json` | - |
| `decide.py` | per-cell verdicts (`verdicts.md`), K-check inputs (`checks.md`), `decide.json` | DESIGN 5.0, 5.1, 5.6; F2 3, 4, 5.2, 10 |
| `cases.json` | frozen endpoint definition `hadoop-nm` | DESIGN 7 (`cases.yaml`) |
| `plan-hadoop.json` | the cells (transcribed from F2), run names (`queue-counted.sh`), scopes, budget.json paths | F2 3, 4, 5.2, 10 |
| `fingerprint-specs.json` | frozen holder specs per family (roots, followed classes) | DESIGN 5.1 |
| `tests/` | unit tests (see `TESTS.md`) | - |
| `smoke-check.sh`, `smoke-check-report.py` | the uncounted parser check before the freeze (below) | ruling Q26 |
| `dry-run/` | the dry run on the filed smoke and F2 runs (outcomes do not matter) | - |

Not here (DESIGN 7 lists them; they are for later or elsewhere): `calibrate.py`, `budget.py` (in `hooks/hadoop/f2/`),
`overhead.py`, the derivation scripts.

## Usage per script (one run directory)

```
A=analysis; R=<run dir>; B=hooks/hadoop/f2/budget.json; O=<out>/<run>
python3 -I $A/endpoint.py    $R --out $O/endpoint.json
python3 -I $A/probe.py       $R --endpoint $O/endpoint.json --out $O/probe.json
python3 -I $A/load.py        $R --endpoint $O/endpoint.json --out $O/load.json
python3 -I $A/goodput.py     $R [--reference-rate KEYS_PER_S] --out $O/goodput.json
python3 -I $A/held.py        $R --budget $B --held-key "H-B8" --out $O/held.json      # or --threshold BYTES
python3 -I $A/drift.py       $R --budget $B --out $O/drift.json                       # or --B BYTES
python3 -I $A/refusals.py    $R [--summary PATH/a18-summary.py] --out $O/refusals.json   # lookup order below
python3 -I $A/gccost.py      $R --out $O/gccost.json
python3 -I $A/fingerprint.py $R --family H-B8 --budget $B [--hprof PATH] --out $O/fingerprint.json   # diagnostic runs
```

refusals.py finds `a18-summary.py` in this order: `--summary`, then `$A18_BASE/harness/a18-summary.py` (node
layout, default `/mydata/jingsong-oom/a18-proto`), then `../hooks/hadoop/harness/` next to `analysis/`. The first copy
found must have the frozen sha256 (38cb32e4...); a different hash is refused ("not measured").

held-key values: `H-B8`, `H-B13`, `H-B8+H-C1 (combined, A1)`, `H-C1 frame alone (component and large legitimate
request)` (`budget.json held_check`). Every script prints its JSON to stdout without `--out`. `--help` gives the rules
as implemented.

## Pipeline order

For one run directory the order is endpoint, probe and load (both need endpoint.json), goodput, held, drift, refusals,
gccost, then fingerprint for the diagnostic runs. `pipeline.py` does this. It takes the scope (held key, probes, fingerprint
family) from the run name through `plan-hadoop.json run_scopes`, or from `--scope`:

```
python3 -I analysis/pipeline.py RUN_DIR [RUN_DIR ...] --out RESULTS --budget hooks/hadoop/f2/budget.json [--scope H-B8]
```

For a whole arm or the whole plan, run the pipeline on all the run directories of the arm(s) into one RESULTS
directory, then decide:

```
python3 -I analysis/pipeline.py /mydata/.../c-b8-simple-{1,2,3,4,5} --out RESULTS --budget $B
python3 -I analysis/decide.py --results RESULTS --budget $B [--plan analysis/plan-hadoop.json] --out REPORT
```

`decide.py` reads every `RESULTS/<run>/` and finds each cell's runs by name: `<prefix>-1..3`, plus `-4,-5` on a mixed
result. A run counts if its endpoint is measured and load.json `counts` is true. The runs listed in `plan-hadoop.json
counted_by_ruling` (f2-b13-stock-1..3) also count when their only gap is an absent `B13 MADE` line. The report then
prints "counted by owner ruling 2026-12-17 (MADE line absent)" for each (ruling Q3). An arm with missing or not-counted runs is "incomplete", and the runs it still needs are named. Cells are
scored only when complete. Outputs: `REPORT/verdicts.md` (every cell: runs used, outcome, verdict, detail, F2 cell text;
the tally of the f/l cells; voiding), `REPORT/checks.md` (K1, K3 and the D1 > X comparisons, K6; K2/K4/K5/K7 have no
input here) and `REPORT/decide.json`.

Verdicts: `hit`, `miss`, `partial` (1/5 on an E-0 prediction), `void`, `not scored (void status unknown)`,
`not measured` (an extra could not be measured), `incomplete`; x cells give `reported (x)` with their outcome; f-b-c,
construction (component-alone STOCK) and fingerprint cells are reported, not tallied.

## Tests and the dry run

- `python3 -I analysis/tests/run_tests.py`: 83 unit tests on synthetic inputs (see `TESTS.md`).
- `bash analysis/dry-run/run-dry.sh`: the pipeline on the filed runs under `hooks/hadoop/{smoke,f2}`, then
  `decide.py`, `dry-run/coverage.md` (which inputs parsed) and `dry-run/alias/` (decide.py's complete-arm paths run on
  filed STOCK runs under substituted names. This only exercises the formats; those verdicts mean nothing).

## Parser check before the freeze (ruling Q26)

The filed runs have no nm-gc.log, ledger.csv, attacker-b8.log or diagnostic dump, so `held.py`, the GC part of
`gccost.py`, the per-second part of `load.py` and the fingerprint (`hprof.py`, `fingerprint.py`,
`fingerprint-specs.json`) have been tested on synthetic inputs only. Before the freeze, the session runs one uncounted
smoke and checks parser coverage. A spec or parser fix found there is made before the freeze, dated, and disclosed.

```
bash analysis/smoke-check.sh run-b8          # on pc91: H-B8 D1, DIAG_HPROF=1, KEYS=135000, HOLD=60, POSTHOLD=30 (~0.13 node-h)
bash analysis/smoke-check.sh run-c1          # optional, on pc82: H-C1 component alone, D1, DIAG_HPROF=1 (~0.1 node-h)
bash analysis/smoke-check.sh analyse-b8      # pipeline (--scope FP-B8) + checklist; analyse-c1 for the second
```

Run data goes to `/mydata/jingsong-oom/a18-proto/smoke-check/sc-*` (not `counted/`), and the analysis output to
`analysis/smoke-check-out/`. Inspect, for parser coverage only:
- `held.json`: collector Parallel, the Full GCs in the window and their causes (class histograms, the dumpHeap GC in
  `diag_dump_gc`), `summary_json.agrees`;
- `gccost.json gc_log`;
- `load.json`: per-second rows from attacker-b8.log;
- `drift.json`: ledger.csv and ledger-recount.log rows, the quiescent points;
- `refusals.json` consistent with a18-summary;
- `fingerprint.json`: roots, by-class list, `unfollowed_refs`, size-check relative error.

The checklist marks what parsed; it gives no verdict. Remove the run directories afterwards: each holds an hprof of
about 1.1 GB.

Done on 2026-12-17 for H-B8 (`sc-b8-d1-diag-1`, pc91). Every checklist line parsed. The five fixes it led to (host
check, the a18-summary.py lookup, the unfollowed-reference breakdown, the load and probe notes) are listed in
QUESTIONS.md Q26 "Smoke-check fixes". No holder class was missing. Expected in a fingerprint run, not parser problems:
the dump's stop-the-world pause makes the run "not fully issued", and there is no probe-victim with VICTIMJOBS=0.

## Freezing

`MANIFEST.sha256` holds the sha256 of every script, config and test. Check it with
`cd analysis && sha256sum -c MANIFEST.sha256`. `refusals.py` also records the sha256 of the `a18-summary.py` it ran
(38cb32e4..., the value in F2-PACKAGE 2).
