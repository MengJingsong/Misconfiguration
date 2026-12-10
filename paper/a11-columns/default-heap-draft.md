# A11 draft — OOM at the shipped default heap? (W1)

Generated 2026-12-10 by [`default-heap.py`](default-heap.py) from the `_INDEX.md` files at `b23a1d028`, the case files and `experiments/measure-lib/systems.json`. **First draft for the owner to check by hand; do not edit by hand — fix the source and rerun.** Categories are keyword-extracted from the clause that names the default heap; "check" marks every row where that extraction is not unambiguous (reasons in the last table).

VM-limit rows (owner ruling 2026-12-10: `OutOfMemoryError: Requested array size exceeds VM limit` is not counted as a heap OOM): Cassandra U18, B30 and Hadoop U3, U34 are classified from [`vm-limit-cases.md`](vm-limit-cases.md) (table `VM_LIMIT` in the script) as "yes – heap OOM at default only in an exploratory multi-frame run (1/1); single frame: VM limit" or "no – process lost at default, not a heap OOM (VM limit)".

† Cassandra: the shipped heap is 31,744 MiB on 125 GiB nodes: cassandra-env.sh:51-56 + jvm11-server.options:63 (G1); systems.json said 15,872 MiB until 2026-12-09 (TODO A17), the CMS cap and the auto direct limit there; on nodes with ≈ 31 GiB RAM half of RAM is ≈ 15,872 MiB (e.g. B20 case file:440, ms0640), so which value is "the default" depends on the node each case ran on. The category reads a run at either value; the "Default run at" column marks a row whose only default run is 15,872 MiB as "15,872 MiB only: below the shipped default" (TODO A17; re-runs at 31,744 MiB only for key cases). Such rows are also marked "check".

## Summary

| System | True positives | yes | yes – heap OOM at default only in an exploratory multi-frame run (1/1); single frame: VM limit | no – service loss only | no – process lost at default, not a heap OOM (VM limit) | no – survives | boundary below default | mixed / conditional | not run at default | marked "check" | default run only at 15,872 MiB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| cassandra | 55 | 9 | 0 | 3 | 0 | 4 | 0 | 5 | 34 | 31 | 4 |
| hadoop | 19 | 12 | 0 | 0 | 2 | 0 | 3 | 1 | 1 | 6 | 0 |
| hbase | 11 | 7 | 0 | 1 | 0 | 0 | 1 | 2 | 0 | 3 | 0 |
| **all** | **85** | **28** | **0** | **4** | **2** | **4** | **4** | **8** | **35** | **40** | **4** |

## Rows

| System | Case | Default heap | OOM at default heap? | Default run at | Evidence | Source | Check? |
|---|---|---|---|---|---|---|---|
| cassandra | B6 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:88` | ✔ |
| cassandra | C2 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:98` | check |
| cassandra | C1 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | largest heap named: largest failing direct 640 MiB (4/5) | `…/cassandra/cases/_INDEX.md:99` | check |
| cassandra | S1 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:100` | check |
| cassandra | S2 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | largest heap named: 8 GiB survives | `…/cassandra/cases/_INDEX.md:101` | ✔ |
| cassandra | R1-V | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | largest heap named: 2 GiB survive | `…/cassandra/cases/_INDEX.md:102` | ✔ |
| cassandra | R18 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:110` | ✔ |
| cassandra | B8 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | largest heap named: 2 GiB survives | `…/cassandra/cases/_INDEX.md:112` | ✔ |
| cassandra | R23 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:113` | ✔ |
| cassandra | R12 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:119` | ✔ |
| cassandra | B10 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:120` | ✔ |
| cassandra | U2 | 31,744 MiB on the 125 GiB nodes (G1) † | yes | 31,744 MiB | … At shipped defaults and the automatically resolved budget (heap 31,744 MiB , `MaxDirectMemorySize` 15,872 MiB = 16,642,998,272 B), each unauthenticated v4 connection holding a legal … | `…/cassandra/cases/native_transport_max_concurrent_connections--prelogin-frame-multiplicity/native_transport_max_concurrent_connections--prelogin-frame-multiplicity.md:466` | check |
| cassandra | U3 | 31,744 MiB on the 125 GiB nodes (G1) † | mixed / conditional | 31,744 MiB | … failing heap)** with M scaled to the heap; at 15872 MiB no OOM came within the 180 s window (0/3) but the node was in … | `…/cassandra/cases/items_per_collection--whole-collection-read-materialization/items_per_collection--whole-collection-read-materialization.md:16` | check |
| cassandra | U4 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:123` | ✔ |
| cassandra | R7 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:124` | check |
| cassandra | C5 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:125` | check |
| cassandra | B9 | 31,744 MiB on the 125 GiB nodes (G1) † | no – survives | 15,872 MiB only: below the shipped default | **Largest failing budget.** 1,280 MiB fails 3/3; 15,872 MiB (auto for this 62.7 GiB node) survived the same burst once with ΔU_peak 1,775 MiB. The … | `…/cassandra/cases/native_transport_max_request_data_in_flight--v4-frames-per-connection/native_transport_max_request_data_in_flight--v4-frames-per-connection.md:624` | check |
| cassandra | C4 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:127` | ✔ |
| cassandra | C6 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:128` | ✔ |
| cassandra | B12 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:129` | ✔ |
| cassandra | C7 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:130` | ✔ |
| cassandra | B13 | 31,744 MiB on the 125 GiB nodes (G1) † | yes | 31,744 MiB | A17 re-run at 31,744 MiB: D-T 3/3 direct-buffer OOM (NIO-NET) at 285.3–285.5 s, same first error as stage 2; heap after GC < 170 MiB … | `…/cassandra/default-heap/README.md:50` | check |
| cassandra | R13 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | … loss in the other 2/3 (the node would resolve 31,744 MiB ) \| yes \| | `…/cassandra/cases/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion.md:588` | check |
| cassandra | B15 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:134` | ✔ |
| cassandra | C8 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:135` | ✔ |
| cassandra | R14 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:137` | ✔ |
| cassandra | R20 | 31,744 MiB on the 125 GiB nodes (G1) † | no – service loss only | 31,744 MiB | A17 re-run at 31,744 MiB: D-T 0/3 heap OOM to the frozen cap (first trigger wave + 600 s); 3/3 GC service loss: ≥ 90 … | `…/cassandra/default-heap/README.md:54` | check |
| cassandra | U7 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | Not run: BA ( auto heap 31,744 MiB ; skipped by the §2.7 rule: 8 and 16 GiB did not reach OOM within their caps, … | `…/cassandra/cases/in_select_cartesian_product--modification-IN-product-row-build/in_select_cartesian_product--modification-IN-product-row-build.md:438` | check |
| cassandra | U8 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:142` | ✔ |
| cassandra | U9 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:143` | ✔ |
| cassandra | U10 | 31,744 MiB on the 125 GiB nodes (G1) † | no – survives | 31,744 MiB | … (c = 1/2/4/10 concurrent queries; 16 GiB 3/3); at 31 GiB (pc82's own resolution) no OOM up to c = 48, where the 5 s … | `…/cassandra/cases/default_page_size--unpaged-aggregate-whole-partition/default_page_size--unpaged-aggregate-whole-partition.md:16` | check |
| cassandra | R22 | 31,744 MiB on the 125 GiB nodes (G1) † | yes | 31,744 MiB | A17 re-run at 31,744 MiB: D-T 3/3 heap OOM at W+507–524 s (≈ as fast as at 15,872 MiB, twice the queued blobs: 1,755–1,763 × … | `…/cassandra/default-heap/README.md:51` | check |
| cassandra | B16 | 31,744 MiB on the 125 GiB nodes (G1) † | yes | 31,744 MiB | … endpoint holds at every heap `cassandra-env.sh` resolves, up to 31,744 MiB (ms0611's own default) with 6 concurrent reads, 3/3. Single node, RF 1, aarch64. | `…/cassandra/cases/tombstone_failure_threshold--range-marker-bound-bytes/tombstone_failure_threshold--range-marker-bound-bytes.md:16` | check |
| cassandra | B17 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:149` | ✔ |
| cassandra | R21 | 31,744 MiB on the 125 GiB nodes (G1) † | yes | – | largest failing budget is R16's 15,872 MiB result (U-T OOM 3/3 ...), reused; only the patched P16-T-1 survived at 15,872 MiB | `…/cassandra/cases/memtable_heap_space--stale-btree-updater-pins-discarded-memtables/memtable_heap_space--stale-btree-updater-pins-discarded-memtables.md:547` | check |
| cassandra | C9 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | largest heap named: largest failing direct 7 | `…/cassandra/cases/_INDEX.md:153` | check |
| cassandra | U12 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | no default-heap run named in index, case file or stage-3-b file | `…/cassandra/cases/_INDEX.md:154` | check |
| cassandra | B19 | 31,744 MiB on the 125 GiB nodes (G1) † | no – survives | 31,744 MiB | A17 re-run at 31,744 MiB: D-T 0/3 (one frame's 1.9 GiB request fits; LZ4 fails, connection reset, node alive) · control alive 0/1 | `…/cassandra/default-heap/README.md:49` | check |
| cassandra | B21 | 31,744 MiB on the 125 GiB nodes (G1) † | mixed / conditional | 15,872 MiB only: below the shipped default | … top-K map exists. No OOM at 8 GiB / 15,872 MiB (32 read threads and the 10 s timeout bound it), but the node then … | `…/cassandra/cases/sai_vector_search_max_top_k--unpaged-topk-wide-rows/sai_vector_search_max_top_k--unpaged-topk-wide-rows.md:16` | check |
| cassandra | B20 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | … (design §2.3). What `cassandra-env.sh` would resolve on `ms0640` itself: 15,872 MiB heap / 7,936 MiB direct (not used; the claimed nodes are 4–10 GiB RAM, … | `…/cassandra/cases/indexing_target_page_size--table-mean-page-on-wide-partition/indexing_target_page_size--table-mean-page-on-wide-partition.md:440` | check |
| cassandra | U13 | 31,744 MiB on the 125 GiB nodes (G1) † | mixed / conditional | 15,872 MiB only: below the shipped default | … no SAI index 0/3; 4 GiB/512 MiB OOM 3/3, 15,872 MiB /2 GiB OOM 1/1; cassandra-env.sh pairings (direct ≥ heap/2) all survive at ≈ 0.3 … | `…/cassandra/cases/_INDEX.md:158` | check |
| cassandra | U15 | 31,744 MiB on the 125 GiB nodes (G1) † | yes | 31,744 MiB | A17 re-run at 31,744 MiB: D-T 3/3 heap OOM at W+658–681 s, same chain as stage 2 (two failed flushes, all 32 MutationStage threads parked, … | `…/cassandra/default-heap/README.md:52` | check |
| cassandra | C10 | 31,744 MiB on the 125 GiB nodes (G1) † | mixed / conditional | – | … 4 GiB at 6, 8 GiB at 16; the auto heap (31 GiB ) did not fail up to 120 because replica drops turned the … | `…/cassandra/cases/max_concurrent_range_requests--empty-first-batch-full-page-fanout/max_concurrent_range_requests--empty-first-batch-full-page-fanout.md:16` | check |
| cassandra | R24 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | largest heap named: largest failing heap 2 GiB · verified-OOM · deployment | `…/cassandra/cases/_INDEX.md:162` | ✔ |
| cassandra | B23 | 31,744 MiB on the 125 GiB nodes (G1) † | no – service loss only | 31,744 MiB | A17 re-run at 31,744 MiB: D-T 0/3 heap OOM within 1,200 s; 3/3 GC service loss (hint backlog 257.7–259.6 k = 63 × the 4,096 … | `…/cassandra/default-heap/README.md:53` | check |
| cassandra | U14 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | largest heap named: largest failing heap): heap OOM 3/3 at 8 | `…/cassandra/cases/_INDEX.md:164` | ✔ |
| cassandra | U17 | 31,744 MiB on the 125 GiB nodes (G1) † | no – service loss only | 31,744 MiB | A17 re-run at 31,744 MiB: D-T 0/3 heap OOM within the 2,400 s cap (32 concurrent 13 MB vector-literal INSERTs); 3/3 GC service loss (≥ … | `…/cassandra/default-heap/README.md:58` | check |
| cassandra | B25 | 31,744 MiB on the 125 GiB nodes (G1) † | yes | 31,744 MiB | A17 re-run at 31,744 MiB: D-T 3/3 heap OOM ("Java heap space") after 106–107 profiled tables at 1,750–1,760 s; dumps: ≈ 26.9 k slab regions … | `…/cassandra/default-heap/README.md:55` | check |
| cassandra | B26 | 31,744 MiB on the 125 GiB nodes (G1) † | mixed / conditional | – | All-tables 60 s session OOMs at 15,872 MiB and at 31,744 MiB; single-table 10 s session survives at 4 GiB and 8 GiB (default not run) | `…/cassandra/cases/_INDEX.md:168` | check |
| cassandra | B27 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | largest heap named: largest tested) · verified-OOM · deployment | `…/cassandra/cases/_INDEX.md:169` | ✔ |
| cassandra | B28 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | largest heap named: 12 GiB survives at the 1000-task ca | `…/cassandra/cases/_INDEX.md:170` | ✔ |
| cassandra | B29 | 31,744 MiB on the 125 GiB nodes (G1) † | no – survives | 15,872 MiB only: below the shipped default | … (all answered); OOM up to 12 GiB (Q 48), 15,872 MiB survives via the 5 s read deadline; byte read thresholds on: still OOM · … | `…/cassandra/cases/_INDEX.md:171` | check |
| cassandra | U18 | 31,744 MiB on the 125 GiB nodes (G1) † | yes | 31,744 MiB | A17 re-run at 31,744 MiB: D-T 3/3 heap OOM ("Java heap space" at ByteBufferUtil.read:449) 1.2–1.6 s after sending: 17 frames declaring 1.90 GiB each on … | `…/cassandra/default-heap/README.md:57` | check |
| cassandra | B30 | 31,744 MiB on the 125 GiB nodes (G1) † | yes | 31,744 MiB | A17 re-run at 31,744 MiB: D-T 3/3 heap OOM ("Java heap space" at ForwardingInfo.java:103) at +4.06–4.17 s: two connections, one 27-byte FORWARD_TO frame each declaring … | `…/cassandra/default-heap/README.md:56` | check |
| cassandra | B31 | 31,744 MiB on the 125 GiB nodes (G1) † | not run at default | – | … peers, still rising (V7 at 2,048 MiB only; the shipped heap not run: `Collections.min` over all peers per handshake slows the attack as 1/N, an … | `…/cassandra/cases/_INDEX.md:174` | ✔ |
| hadoop | C1 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … ≈ 117 (16 GiB), ≈ 206–209 3/3 at the shipped default heap (30.0 GiB; predicted 215–251, row O7); 8 GiB: Reader dies, process stays up … | `…/hadoop/cases/_INDEX.md:13` | ✔ |
| hadoop | U2 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … 8, 16 GiB), k = 10–14 3/3 at the JVM-default 30.0 GiB (6–7 handlers holding a builder; predicted 4–5 / 8–11, row O7); `ipc.Server` catches … | `…/hadoop/cases/_INDEX.md:14` | ✔ |
| hadoop | U3 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | no – process lost at default, not a heap OOM (VM limit) | – | VM limit → RM halts (YarnUncaughtExceptionHandler), exit 255, 3/3 at the JVM-default 30.0 GiB; real heap OOM (2 GiB claim) only at ≤ 3 GiB (run); concurrent launches not run | `paper/a11-columns/vm-limit-cases.md (U3 §2–§5)` | check |
| hadoop | U4 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … GiB), **278 / 278 / 307** 3/3 at the JVM-default 30.0 GiB (all inside the predicted bands), caught: the NameNode stays up with the table … | `…/hadoop/cases/_INDEX.md:16` | ✔ |
| hadoop | C5 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … 415 (8 GiB), 738 (16 GiB), 1,277/1,297/1,278 at the shipped default 30.0 GiB (predicted 1,626–1,860; the arrays fill only the old generation, row O7); the … | `…/hadoop/cases/_INDEX.md:17` | check |
| hadoop | U6 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … ≈ 16,717 (16 GiB), ≈ 31,320 2/2 at the shipped default heap (30.0 GiB, after 5–9 min of full-GC thrash; all 1.5–4 % below the … | `…/hadoop/cases/_INDEX.md:18` | check |
| hadoop | C7 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … ≈ 24,825 (16 GiB), ≈ 46,512–46,515 3/3 at the shipped default 30.0 GiB heap (1.49 M calls, 6–7 min), all in the predicted bands; first … | `…/hadoop/cases/_INDEX.md:19` | ✔ |
| hadoop | B8 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | boundary below default | – | heap boundary (3, 3.5] GiB · … % GC without OOM, at 4 GiB and the shipped JVM-default 30.0 GiB the 436,906-entry count cap holds … | `…/hadoop/cases/_INDEX.md:20` | ✔ |
| hadoop | B9 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | boundary below default | – | heap boundary (16, 30.0] GiB · … calls of closed connections keep building); **heap boundary (16, 30.0] GiB **: no OOM in 20 min at … | `…/hadoop/cases/_INDEX.md:21` | ✔ |
| hadoop | B10 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … (4), 74 (8), 69 (16), 60/80 3/3 at the shipped JVM-default 30.0 GiB heap (the last two above their bands, O8; ≥ 90 % STW … | `…/hadoop/cases/_INDEX.md:22` | ✔ |
| hadoop | S1 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … ≈ 1,324 B/block live, R0) → at the ** JVM-default heap (30.0 GiB)** NameNode `OutOfMemoryError: GC overhead limit exceeded` after 453 / 494 / 557 … | `…/hadoop/cases/_INDEX.md:23` | ✔ |
| hadoop | B30 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | boundary below default | – | boundary (16, 30.0] GiB · … caveat; one NameNode exit via `RedundancyMonitor`); none at the JVM-default 30.0 GiB in 15 min (69 % STW) → … | `…/hadoop/cases/_INDEX.md:24` | ✔ |
| hadoop | U31 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … at k = 3,209/3,212/3,209 kept connections 3/3 at the shipped JVM-default heap (30.0 GiB; predicted 2,750–3,700; 0.78 H, 98 % these trees, 100 % STW … | `…/hadoop/cases/_INDEX.md:25` | ✔ |
| hadoop | U11 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … GiB 1/1, 371 / 446 / 371 at the JVM-default 30.0 GiB 3/3, 58 kills of 127 Mi characters (A-max); the restarted RM (recovery off) … | `…/hadoop/cases/_INDEX.md:26` | ✔ |
| hadoop | B13 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | not run at default | – | Tail dropped for the 8 h cap: T7S-def (17:53), X245 (19:50) and I3 at T7S load (the Summary line 43 default-heap "→ OOM" is the stage-1 prediction) | `…/hadoop/cases/yarn.nodemanager.container-diagnostics-maximum-size--stderr-glob-names-joined-capacity-kept/yarn.nodemanager.container-diagnostics-maximum-size--stderr-glob-names-joined-capacity-kept.md:587` | check |
| hadoop | U12 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … exit 1), 136 / 137 / 137 at the JVM-default 30.0 GiB 3/3 (caught; exit 1; Reader OOM with the shutdown wedged 39 min); A-ENV … | `…/hadoop/cases/_INDEX.md:28` | ✔ |
| hadoop | B33 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | mixed / conditional | – | … → "Bug in read selector!", exit 1); at the JVM-default 30.0 GiB k_done = 137 / 137 / 137 — 2/3 OOM (Reader OOM → … | `…/hadoop/cases/_INDEX.md:29` | check |
| hadoop | U34 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | no – process lost at default, not a heap OOM (VM limit) | – | VM limit → NameNode exits 1 at every start, 9/9 at the JVM-default 30.0 GiB (outage does not need the OOM); real heap OOM only with 2³⁰ − 1 keys at 2 GiB (3/3), none at 8 GiB | `paper/a11-columns/vm-limit-cases.md (U34 §2–§5)` | check |
| hadoop | B32 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … GiB (1/1 each); **k = 183–185 3/3 at the JVM-default 30.0 GiB** (≈ 24.8 GB, ≈ 100 % STW minutes, probe timeouts) — no boundary … | `…/hadoop/cases/_INDEX.md:31` | ✔ |
| hbase | B1 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … = 390 / ≈ 791 / ≈ 1,610), shipped 30.0 GiB default heap 3/3 (k = 6,000, 108 KB, 3,043 copies = 99.9 %, 66–74 … | `…/hbase/cases/_INDEX.md:13` | ✔ |
| hbase | B2 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | boundary below default | – | heap boundary 3 GiB · … connections (B4c-6G 3/3, 8 GiB 1/5, 12 GiB 0/3); shipped default 30.0 GiB 0/3 with each load; controls (273 … | `…/hbase/cases/_INDEX.md:14` | ✔ |
| hbase | B3 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … > old gen), 4/5 GiB 1/1, 6 GiB survives; shipped default 30.0 GiB 3/3 with 32 concurrent bomb connections (32 buffers = 99.8 % of … | `…/hbase/cases/_INDEX.md:15` | ✔ |
| hbase | U5 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … at ≈ 31,900 held (+24 s), 4/8/16 GiB 1/1, shipped default 30.0 GiB 3/3 at ≈ 465,000 held (5–6 min); reading controls 0/3; watermarks 512 … | `…/hbase/cases/_INDEX.md:16` | ✔ |
| hbase | B6 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … GiB 1/1 each; 30 × 1,900-Get multis kill the shipped default 30.0 GiB heap at +71–74 s after ≈ 55 s of Full-GC stall 3/3; … | `…/hbase/cases/_INDEX.md:17` | ✔ |
| hbase | B4 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | mixed / conditional | – | … (1 × 256 MiB) and 16 GiB (4×) 1/1; shipped default 30.0 GiB: no RS OOM 0/6 (8 and 16 concurrent 256 MiB frames, 100 … | `…/hbase/cases/_INDEX.md:18` | check |
| hbase | C7 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … of the heap), 4/8/16 GiB 1/1 (k = 5/9/18), shipped 30 GiB 3/3 with k = 30 (+88–130 s; boundary 17–20 Gets); quarter rows, k … | `…/hbase/cases/_INDEX.md:19` | ✔ |
| hbase | S8 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … (8 GiB), 7,982 (16 GiB), 15,075–15,076 3/3 at the shipped default 30.0 GiB (6,100 regions × 3 families); the memstore counter stays ≤ 0.17 % … | `…/hbase/cases/_INDEX.md:20` | ✔ |
| hbase | B9 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | no – service loss only | – | … (+22–80 s), 4 GiB 1/1; 8 GiB and the shipped default 30.0 GiB: GC service loss without OOM (30 raw multis: 18.3 GB of pairs, … | `…/hbase/cases/_INDEX.md:21` | check |
| hbase | B11 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | mixed / conditional | – | … stock `kill -9`: 2 GiB 3/3 (+8–11 s); shipped 30.0 GiB default heap 3/3 (+89–104 s) with 4 concurrent 255 MiB zero puts after memstore … | `…/hbase/cases/_INDEX.md:23` | check |
| hbase | U12 | JVM default 1/4 of RAM = 30.0 GiB on the 125 GiB nodes (all daemons) | yes | – | … ops 100 %; owner ruling 1): 4 GiB 3/3, shipped default 29.8 GiB 3/3; DIGEST byte 82 the same (1/1); bounded 256 MiB frames 0/3, … | `…/hbase/cases/_INDEX.md:24` | ✔ |

## Why "check"

| System | Case | Reasons | Other sources read |
|---|---|---|---|
| cassandra | C2 | direct-memory endpoint: the default direct limit (heap/2) matters too | – |
| cassandra | C1 | direct-memory endpoint: the default direct limit (heap/2) matters too | – |
| cassandra | S1 | direct-memory endpoint: the default direct limit (heap/2) matters too | – |
| cassandra | U2 | index row silent; from case file; direct-memory endpoint: the default direct limit (heap/2) matters too | – |
| cassandra | U3 | index row silent; from case file; case-file clauses ambiguous or disagree (None, no – service loss only, no – survives, not run at default) | case: no – service loss only, no – survives, not run at default; 3-b: no – survives |
| cassandra | R7 | direct-memory endpoint: the default direct limit (heap/2) matters too | – |
| cassandra | C5 | direct-memory endpoint: the default direct limit (heap/2) matters too | – |
| cassandra | B9 | index row silent; from case file; only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB) | – |
| cassandra | B13 | A17 shipped-heap re-run (frozen category); direct-memory endpoint: the default direct limit (heap/2) matters too | – |
| cassandra | R13 | index row silent; from case file | – |
| cassandra | R20 | A17 shipped-heap re-run (frozen category) | – |
| cassandra | U7 | index row silent; from case file | case: not run at default, yes |
| cassandra | U10 | index row silent; from case file | – |
| cassandra | R22 | A17 shipped-heap re-run (frozen category) | case: no – survives, yes; 3-b: not run at default, yes |
| cassandra | B16 | index row silent; from case file | – |
| cassandra | R21 | hand override | case: no – survives |
| cassandra | C9 | direct-memory endpoint: the default direct limit (heap/2) matters too | – |
| cassandra | U12 | direct-memory endpoint: the default direct limit (heap/2) matters too | – |
| cassandra | B19 | A17 shipped-heap re-run (frozen category) | case: yes; 3-b: yes |
| cassandra | B21 | index row silent; from case file; case-file clauses ambiguous or disagree (no – survives, yes); only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB) | case: no – survives, yes |
| cassandra | B20 | index row silent; from case file; case-file clauses ambiguous or disagree (not run at default); only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB) | – |
| cassandra | U13 | index clauses ambiguous or disagree (no – survives, yes); only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB); direct-memory endpoint: the default direct limit (heap/2) matters too | case: no – survives, yes |
| cassandra | U15 | A17 shipped-heap re-run (frozen category) | – |
| cassandra | C10 | index row silent; from case file; case-file clauses ambiguous or disagree (None, no – service loss only, no – survives) | case: no – service loss only, no – survives; 3-b: no – service loss only |
| cassandra | B23 | A17 shipped-heap re-run (frozen category) | case: yes; 3-b: yes |
| cassandra | U17 | A17 shipped-heap re-run (frozen category) | case: no – service loss only, yes |
| cassandra | B25 | A17 shipped-heap re-run (frozen category) | case: no – survives, yes |
| cassandra | B26 | hand override | case: no – survives, yes; 3-b: yes |
| cassandra | B29 | only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB) | case: no – survives, yes |
| cassandra | U18 | A17 shipped-heap re-run (frozen category) | case: no – survives, yes |
| cassandra | B30 | A17 shipped-heap re-run (frozen category) | case: no – survives, yes |
| hadoop | U3 | VM-limit ruling 2026-12-10 (vm-limit-cases.md); keyword rules read "yes" | case: yes; 3-b: yes |
| hadoop | C5 | index clauses ambiguous or disagree (no – service loss only, yes) | case: no – service loss only, yes; 3-b: no – service loss only, yes |
| hadoop | U6 | index clauses ambiguous or disagree (no – service loss only, yes) | case: no – service loss only, yes |
| hadoop | B13 | hand override | case: no – survives, yes |
| hadoop | B33 | index clauses ambiguous or disagree (mixed / conditional) | case: mixed / conditional, no – service loss only, no – survives, yes; 3-b: mixed / conditional, not run at default, yes |
| hadoop | U34 | VM-limit ruling 2026-12-10 (vm-limit-cases.md); keyword rules read "yes" | case: yes; 3-b: yes |
| hbase | B4 | index clauses ambiguous or disagree (no – service loss only, no – survives) | case: no – service loss only, no – survives, yes; 3-b: mixed / conditional, no – service loss only, no – survives, yes |
| hbase | B9 | also states a heap boundary (heap boundary 4 GiB) | case: no – service loss only, no – survives, yes; 3-b: no – service loss only, yes |
| hbase | B11 | index clauses ambiguous or disagree (no – survives, yes) | case: no – survives, yes; 3-b: no – survives, yes |

`…/` = `experiments/OOM-exp/`.
