# A18 Hadoop inputs to the evaluation checks K1-K7 (decide.py)

DESIGN-v3 5.6; F2-PACKAGE 10. Hadoop is one system: K1 needs two systems, K2-K5 have other inputs; this page gives what Hadoop contributes. Sources as in verdicts.md.

## K1 (C3, two-sided)

- Combined test constructible (budget.json): True
- First half: combined D1 protects: **undetermined** (cell x: outcome reported, no prediction scored; arm incomplete)
- Second half: combined PARTITION protects: **no** (f2a2-comb-c1-stock-s0-1 held not measured (input missing); f2a2-comb-c1-stock-s0-1 R(attacker) = 0; f2a2-comb-c1-stock-s0-1 drift n/a for run mode STOCK (arm PARTITION charges); f2a2-comb-c1-stock-s0-2 held not measured (input missing); f2a2-comb-c1-stock-s0-2 R(attacker) = 0; f2a2-comb-c1-stock-s0-2 drift n/a for run mode STOCK (arm PARTITION charges); f2a2-comb-c1-stock-s0-3 held not measured (input missing); f2a2-comb-c1-stock-s0-3 R(attacker) = 0; f2a2-comb-c1-stock-s0-3 drift n/a for run mode STOCK (arm PARTITION charges))
  - over-refusal of the component alone, H-B8 cache fill: **no** (D1 refusals+evictions 0; PARTITION refusals or evictions > 0 in 0/3 runs)
  - over-refusal of the component alone, H-C1 frames: **no** (D1 refusals+evictions 0; PARTITION refusals or evictions > 0 in 0/3 runs)
- Second half holds: **no**; Hadoop meets K1: **no**

## K2 (placement: C-B19 T2, C-U3, HB-B3)

- No Hadoop input.

## K3 (D1 > BREAKER on C-B19 T2, H-B13, HB-B3) and the D1 > X comparisons (DESIGN 5.1 E3)

| Comparison | Check | Scored | D1 cell | X cell | D1 protects | X fails | D1 > X |
|---|---|---|---|---|---|---|---|
| K3 H-B13 D1 > BREAKER | K3 | no (a cell is not f/l) | H-B13/D1 (x) | H-B13/BREAKER (f) | undetermined (arm incomplete) | undetermined | undetermined |
| H-B13 D1 > THROWER | - | no (a cell is not f/l) | H-B13/D1 (x) | H-B13/THROWER (x) | undetermined (arm incomplete) | undetermined | undetermined |
| K3 gradual: H-B8 D1 > BREAKER | K3 (reported as they come) | no (a cell is not f/l) | H-B8/D1 (x) | H-B8/BREAKER (x) | undetermined (undetermined: smoke7-v6-d1-evict held not measured (input missing); smoke2-d1-1 held not measured (input missing); smoke3-d1-guard-1 held not measured (input missing)) | undetermined | undetermined |
| H-B8 D1 > SIMPLE+ | - | no (a cell is not f/l) | H-B8/D1 (x) | H-B8/SIMPLE_PLUS (x) | undetermined (undetermined: smoke7-v6-d1-evict held not measured (input missing); smoke2-d1-1 held not measured (input missing); smoke3-d1-guard-1 held not measured (input missing)) | undetermined | undetermined |
| H-B8 D1 > THROWER | - | no (a cell is not f/l) | H-B8/D1 (x) | H-B8/THROWER (x) | undetermined (undetermined: smoke7-v6-d1-evict held not measured (input missing); smoke2-d1-1 held not measured (input missing); smoke3-d1-guard-1 held not measured (input missing)) | undetermined | undetermined |
| combined D1 > PERSITE | K1 (by construction) | no (a cell is not f/l) | COMB/D1 (x) | COMB/PERSITE (f-b-c) | undetermined (arm incomplete) | undetermined | undetermined |
| combined D1 > BREAKER | - | no (a cell is not f/l) | COMB/D1 (x) | COMB/BREAKER (x) | undetermined (arm incomplete) | undetermined | undetermined |

H-B13 has no firm D1 cell (S2), so K3 (>= 2 of 3) needs both C-B19 T2 and HB-B3 (F2-PACKAGE 10).

## K4 (derivation, held-out daemons)

- No input from these scripts (derivation counts: derive_stats.py; held-out daemons: the NN/RM/HMaster packages).

## K5 (D4 on H-C1)

- No NodeManager input (the NN package).

## K6 (rules)

Drift in every run of each arm whose outcome is "protects":

- no arm protects (or none is complete)

Holder fingerprint and size check (one diagnostic run per site):

- FP/H-B8: **not measured** (no fingerprint.json)
- FP/H-B13: **not measured** (no fingerprint.json)
- FP/H-C1.frame: **not measured** (no fingerprint.json)

False refusals in the matched controls (must be 0, or each explained):

- H-B8-CA/D1: false refusals per run [0, 0, 0]
- H-B8-CA/BREAKER: arm incomplete
- H-B13-CA1/D1: false refusals per run [0, 0, 0]
- H-B13-CA1/BREAKER: arm incomplete
- LLR/D1: false refusals per run [0, 0, 0]
- LLR/BREAKER: arm incomplete

## K7 (cost)

- Not measured here (overhead.py and the benchmarks come later).

