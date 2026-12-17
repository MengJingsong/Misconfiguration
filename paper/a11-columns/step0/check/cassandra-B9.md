# Cassandra B9 — OOM at the shipped default heap? (A11 step 0 check)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/native_transport_max_request_data_in_flight--v4-frames-per-connection/native_transport_max_request_data_in_flight--v4-frames-per-connection.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/B9.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`.

## Draft

- Category: **no – survives**, "Default run at": "15,872 MiB only: below the shipped default" (`REPO/paper/a11-columns/default-heap-draft.md:38`, source `CASE:624`).
- Check reason (`default-heap-draft.md:119`): "index row silent; from case file; only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB)".

## Proposed

**`mixed / conditional`** (fallback, if the owner requires the heap itself to be 31,744 MiB for a direct endpoint: **`not run at default`**). Either way **not `no – survives`**.

At the shipped *direct* limit (15,872 MiB), with a 4 GiB heap in both runs:
- the verified test shape (one burst of 128 connections × one 15 MiB v4 frame, a load sized for a 1,280 MiB direct limit and not scaled up) **survived 1/1** (stage 2 calibration `cal128`; Netty use peaked at ≈ 1,775 MiB, about 11 % of the limit);
- the half-sent-frame variant (≈ 1,000 connections, each holding a 15 MiB frame minus its last byte; load scaled to D/16 MiB) **reached the endpoint 1/1** (stage 3-b `HS-auto`: Netty `OutOfDirectMemoryError` used = max = 16,642,998,272 B → forced heap OOM → `kill -9`).

No B9 run used the shipped 31,744 MiB heap.

## Budget actually run

| Run | Heap | Direct | Result |
|---|---|---|---|
| stage 2 `T_r1–r3` (verified arm) | 4,096 MiB | 1,280 MiB (explicit) | direct OOM 3/3 |
| stage 2 `cal128` | 4,096 MiB | auto = 15,872 MiB | survived 1/1 (128-connection burst) |
| stage 3-b `PA-1`, `OPT-1` | 4,096 MiB | 1,280 MiB | direct OOM 1/1 each |
| stage 3-b `HS-auto` | 4,096 MiB | auto = 15,872 MiB (pc75, 125 GiB) | direct OOM 1/1 (half-sent variant) |

The "15,872 MiB" in the draft is the **direct** limit, not the heap: the draft (and the A17 README) read it as a heap of 15,872 MiB. The 15,872 MiB direct limit *is* the shipped direct limit on the 125 GiB nodes (31,744 / 2), so for this direct-memory endpoint the shipped direct budget was in fact run; only the heap was below default (4 GiB, ≈ 1/8 of the shipped heap).

## Deciding quotes

- `CASE:164-165`: "| heap | **budget** | **4,096 MiB** (calibration and V arms); 8,192 MiB only in the upward boundary arms (§2.5 step 6) |" / "| `MaxDirectMemorySize` | **budget (dial)** | calibration: **auto** (not passed; `cassandra-env.sh` resolves ¼·RAM capped at 31,744/2 = **15,872 MiB** on the m400, record from `VM.flags`); V arms: **D\*** from the calibration rule, a ladder value ≥ 512 MiB |"
- `CASE:455`: "| Heap | `-Xms4096M -Xmx4096M` (MaxHeapSize 4,294,967,296) in every arm |"
- `CASE:463`: "### 3.3 Calibration (heap 4,096 MiB, direct auto = 15,872 MiB)"
- `CASE:470`: "| `cal128` | 128 × 1 | NONE | 12.0 s | 735 MiB (49) | 49 | **1,775 MiB** (at +3.0 s) | 1,047 MiB | 130 / 274 |"
- `CASE:622` (V7): "heap 4,096 MiB, direct 1,280 MiB (≥ 512 MiB standing rule); the 15,872 MiB auto budget survived (`cal128`, 1 run)"
- `CASE:624-628`: "**Largest failing budget.** 1,280 MiB fails 3/3; 15,872 MiB (auto for this 62.7 GiB node) survived the same burst once with ΔU_peak 1,775 MiB. The design's upward search was not triggered (rule 5), so the boundary between 1,280 MiB and ≈ 2 GiB … is **untested**. More connections should move the boundary up roughly 16 MiB per concurrently reading connection (≈ 128 connections reached ≈ 1.8–2 GiB of Netty memory here), but that is a prediction, not a reading."
- `3B:95-97`: "Two claim tests reached the same endpoint, each 1/1: the same burst as 15 MiB OPTIONS frames **before STARTUP** (`OPT-1`), and, at the **auto direct limit of 15,872 MiB**, ≈ 1,000 connections that each sent a 15 MiB frame minus its last byte (`HS-auto`)."
- `3B:116-118`: "**Budgets (V7, as the verified arm):** `-Xms4096M -Xmx4096M`, `MAX_DIRECT_MEMORY_SIZE=1280M` → … in `SHAKE-*`, `PA-1`, `OPT-1`; `HS-auto` left it unset, which resolved to **16,642,998,272 B = 15,872 MiB** (the same value as stage 2's auto calibration; `cassandra-env.sh` takes it from the node's RAM, not from the explicit heap)."
- `3B:171`: "| `HS-auto` (claim test) | `half exec`, 1,100 connections planned (138 addresses), frames left one byte short | **auto = 15,872 MiB** | same | **+6.24 s** / +6.84 s / +8.98 s | `used: 16642998272, max: 16642998272` | … K 0; ΔU 13,104 MiB at +5.0 s; heap ≤ 273 MiB |"
- `3B:233-234`: "Observed instead: at a 4 GiB heap on a 125 GiB node the auto limit is 15,872 MiB, and the half-sent variant still reached it."
- `IDX:126` (3-b column): "confirmed 1/1 at direct 1,280 MiB; half-sent variant also 1/1 at the auto 15,872 MiB"

## Conflicts and resolution

1. **Draft "no – survives" vs the sources.** The survival (`cal128`) is a single run of a fixed 128-connection burst designed for a 1,280 MiB limit; it peaked at ≈ 1,775 MiB of a 15,872 MiB limit. The case itself says the larger budget was not searched and that more connections should raise the failing point (`CASE:624-628`). By the handoff's own rule (`REPO/paper/a11-columns/HANDOFF-default-heap.md` step 1, "小堆存活所以出厂堆也存活" only if the load does not scale and the surviving run was not cut short by its operation count), this survival is not a bound: the load did not scale with the budget. And stage 3-b's `HS-auto` reached the endpoint at the same shipped direct limit. So `no – survives` is not supported.
2. **A17 README** (`REPO/experiments/OOM-exp/cassandra/default-heap/README.md:30`): "Not re-run: B9 and B29 (survive at 15,872 MiB; a larger heap cannot make them OOM sooner, so they stay "no – survives" with the 15,872 MiB label)". For B9 this reads 15,872 MiB as the heap; it was the direct limit, with a 4 GiB heap, and it ignores `HS-auto`. Flag to the owner: the A17 decision not to re-run B9 rests on that reading. (B29 not checked here.)
3. **Handoff table** (`HANDOFF-default-heap.md`, "无凭据 … 不 OOM：Cassandra B9、B19") counts B9 as no-OOM in the no-credential 19; under this proposal it moves to mixed (or not run).
4. **Why `mixed / conditional` rather than `yes`:** the instruction allows `yes` only for a run at the shipped heap or larger; the heap was 4 GiB, and the OOM at the shipped direct limit came from the variant (n = 1), while the verified shape survived (n = 1). For a direct endpoint the heap matters little here (Netty's counter limit = `MaxDirectMemorySize`, `3B:116-118`; the in-flight limit heap/10 stayed irrelevant, K ≤ 45 MiB in all three OOM lifetimes, `3B:226`), which is why I put `mixed / conditional` first; if the owner reads "not at 31,744 MiB heap" strictly, use `not run at default`.
5. **Mechanism note:** the half-sent variant pins the same holder (cumulation buffer in the v4 decoder) but is close to U2's mechanism (U2 = the same before STARTUP, `yes` 3/3 at 31,744 / 15,872 MiB). If the owner treats `HS-auto` as outside B9's verified shape, the row becomes "survived 1/1 at the shipped direct limit, 4 GiB heap, load not scaled" → `not run at default` is then the honest category, still not `no – survives`.

## Premise / condition flag

The verified burst needs a direct limit ≤ ≈ 1,280 MiB (an explicit `MAX_DIRECT_MEMORY_SIZE` or a ≤ 5 GiB-RAM node; `3B:14-16`, "**occasional**"); only the half-sent variant removes that condition at the shipped direct limit, n = 1 (`3B:258-260`).

## Confidence

**Medium** on the choice between `mixed / conditional` and `not run at default`; **high** that `no – survives` (and the "15,872 MiB heap" reading) is wrong.
