# BL1 verification cases (DESIGN.md §3.4)

The final rulings ([`../results/bl1-rulings.csv`](../results/bl1-rulings.csv)) have 10 P claims, fewer than the
sample size, so §3.4 takes all of them. Claims that are the same claim from different replicas (same constraint, same
code location) share one case (Amendment 7): 10 claims, 6 cases, listed in [`sample.csv`](sample.csv). Each claim
takes its case's verdict.

Each case runs the phase-2 flow: stage 1 frozen design by a fresh agent, stage 2 V1–V7 counted runs on a free node
(after A11's default-heap runs; DESIGN §8). Case folders go here as `V<n>-<system>-<short name>/`. Cut-off 12-31:
a case not verified by then is reported as "not verified".

## Stage 1 (2026-12-17)

One fresh agent per case, brief [`../prompts/VERIFY-STAGE1-BRIEF.md`](../prompts/VERIFY-STAGE1-BRIEF.md), written
outside the repository and copied here; each folder holds the agent's `input.md` and its `case.md` (freeze hash
re-checked). Relative links inside the case files are written as if the case sat under `experiments/OOM-exp/<system>/cases/`.

| Case | Claims | Stage 1 |
|---|---|---|
| V1 | C001, C007, C018 | excluded: self-limited (only the bulk writer's own JVM) |
| V2 | C008 | designed; PILOT passed (the in-memory `cdc` flag on the coordinating node takes the write path at defaults); **stage 2: true positive** (`verified-OOM · bypass · diagnostic`; heap OOM 3/3 at 2 GiB and 3/3 at 8 GiB; matched control and the rows-per-batch intervention no OOM 3/3; `diagnostic` because the owner did not accept deviation D4, 2026-12-17) |
| V3 | H006, H028 | designed (call-queue holder, isolated from hadoop:C1); **stage 2: true positive** (`verified-OOM · deployment`; NameNode heap OOM and exit 3/3 at 8 GiB and 3/3 at the shipped 30 GiB default; controls and the queue-size intervention no OOM 3/3 each) |
| V4 | H023, H037 | designed (JobHistory loaded-job cache); **stage 2: true positive** (`verified-OOM · deployment`; JobHistory server OOM 3/3 at 2 GiB with halt, and at 4 GiB, 8 GiB and the shipped 30 GiB default; two controls and the claimed-constraint intervention no OOM 3/3; client type corrected to malicious: the verdict rests on scaled history files, the real-job arm was not run, D11) |
| V5 | H030 | excluded: optional connector, client-side only, needs a third-party Azure account |
| V6 | H011 | excluded: the REST gateway is out of HBase scope (owner, 2026-12-07) |

**Counting (owner, 2026-12-17):** the 5 claims of excluded cases are their own class and do not enter k / n; the paper adds the bounds with all of them false and all of them true (DESIGN Amendment 9).

**Stage 2:** after A11's default-heap runs, one fresh agent per designed case; run data under
`/mydata/bl1-verify/<case>/` on the node (this replaces the paths the designs propose; a path is not part of the
design). Verdicts are written here only; the phase-2 candidate lists and indexes are not touched (§3.4).

## Scope screen (DESIGN Amendment 12 (b), 2026-12-18)

`S01`–`S10` are the ten P claims of the scope screen ([`../results/scope-screen/draw.csv`](../results/scope-screen/draw.csv)),
stage 1 only, same brief and layout as the V cases (freeze hashes re-checked after the copy). They have no stage 2 and
are not part of §3.4's k / n. Outcomes and the owner calls each design flags: [`../results/scope-screen.md`](../results/scope-screen.md).

