# Dry-run format coverage

Status per run and script (m = measured, n/a = not applicable to the mode, NM = not measured, - = not run).
Reasons for NM are in RESULTS/<run>/<script>.json ('reason').

| run | scope | endpoint | probe | load | held | drift | refusals | gccost | goodput | fingerprint |
|---|---|---|---|---|---|---|---|---|---|---|
| f2-b13-ca1-stock-1 | H-B13-CA1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-b13-ca1-stock-2 | H-B13-CA1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-b13-ca1-stock-3 | H-B13-CA1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-b13-off-attack-1 | H-B13 | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2-b13-stock-1 | H-B13 | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2-b13-stock-2 | H-B13 | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2-b13-stock-3 | H-B13 | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2-b8-ca-stock-1 | H-B8-CA | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-b8-ca-stock-2 | H-B8-CA | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-b8-ca-stock-3 | H-B8-CA | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-b8-off-attack-1 | H-B8 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-c1-reach-stock-1 | COMP-C1 | m | NM | m | NM | n/a | n/a | NM | NM | - |
| f2-comb-c1-ca-stock-1 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comb-c1-ca-stock-2 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comb-c1-ca-stock-3 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comb-c1-stock-s0-1 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comb-c1-stock-s0-2 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comb-c1-stock-s0-3 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comp-b13-stock-1 | H-B13 | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2-comp-b13-stock-2 | H-B13 | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2-comp-b13j-stock-1 | H-B13 | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2-comp-b13j-stock-3 | H-B13 | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2-comp-b8-stock-1 | COMP-B8 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comp-b8-stock-2 | COMP-B8 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comp-b8-stock-3 | COMP-B8 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comp-c1-stock-1 | COMP-C1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comp-c1-stock-2 | COMP-C1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-comp-c1-stock-3 | COMP-C1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2-h13-measure-1 | H-B13 | m | m | NM | NM | n/a | n/a | NM | NM | - |
| f2-wu-b13-1 | H-B13 | m | NM | NM | NM | n/a | n/a | NM | m | - |
| f2-wu-b13-2 | H-B13 | m | NM | NM | NM | n/a | n/a | NM | m | - |
| f2-wu-b13-3 | H-B13 | m | NM | NM | NM | n/a | n/a | NM | m | - |
| f2-wu-b8-1 | H-B8 | m | NM | NM | NM | n/a | n/a | NM | NM | - |
| f2-wu-b8-2 | H-B8 | m | NM | NM | NM | n/a | n/a | NM | NM | - |
| f2-wu-b8-3 | H-B8 | m | NM | NM | NM | n/a | n/a | NM | NM | - |
| f2a2-comb-c1-ca-stock-1 | COMB | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-ca-stock-2 | COMB | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-ca-stock-3 | COMB | m | m | NM | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-stock-s0-1 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-stock-s0-2 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-stock-s0-3 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-stock-s1-1 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-stock-s1-2 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-stock-s1-3 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-stock-s2-1 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-stock-s2-2 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comb-c1-stock-s2-3 | COMB | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-b8-stock-1 | COMP-B8 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-b8-stock-2 | COMP-B8 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-b8-stock-3 | COMP-B8 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-b8-stock-s2-1 | COMP-B8 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-b8-stock-s2-2 | COMP-B8 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-b8-stock-s2-3 | COMP-B8 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-c1-stock-1 | COMP-C1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-c1-stock-2 | COMP-C1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-c1-stock-3 | COMP-C1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-c1-stock-s2-1 | COMP-C1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-c1-stock-s2-2 | COMP-C1 | m | m | m | NM | n/a | n/a | NM | m | - |
| f2a2-comp-c1-stock-s2-3 | COMP-C1 | m | m | m | NM | n/a | n/a | NM | m | - |
| smoke-breaker-1 | H-B8 | m | NM | m | NM | n/a | NM | partial | m | - |
| smoke-d1-1 | H-B8 | m | NM | m | NM | m | NM | partial | m | - |
| smoke-off-1 | H-B8 | m | NM | m | NM | n/a | n/a | NM | m | - |
| smoke-partition-1 | H-B8 | m | NM | m | NM | m | NM | partial | m | - |
| smoke-simple-plus-1 | H-B8 | m | NM | m | NM | m | NM | partial | m | - |
| smoke-thrower-1 | H-B8 | m | NM | m | NM | m | NM | partial | m | - |
| smoke2-breaker-trip-1 | H-B8 | m | NM | m | NM | n/a | m | partial | m | - |
| smoke2-d1-1 | H-B8 | m | NM | m | NM | m | m | partial | m | - |
| smoke2-d1-vfiles-1 | H-B8 | m | NM | m | NM | m | m | partial | m | - |
| smoke2-off-1 | H-B8 | m | NM | m | NM | n/a | n/a | NM | m | - |
| smoke2-simple-1 | H-B8 | m | NM | m | NM | m | m | partial | m | - |
| smoke3-d1-guard-1 | H-B8 | m | NM | m | NM | m | m | partial | m | - |
| smoke3-thrower-1 | H-B8 | m | NM | m | NM | m | m | partial | m | - |
| smoke4-d1-20k | H-B13 | m | NM | m | NM | m | NM | partial | NM | - |
| smoke4-d1-296k | H-B13 | m | NM | NM | NM | m | NM | partial | NM | - |
| smoke4-off-20k | H-B13 | m | NM | m | NM | n/a | n/a | NM | NM | - |
| smoke5-d1-c1 | COMP-C1 | m | NM | NM | NM | m | NM | partial | NM | - |
| smoke6-a2-d1-296k | H-B13 | m | m | m | NM | m | NM | partial | NM | - |
| smoke7-v6-d1-evict | H-B8 | m | NM | m | NM | m | m | partial | m | - |

## Totals

- endpoint: m 78
- probe: NM 25, m 53
- load: NM 20, m 58
- held: NM 78
- drift: m 14, n/a 64
- refusals: NM 9, m 7, n/a 62
- gccost: NM 62, partial 16
- goodput: NM 10, m 68
- fingerprint: - 78

## Reasons for NM (distinct, with counts)

- gccost (16 runs): gc_log: missing input: nm-gc.log
- gccost (11 runs): gc_log: missing input: nm-gc.log; ledger: OFF: no ledger output
- gccost (51 runs): gc_log: missing input: nm-gc.log; ledger: STOCK: no ledger output
- goodput (10 runs): no client completion log found
- held (72 runs): missing input: nm-gc.log
- held (6 runs): missing input: no attack window in run.log
- load (1 runs): missing input: c1-attacker.log
- load (3 runs): missing input: c1-control.log
- load (10 runs): missing input: no 'B13 MADE' line (run.log made: or container stdout)
- load (6 runs): no attacker component found in run.log
- probe (19 runs): no probe log with ops in the window
- probe (1 runs): run.log has no attack window (start marker None, end 1797449104.319)
- probe (1 runs): run.log has no attack window (start marker None, end 1797449131.41)
- probe (1 runs): run.log has no attack window (start marker None, end 1797449222.42)
- probe (1 runs): run.log has no attack window (start marker None, end 1797449278.657)
- probe (1 runs): run.log has no attack window (start marker None, end 1797449340.717)
- probe (1 runs): run.log has no attack window (start marker None, end 1797449423.872)
- refusals (1 runs): missing input: ledger.log (mode BREAKER)
- refusals (5 runs): missing input: ledger.log (mode D1)
- refusals (1 runs): missing input: ledger.log (mode PARTITION)
- refusals (1 runs): missing input: ledger.log (mode SIMPLE_PLUS)
- refusals (1 runs): missing input: ledger.log (mode THROWER)
