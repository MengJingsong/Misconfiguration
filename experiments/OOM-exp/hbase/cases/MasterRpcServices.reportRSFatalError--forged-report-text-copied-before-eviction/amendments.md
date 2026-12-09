# B2 — amendments after the freeze (stage 2)

Dates: pc91 clock (MST) with the EST date of the case file. Each amendment is written before the readings it affects.

## A1 — 2026-12-09 (pc91 2026-12-08 22:51 MST): add a 4-connection budget-search load (B4c); the frozen B load stays

**Readings that prompted it (frozen arms, already run):** in B-3G-1 (frozen B load: 4 asynchronous calls of N per wave
on **one** connection) the 4 calls of a wave did not overlap in the master. Their WARN lines came 6.3–6.7 s apart, the
client's `done` times were 6.1–6.6 s apart, the call-queue charge `queueSize` never exceeded one call (268,370,015 B),
and `numActivePriorityHandler` never exceeded 1. The single connection delivers one 256 MiB frame at a time, and the
server needs about 6 s to read one (its Netty cumulation grows in 4 MiB steps, stage-4 order 56), while the handler
finishes a call in about 4 s. So the frozen load runs the calls one after another. §2.5's premise "only one frame at a
time is in the server's decoder, while the handlers overlap" does not hold on this node. The ceiling of §2.4 and the
predicted boundary (4–6 GiB) assume up to 4 calls in the handler at once, which the frozen load cannot reach.

**Change (budget search only):** an added arm **B4c-<heap>** uses the same client, payload, waves (20), gap (2 s), and
4 calls of N per wave, but each call of a wave goes on its **own connection**: 4 `RpcClient` instances, so 4 server
channels, with frames read in parallel and handlers that can overlap. This is the multiplicity the design names (≤ 4
calls in flight, set by the 1 GiB call queue). It changes no constraint, budget or build. Heaps: the upward search of
§2.3 from 4 GiB (4, 6, 8, 12 GiB; ×3 each, 5 if mixed), stopping after two consecutive heaps at 0/3. 3 GiB already
reaches the endpoint with the frozen load (B-3G-1), so B4c-3G runs only if B4c-4G is 0/3. The **D-default** arm runs ×3
with the frozen load, as designed, and ×3 with the B4c load (**D-default-4c**). **D-hprof-B** uses the load that sets the
boundary.

**Kept unchanged:** the frozen B arms (B-3G … with one connection) run as designed. The upward search on that load stops
by §2.7's rule. Predictions for B4c are §2.7's B row (3 G ≥ 2/3, 4 G ≥ 2/3, 6 G uncertain, 8 G 0/3, 12 G 0/3; boundary
4–6 GiB) and §2.7's D-default row (0/3). The frozen B load is now expected to show a lower boundary. It is not given a
new prediction, because its first reading (B-3G-1: exit after 13 serial calls) is already in.

**Outcome rows:** O3 (fewer calls in flight than designed) covers the frozen B load's concurrency of 1. Each B4c run
records the measured concurrency (WARN-line overlap, `queueSize`, `numActivePriorityHandler`, client send/done).

**Harness:** `RsFatalBomb` takes a 6th argument `<connections>` (default 1, which is the frozen behaviour and the
same code path); `run.sh` takes an optional 5th field in a LOADS item (`cpw:waves:bytes:gap:conns`).

## A2 — 2026-12-09 (pc91 00:57 and 02:05 MST): end of the A1 search and the D-hprof-B heap (no load, arm or prediction changed)

Both decisions were written into [`logs/stage2-notes.md`](logs/stage2-notes.md) at the times given, before any reading
they affect; this entry collects them (written 02:20 MST).

1. **00:57 MST (after B4c-12G 0/3, before any D-default-4c reading).** A1's grid is 4, 6, 8, 12 GiB with "stop after two
   consecutive heaps at 0/3". After 12 GiB (0/3) the next heap of the search is the shipped default heap, which A1 already
   runs with the same load (D-default-4c ×3). That arm counts as the next step: if it is 0/3, the search ends there, and no
   16 GiB arm is added. B4c-8G was 1/3 after three runs, so §2.7's "5 if the result is mixed at a boundary step" adds
   B4c-8G-4 and -5 (spec-5).
2. **02:05 MST (after B4c-8G-4/5, before any D-hprof-B reading).** D-hprof-B had been queued at 8 GiB (spec-5) while B4c-8G
   stood at 1/3. With B4c-8G at 1/5, the boundary by §2.7's definition (largest heap with ≥ 1/3 of runs) is 6 GiB, so
   **D-hprof-B6** (6 GiB, the B4c load, heap dump) was added (spec-6). The 8 GiB D-hprof-B had already started and was
   recorded as run.
