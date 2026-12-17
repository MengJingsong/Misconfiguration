# BL1 verification cases (DESIGN.md §3.4)

The final rulings ([`../results/bl1-rulings.csv`](../results/bl1-rulings.csv)) have 10 P claims, fewer than the
sample size, so §3.4 takes all of them. Claims that are the same claim from different replicas (same constraint, same
code location) share one case (Amendment 7): 10 claims, 6 cases, listed in [`sample.csv`](sample.csv). Each claim
takes its case's verdict.

Each case runs the phase-2 flow: stage 1 frozen design by a fresh agent, stage 2 V1–V7 counted runs on a free node
(after A11's default-heap runs; DESIGN §8). Case folders go here as `V<n>-<system>-<short name>/`. Cut-off 12-31:
a case not verified by then is reported as "not verified".
