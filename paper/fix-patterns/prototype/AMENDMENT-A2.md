# Amendment A2 (2026-12-17): collector-aware heap capacity

This amends `DESIGN.md` (F1) §2.3 and §5.3, and `AMENDMENT-A1.md` §3. The owner approved it on 2026-12-17. No ledger
arm that counts as a result had run when it was made: only STOCK and OFF calibration runs and smoke tests had.

## 1. Why

- **The smoke.** In a D1 smoke on the Hadoop NM (2 GiB, Parallel GC, `hooks/hadoop/smoke/`), D1 admitted 1,421,155,576 B
  of charges at N = 296,060 files. That is below B = 1,786,861,772 B, and the NM still ran out of heap.
- **The old generation.** The old generation of the 2 GiB Parallel heap is 1,398,272 KB. In STOCK, the H-B8 component
  alone already fills it to 1.36–1.40 GB.
- **The design error.** F1 sized B from Xmx, so B exceeds the space that long-lived data and large arrays can occupy
  under a generational collector. F1 did not consider the collector.

## 2. Change

Let **H** be the heap capacity available to long-lived data:

| Collector | H |
|---|---|
| Parallel, CMS (generational) | the old generation's max capacity (`MemoryPoolMXBean` "PS Old Gen" / "CMS Old Gen" `getUsage().getMax()`), read at the OFF idle warm-ups |
| G1 | Xmx (`a18.xmx`) |

H replaces Xmx in every formula of the summed budget and the combined attack:
- **Budget:** B = 0.85 × H − Σ cache caps − L_base. Before, it used 0.85 × Xmx. B is passed to the ledger explicitly as
  `-Da18.budget` (ERRATUM-F1 E-Q6), so the library does not change.
- **Combined component size:** s = min(0.6 × (H − L_base), 0.95 × B).
- **The A1 §3 window:** F = H − L_base. The component criterion r < about 1.55 is unchanged.
- **Feasibility rule** (HB-S8 pool, §2.3): it uses the new B.

Not changed:
- **BREAKER** keeps the Elasticsearch definition: heap used against 0.95 × Xmx.
- **The THROWER, PERSITE and PARTITION** arms take the new B. PARTITION gets B/k.
- **The single-case attacks** keep their case sizes.

Every Hadoop F2 value that depends on B or s is recomputed: δ, K8, the H-C1 connection count c, the D1 thresholds, and
the restated §5.2/§5.3 cells. The combined STOCK calibration is rerun at the new s: each component alone ×3, the
combined attack, and the combined matched controls ×3.

## 3. Prediction cells

Before sign-off, the F2 package restates the §5.2/§5.3 Hadoop cells with the new numbers.
- A cell whose stated reason no longer holds becomes **x**: no prediction, run and reported. This covers changes from
  A1, from the new BREAKER check at `checkDataLength`, from node-wide reclaim and from A2.
- No new confident prediction is written after seeing STOCK data.

## 4. Later systems

- Cassandra 5.0 runs G1 by default, so H = Xmx there.
- HBase applies the same rule at HBase F2, according to its collector. The RS 2 GiB / 4 GiB decision (O-RS, E4) uses
  the new B.
