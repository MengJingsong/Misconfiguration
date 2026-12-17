# Cassandra B21 — OOM at the shipped default heap? (A11 check, second batch)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/sai_vector_search_max_top_k--unpaged-topk-wide-rows/sai_vector_search_max_top_k--unpaged-topk-wide-rows.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/B21.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`;
`A17` = `REPO/experiments/OOM-exp/cassandra/default-heap/README.md`.

## Draft

- Category: **mixed / conditional**, "Default run at": "15,872 MiB only: below the shipped default" (`REPO/paper/a11-columns/default-heap-draft.md:60`, source `CASE:16`).
- Check reason (`default-heap-draft.md:122`): "index row silent; from case file; case-file clauses ambiguous or disagree (no – survives, yes); only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB)"; other sources: "case: no – survives, yes".

## Proposed

**`boundary below default`** (heap boundary (4, 8] GiB), "Default run at" kept as **15,872 MiB heap only: below the shipped default**.
Fallback if the owner wants a survival shown only by name: `no – survives` (as B29, the same pattern: `default-heap-draft.md:73`).
Not `mixed / conditional`: no run at or above 8 GiB reached an OOM; the "yes" keyword comes from the 2 GiB and 4 GiB OOMs.

- OOM: 2 GiB 5/5 (c = 12), 4 GiB 3/3 (c = 32).
- No OOM: 8 GiB to c = 64 (1/1, CAL-8G), **15,872 MiB heap to c = 128 (1/1, CAL-15872M)**, the node serving ≈ 0 queries.
- No run at 31,744 MiB.

## Which "15,872 MiB" this is

It is the **heap** (arm A, `MAX_HEAP_SIZE` 15,872M, the design's top upward step), and the direct limit in every lifetime was also 15,872 MiB (resolved by `cassandra-env.sh`, which is the shipped direct limit). ms0604 has 64,249 MiB RAM, so its own shipped heap is 31,744 MiB; the case says so itself (`CASE:447`). So the heap run is ½ of the shipped heap; the direct limit is the shipped one, but the endpoint is a heap endpoint, so the direct value does not matter.

## Budget actually run

| Run | Heap | Direct | Load | Result |
|---|---|---|---|---|
| CAL-2G, T-2G ×3 | 2,048 MiB | 15,872 MiB (auto) | c = 12 ANN LIMIT 1000, 120 KiB rows | heap OOM 5/5 |
| CAL-4G, REP-4G ×2 | 4,096 MiB | 15,872 MiB | c up to 32 | heap OOM 3/3 at c = 32 |
| CAL-8G | 8,192 MiB | 15,872 MiB | steps 16–64 × 45 s | no OOM, 9 queries served, max 26 % STW |
| CAL-15872M | 15,872 MiB | 15,872 MiB | steps 32, 48, 64, 96, 128 × 45 s | no OOM, 0 served, old gen after GC 13.4–14.7 GiB, max 16 % STW |
| (shipped) | 31,744 MiB | 15,872 MiB | — | not run |

## Deciding quotes

- `CASE:20-22` (Summary): "No OOM at 8 GiB / 15,872 MiB (32 read threads / and the 10 s timeout bound it), but the node then serves ≈ 0 queries."
- `CASE:255-256`: "**Upward search:** 4,096 MiB, 8,192 MiB, then **15,872 MiB** (what `cassandra-env.sh` resolves for this node, G1 / `heap_limit` 15,872 since ½ RAM exceeds it)" — the design used the CMS cap; corrected by A1:
- `CASE:441-448` (A1): "The resolved `-XX:MaxDirectMemorySize` on `ms0604` / is **15,872 MiB**, not 7,936 MiB … Also noted, no change: / the automatic heap for this node is 31,744 MiB (not 15,872 MiB); `CAL-15872M` stays the design's top step of the / upward search."
- `CASE:345`: "| `CAL-15872M` | A | 15,872M | T | steps `32:45,48:45,64:45,96:45,128:45` | 1 (if time) |"
- `CASE:286`: "**15,872 MiB:** c ≈ 50 needed > 32 READ threads × 3 V ≈ 11 GiB worst case → **predicted no OOM** (the boundary)."
- `CASE:287-289`: "the implicit / bounds are 32 READ threads × 3 V ≈ 11 GiB (replica side), 128 NTR threads × 3 V ≈ 44 GiB (coordinator side), the / ≈ 132 MiB of pending responses to self (the rest are dropped after being built), and the 10 s timeout."
- `CASE:567-569`: "**CAL-15872M** (09:12–09:17, arm A, 15,872M, … steps 32, 48, 64, 96, 128 × 45 s). **No OOM** up to / c = 128; **0 queries served**, 1,865 failures (all fast self-response drops or 10 s timeouts); old gen after GC / 13.4–14.7 GiB; ReadStage active capped at 32; max 16 % STW over 60 s."
- `CASE:585-589`: "**Budget search summary** (heap; direct resolved 15,872 MiB in all): **2 GiB: OOM 5/5 at c = 12** … **4 GiB: OOM 3/3 at c = 32** …, **8 GiB: no OOM to c = 64**, / **15,872 MiB: no OOM to c = 128** — at these heaps the 32 ReadStage threads and the 10 s timeout (replica reads / cancelled) bound the live set below the heap, and the node serves ≈ 0 queries. The largest heap that reaches the / endpoint is **4 GiB**; the boundary lies between 4 and 8 GiB."
- `CASE:659` (V7): "Largest failing heap 4 GiB (3/3); 8 GiB and 15,872 MiB: no OOM to c = 64 / 128 (boundary)"
- `3B:32`: "8 GiB and 15,872 MiB did not OOM (32 READ threads + 10 s timeout bound it), but served ≈ 0 queries"
- `A17:33`: "B21 and U13 (mixed at 15,872 MiB; to the owner if needed)" — A17 did not re-run it.

## Does the 15,872 MiB survival carry to 31,744 MiB?

- **Load scaling with the heap:** for the tested load, no. The live set is bounded by things that do not grow with the heap: `concurrent_reads` 32 (ReadStage saturated at 32 from c = 32 on, `CASE:569`), the 10 s range timeout that cancels replica reads and frees their maps, and the 128 MiB self-endpoint reserve that drops responses after build. Case arithmetic: 32 × 3 V ≈ 32 × 351 MiB ≈ 11 GiB (`CASE:286`) < 31,744 MiB. Raising c beyond 32 only queues queries (c = 128 at 15,872 MiB: no OOM).
- **Cut short by a time/operation cap:** not in the B23 sense. Each step ran 45 s at a steady state (threads saturated, timeouts cycling); the live set does not accumulate over time, so a longer run would not change it.
- **Margin caveat:** old gen after GC at 15,872 MiB was 13.4–14.7 GiB (85–93 % of the heap), above the 11 GiB estimate; G1 old gen after a young/mixed GC includes uncollected garbage, so this is not the live set, but the 15,872 MiB survival was not by a wide margin. At 31,744 MiB the same heap-independent bound leaves ≥ 2×.
- **Condition (flag):** V (bytes per top-K result) is set by the attacker's row size; the tested 120 KiB rows were chosen to keep each response under the 128 MiB `internode_max_message_size` so queries succeed. IC-OVER (`CASE:577-581`) shows 1,000 × 256 KiB rows build a 262 MB response before the size check rejects it, so a larger-V load (not aimed at served queries) would raise the 32-thread bound; it was not run at ≥ 8 GiB. The survival therefore holds for the verified load shape, not for every load.

## Conflicts and resolution

1. **"no – survives" vs "yes" in the case file**: different heaps, not a conflict. OOM at ≤ 4 GiB, no OOM at 8 and 15,872 MiB. With an explicit boundary (4, 8] GiB and survival above it, the script's own convention is `boundary below default` (no OOM at the default + a stated heap boundary; same as C10 and Hadoop B8).
2. **"Default run at" label**: the only near-default run is 15,872 MiB heap (½ the shipped heap), so the "below the shipped default" label is correct; the category rests on the heap-independent bound above, not on a 31,744 MiB run.
3. **Service**: at 8 GiB and 15,872 MiB the node serves ≈ 0 queries but STW is 16–26 %, below the 90 % GC-service-loss criterion (`CASE:674-675`), so `no – service loss only` does not apply either.

## Confidence

**Medium-high** that no OOM is expected at 31,744 MiB for the verified load (heap-independent bound); **medium** on the label (`boundary below default` vs `no – survives`), and on the caveat that a larger-row load was never tried at ≥ 8 GiB.
