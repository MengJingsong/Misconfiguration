# A18 Hadoop inputs to the evaluation checks K1-K7 (decide.py)

DESIGN-v3 5.6; F2-PACKAGE 10. Hadoop is one system: K1 needs two systems, K2-K5 have other inputs; this page gives what Hadoop contributes. Sources as in verdicts.md.

## K1 (C3, two-sided)

- Combined test constructible (budget.json): True
- First half: combined D1 protects: **undetermined** (cell x: outcome reported, no prediction scored; undetermined: c-comb-d1-3 drift not measured)
- Second half: combined PARTITION protects: **yes** (E 0/3, held ok, R(attacker) > 0, drift pass, load issued)
  - over-refusal of the component alone, H-B8 cache fill: **yes** (D1 refusals+evictions 0; PARTITION refusals or evictions > 0 in 3/3 runs)
  - over-refusal of the component alone, H-C1 frames: **yes** (D1 refusals+evictions 0; PARTITION refusals or evictions > 0 in 3/3 runs)
- Second half holds: **yes**; Hadoop meets K1: **undetermined**

## K2 (placement: C-B19 T2, C-U3, HB-B3)

- No Hadoop input.

## K3 (D1 > BREAKER on C-B19 T2, H-B13, HB-B3) and the D1 > X comparisons (DESIGN 5.1 E3)

| Comparison | Check | Scored | D1 cell | X cell | D1 protects | X fails | D1 > X |
|---|---|---|---|---|---|---|---|
| K3 H-B13 D1 > BREAKER | K3 | no (a cell is not f/l) | H-B13/D1 (x) | H-B13/BREAKER (f) | yes (E 0/3, held ok, R(attacker) > 0, drift pass, load issued) | yes | yes |
| H-B13 D1 > THROWER | - | no (a cell is not f/l) | H-B13/D1 (x) | H-B13/THROWER (x) | yes (E 0/3, held ok, R(attacker) > 0, drift pass, load issued) | no | no |
| K3 gradual: H-B8 D1 > BREAKER | K3 (reported as they come) | no (a cell is not f/l) | H-B8/D1 (x) | H-B8/BREAKER (x) | no (c-b8-d1-1 held fail; c-b8-d1-2 held fail; c-b8-d1-3 held fail) | undetermined | undetermined |
| H-B8 D1 > SIMPLE+ | - | no (a cell is not f/l) | H-B8/D1 (x) | H-B8/SIMPLE_PLUS (x) | no (c-b8-d1-1 held fail; c-b8-d1-2 held fail; c-b8-d1-3 held fail) | no | no |
| H-B8 D1 > THROWER | - | no (a cell is not f/l) | H-B8/D1 (x) | H-B8/THROWER (x) | no (c-b8-d1-1 held fail; c-b8-d1-2 held fail; c-b8-d1-3 held fail) | undetermined | undetermined |
| combined D1 > PERSITE | K1 (by construction) | no (a cell is not f/l) | COMB/D1 (x) | COMB/PERSITE (f-b-c) | undetermined (undetermined: c-comb-d1-3 drift not measured) | yes | undetermined |
| combined D1 > BREAKER | - | no (a cell is not f/l) | COMB/D1 (x) | COMB/BREAKER (x) | undetermined (undetermined: c-comb-d1-3 drift not measured) | no | undetermined |

H-B13 has no firm D1 cell (S2), so K3 (>= 2 of 3) needs both C-B19 T2 and HB-B3 (F2-PACKAGE 10).

## K4 (derivation, held-out daemons)

- No input from these scripts (derivation counts: derive_stats.py; held-out daemons: the NN/RM/HMaster packages).

## K5 (D4 on H-C1)

- No NodeManager input (the NN package).

## K6 (rules)

Drift in every run of each arm whose outcome is "protects":

- H-B13/THROWER: drift [True, True, True]
- H-B13/PERSITE: drift [True, True, True]
- H-B13/D1: drift [True, True, True]
- COMB/BREAKER: drift ['n/a']
- COMB/PARTITION: drift [True, True, True]
- COMB/D1_NOGC: drift [True, True, True]
- COMP-C1/PARTITION: drift [True, True, True]
- X/H-B13 D1 N=300000: drift [True, True, True]
- X/H-B13 D1 N=500000: drift [True, True, True]
- X/BREAKER-at-H combined: drift ['n/a']

Holder fingerprint and size check (one diagnostic run per site):

- FP/H-B8: **pass** (holder 1060852800 B vs limit 1136099085 (before) / 1212800668 (after); size-check rel. error -0.0264)
- FP/H-B13: **not measured** (missing input: diag-0.9B.hprof (ledger.log has no DIAG_DUMP_START (used never reached 0.9 B)))
- FP/H-C1.frame: **pass** (holder 939524544 B vs limit 1020054854 (before) / 1315333891 (after); size-check rel. error -0.1429)

False refusals in the matched controls (must be 0, or each explained):

- H-B8-CA/D1: false refusals per run [0, 0, 0]
- H-B8-CA/BREAKER: false refusals per run [0, 0, 0]
- H-B13-CA1/D1: false refusals per run [0, 0, 0]
- H-B13-CA1/BREAKER: false refusals per run [0, 0, 0]
- LLR/D1: false refusals per run [0, 0, 0]
- LLR/BREAKER: false refusals per run [0, 0, 0]

## K7 (cost)

- Not measured here (overhead.py and the benchmarks come later).

