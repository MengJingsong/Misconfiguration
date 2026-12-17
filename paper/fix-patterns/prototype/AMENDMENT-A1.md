# Amendment A1 (2026-12-17): the Hadoop combined attack and the component criterion

This amends `DESIGN.md` (F1) §5.3. The owner approved it on 2026-12-17. No ledger arm had run when it was made:
only STOCK and OFF calibration runs had.

## 1. Why

- Under the §5.3 construction rule, the H-B13 component reached the endpoint **alone** in STOCK:
  - at N13 = 388,860 files, 2 of 2 runs;
  - at N13 = 296,060 files (listing + join held bytes, the 2026-12-17 ruling), 2 of 2 runs.
- The OOM is in the join's short-lived copies (`ContainerLaunch:780`), made while the listing is still held.
- Under the rule, the Hadoop NM pair H-B8 + H-B13 is **not constructible**. That is recorded and reported, not counted
  as a miss (`hooks/hadoop/f2/F2-CALIBRATION.md` §4a).

The cause is the choice of component. H-B13 is an amplification case with a transient peak far above its held bytes,
so no s puts it "alone safe" and "combined over the heap" at once (§3 below). H-B13 stays a single case with all its
§4.2 arms.

## 2. Change

- The Hadoop combined attack runs on the NodeManager with the components **H-B8** (cache keys, held) and **H-C1**
  (stalled IPC frames, one `ByteBuffer.allocate(dataLength)` held per connection at `Server.java:2544`).
- The H-C1 component targets the NM's own IPC server. The code is the same `org.apache.hadoop.ipc.Server`.
- **H-C1 component:**
  - c = ⌈s / frame⌉ connections, each declaring a frame of `frame` bytes (≤ `ipc.maximum.data.length`) and then
    stalling.
  - The charge point is the reviewed final row `derive-review/final/H-C1.final.yaml`, which matches the F1 §3.2
    reference row.
  - The owner is the connection, and release is frame completion or `closeConnection`.
- **Order:** H-B8 fills and holds, then the H-C1 connections open.
- Everything else in §5.3 is unchanged:
  - s = min(0.6 × (Xmx − L_base), 0.95 × B);
  - each component alone ×3 in STOCK must not reach the endpoint;
  - the calibration steps;
  - the arms (STOCK, SIMPLE, BREAKER, PERSITE, PARTITION, D1, D1_NOGC) and the components-alone arms;
  - the §5.3 Hadoop prediction cells, read with "the listing" → "the H-C1 frames". They are re-stated in the F2 package
    before sign-off.
- H-C1 is also kept for D4 (direction 4) on its own case, as before.
- If the H-C1 component cannot be mounted against the NM, or does not hold s alone in STOCK, the Hadoop combined test is
  reported as not constructible. There is no further substitution.

## 3. Why 0.6, and the component criterion (rationale added; s is not changed)

Let F = Xmx − L_base be the free heap, with B ≈ 0.85·Xmx − L_base. On the Hadoop NM (F2 draft), F ≈ 2,011 MiB and
B ≈ 1,704 MiB ≈ 0.85 F.

| Condition | Meaning | Bound on s |
|---|---|---|
| (1) Combined reaches the endpoint in STOCK | STOCK OOMs when about 0.88–0.97 F is held | 2s ≥ about 1.1 F → s ≥ about 0.55 F |
| (2) PARTITION separable | each component alone exceeds B/2 | s > B/2 ≈ 0.42 F |
| (3) D1 admits a component alone | otherwise "alone safe" fails under D1 | s + margin < B → s < about 0.84 F |
| (4) A component alone is safe in STOCK | its peak stays below the OOM point with a margin | peak < about 0.85 F |

- For a component whose peak equals its held bytes, the feasible window is about **0.55 F to 0.8 F**. s = 0.6 F sits at
  its low edge, which gives the most margin alone and a combination of 1.2 F.
- The value 0.6 was set a priori in F1, and it is **not changed** after seeing STOCK data.
- **Component criterion.** Let r be the ratio of a component's peak to its held bytes. Conditions (1) and (4) together
  need r · 0.55 F < 0.85 F, i.e. **r < about 1.55**.
  - H-B13 at N13 = 296,060 holds about 1.27 GB and peaks above the heap: r > 1.6.
  - Retained and per-connection holders (H-B8, H-C1) have r ≈ 1.
  - Any later component is screened with this criterion first. The same criterion classifies every true positive in the
    composability analysis (A18).
- **k components** (a possible later extension): each component holds s = 1.2 F / k, and PARTITION caps each at B/k
  (ERRATUM-F1 E-Q7).
