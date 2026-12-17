# Cassandra B20 — OOM at the shipped default heap? (A11 check, second batch)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/indexing_target_page_size--table-mean-page-on-wide-partition/indexing_target_page_size--table-mean-page-on-wide-partition.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/B20.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`.

## Draft

- Category: **not run at default**, "Default run at": – (`REPO/paper/a11-columns/default-heap-draft.md:61`, source `CASE:440`).
- Check reason (`default-heap-draft.md:123`): "index row silent; from case file; case-file clauses ambiguous or disagree (not run at default); only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB)"; other sources: "–".

## Proposed

**`not run at default`** (confirm the draft). Not `no – by own bound (not run)`: the case's own arithmetic says the held page grows with the wide partition without a heap-independent cap below 31,744 MiB.

## Which "15,872 MiB" this is

Neither a run nor the shipped value. `CASE:440-443` (and `CASE:188-189`) quote what `cassandra-env.sh` *would* resolve on `ms0640` (62 GiB RAM) — "15,872 MiB heap / 7,936 MiB direct (not used …)". That pair is the CMS-branch cap (the same slip B21's case file corrects in its deviation A1, B21 `CASE:441-448`); under the shipped G1 a 62 GiB node resolves min(½ RAM, 31,744) ≈ 31,744 MiB heap / 15,872 MiB direct. No B20 lifetime used either pair. The draft's keyword hit is on this sentence only.

## Budget actually run

| Run | Heap / direct | Result |
|---|---|---|
| stage 2 T2-1..3 | 2 GiB / 1 GiB | heap OOM 3/3 |
| stage 2 T4-1..3 | 4 GiB / 2 GiB | heap OOM 3/3 |
| stage 2 T5-1..3 | 5 GiB / 2.5 GiB | no OOM 0/3 (whole 4.19 GB page fit, ≈ 70 MiB to spare) |
| stage 2 C, I arms | 2 GiB / 1 GiB | 0/3 each |
| stage 3-b R1–R3 (pc75, 125 GiB) | 2 GiB / 1 GiB | heap OOM 3/3 (+ crash loop on restart 3/3) |
| shipped 31,744 / 15,872 MiB | — | **not run** |

Largest heap run: 5 GiB (survived, for this 4.2 GB partition only).

## Deciding quotes

- `CASE:188-195`: "**Budgets (V7).** What `cassandra-env.sh` resolves on `ms0640` itself (62 GiB RAM): heap 15,872 MiB (the heap_limit / branch), direct 7,936 MiB (record). The design claims nodes of **4–10 GiB RAM** … Each arm sets exactly that pair. … The upward search is bounded by the data / that fits on `ms0640` (≈ 18 GiB free on `/mydata`), not by the mechanism: the page grows with the wide partition up to / 10,000 rows × row size (rows up to the 16 MiB mutation limit), so a larger partition reaches any heap; stage 2 reports / the largest failing heap **for this 4.2 GB partition**."
- `CASE:438-443`: "**Budgets (resolved from `ps`, `run.meta`):** `-Xmx2G` / `MaxDirectMemorySize=1024M` (T2, C2, I2, SHAKE), `-Xmx4G` / / `2048M` (T4), `-Xmx5G` / `2560M` (T5) … What `cassandra-env.sh` would resolve on `ms0640` / itself: 15,872 MiB heap / 7,936 MiB direct (not used; the claimed nodes are 4–10 GiB RAM, §2.3)."
- `CASE:554-555`: "| T at 4 GiB / 2 GiB | heap OOM **3/3** (largest failing heap for this 4.2 GB partition) |" / "| T at 5 GiB / 2.5 GiB | 0/3 (boundary: the whole 4.19 GB page fits with ≈ 70 MiB to spare) |"
- `CASE:577-579`: "The / failure grows with the wide partition (up to 10,000 rows × row size per page), so a larger partition reaches any heap; / the boundary reported here (fails at 4 GiB, survives at 5 GiB) holds for this 4.2 GB partition only."
- `3B:36-38`: "Heap coverage scales with the wide partition (page up to 10,000 rows × row size), so a larger partition / reaches larger heaps (5 GiB survived for this 4.2 GB partition)."
- `3B:197`: "Not run: the 4 GiB and 5 GiB arms (stage 2 covers the heap range), multi-node topology."
- `IDX:157`: "4 GiB OOM 3/3; 5 GiB survives (boundary for this 4.2 GB partition only)".

## Own-bound check (why not `no – by own bound`)

The only caps the case names on the held page are 10,000 rows per page and ≤ 16 MiB per row (mutation limit): 10,000 × 16 MiB ≈ 156 GiB ≫ 31,744 MiB. To fill 31,744 MiB with 1 MiB rows needs one page of ≈ 31,000 rows — above the 10,000-row ceiling — so a run at the shipped heap would need rows of ≥ ≈ 3.2 MiB (e.g. 10,000 × 4 MiB ≈ 40 GB wide partition, plus ≳ 12 M small partitions so the table-wide mean row stays ≤ 32 MiB / 10,000 ≈ 3.4 KB and K reaches 10,000; the case's skew rule `CASE:215` scaled, my arithmetic, not run). That is a larger dataset, not a heap-independent bound; the case explicitly predicts "a larger partition reaches any heap". So no own bound keeps the memory below the budget, and the row stays unmeasured.

The 5 GiB survival does not carry to the default either: the load (partition size) must scale with the heap, and it was fixed at 4.2 GB.

## Conflicts and resolution

1. Only one keyword hit (the 15,872 MiB "would resolve" sentence) and it is explicitly "not used": no conflict, the draft category stands; the check flag is the script's 15,872 MiB rule only.
2. Side note for the owner (not part of the category): `CASE:188` and `:443` give the CMS-branch pair (15,872 / 7,936 MiB) as what `cassandra-env.sh` resolves on a 62 GiB node; under the shipped G1 it is ≈ 31,744 / 15,872 MiB. Same correction as B21's A1 and check-proposals D6 (C2). Not used by any run, so no result changes.
3. Feasibility if the owner wants a reading (B batch): pc75-class node (125 GiB RAM, 710 GB free, `3B:88`) can hold a ≈ 40 GB wide partition; the 3-b confirm needed no operator step (`3B:80-81`), so a scaled dataset + one `CREATE INDEX` is the whole test. Likelihood of OOM is high by the case's arithmetic, but per handoff step 5 it stays "not measured" until run.

## Confidence

**High** (no run above 5 GiB; held memory scales with the data, not capped below the shipped heap).
