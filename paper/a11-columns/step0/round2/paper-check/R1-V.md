# R1-V paper check: memtable_offheap_space + file_cache_size at defaults (convergence · standing-pool)

Case file: `REPO/experiments/OOM-exp/cassandra/cases/convergence/memtable_offheap_space+file_cache_size--default/memtable_offheap_space+file_cache_size--default.md`
(below `case.md`). Index: `cases/_INDEX.md:102`. Stage 3-b: `stage3b-client-trigger/R1-V.md`. Source: Cassandra 5.0.9 on pc89
`/mydata/s4/cassandra-base/`, paths below `src/java/org/apache/cassandra/` (S = that prefix). Read 2026-12-17; no runs.

## 1. Existing readings

Every arm ran under a **cgroup `memory.max` = L** around the JVM. The endpoint is the kernel memcg OOM-kill, not a JVM
`OutOfMemoryError` ("No `OutOfMemoryError` and no ERROR line in any arm", `case.md:181`). Heap / direct / L in MiB:

| Platform, family | Heap / direct / L | Result | Source |
|---|---|---|---|
| apt149, B (heap 60 % of L, withdrawn) | 2048 / 1024 / 3413 | memcg kill 3/3 | `case.md:132-134` (withdrawn `:18-25`) |
| apt149, B | 2048 / 1024 / 3500 | memcg kill 1/1 | `case.md:138` |
| apt149, B | 2048 / 1024 / 4096 | alive 1/1 (86.3 %) | `case.md:139` |
| apt149, A (L = 2 × heap) | 768 / 384 / 1536 | kill 1/5 | `case.md:152-153` |
| apt149, A | 1024 / 2048, 1536 / 3072, 2048 / 4096 | alive 1/1 each (92.0 / 88.9 / 86.3 %) | `case.md:149-151` |
| **pc96, A-768 (verified)** | 768 / 384 / 1536 | **memcg kill 3/3**; M_only, F_only 0/6; `file_cache_size` 64 MiB 0/3 | `case.md:266-268, 308-310, 326-334` |
| pc96, A | 896 / 1792, 960 / 1920 | kill 1/1 each | `case.md:269-270` |
| pc96, A | 1024 / 2048 | kill 3/3 | `case.md:271, 312` |
| pc96, A | 1536 / 3072 | alive 0/3 (92.3–93.1 %) | `case.md:311` |

**No run at 31,744 MiB heap / 15,872 MiB direct exists, and no run without a container.** The largest heap run is
2,048 MiB. The design records the shipped heap formula only as "`min(½ RAM, 15872 MiB)` … from `free -m`, i.e. host RAM, not
a cgroup limit" (`design/R1V-design.md:26`, pre-G1-correction figure). Index: "With container = 2 × heap: heaps 1–2 GiB
survive" (`_INDEX.md:102`; on pc96 1,024 fails 3/3, so the pc96 survival starts at 1,536).

## 2. What the mechanism holds

Resident memory of the process = pre-touched heap H + JVM native baseline B + chunk-cache pool F + off-heap memtable M
+ load overhead (`case.md:172-174`). The kill happens when that sum reaches the container's L, with **each pool under its
own cap** (`case.md:43-47, 314-317`). The held memory does not grow with time or load beyond the caps.

| Term | Default | Fixed / derived | Value at the shipped budget | Source |
|---|---|---|---|---|
| H (heap) | min(½ RAM, 31,744) with G1 | RAM-derived, capped | **31,744 MiB** (pc89: 128,850 MiB RAM by `free -m`) | `conf/cassandra-env.sh:56,60-62` |
| Direct limit | heap_limit / 2 | heap-derived | **15,872 MiB** | `conf/cassandra-env.sh:62` |
| M (off-heap memtable, JNA `Native.malloc`) | `memtable_offheap_space` = maxMemory / 4 | heap-derived | **7,936 MiB** counted; writers block at the limit, release after flush | `S/config/DatabaseDescriptor.java:584`; `S/utils/memory/MemtablePool.java:151-156`; `S/utils/memory/MemtableAllocator.java:169-187`; `S/utils/memory/MemoryUtil.java:83` |
| F (chunk cache, `allocateDirect` 8 MiB chunks) | `file_cache_size` = min(512, maxMemory / 4) | heap-derived, **fixed cap 512** | **512 MiB** (beyond it buffers are allocated on request and freed) | `S/config/DatabaseDescriptor.java:577`; `S/utils/memory/BufferPools.java:38-39`; `S/utils/memory/BufferPool.java:438-460`; `conf/cassandra.yaml:757` |
| Networking pool (direct) | min(128, maxMemory / 16) | fixed cap | 128 MiB | `S/config/DatabaseDescriptor.java:574` |
| On-heap memtable part | `memtable_heap_space` = maxMemory / 4 | heap-derived | 7,936 MiB, **inside** the heap | `S/config/DatabaseDescriptor.java:587` |
| Enabling settings | `memtable_allocation_type: heap_buffers`, `file_cache_enabled: false` | shipped values | **neither pool exists at the shipped settings**; the case needs both changed | `conf/cassandra.yaml:825, 742`; `S/config/Config.java:499, 524` |

Measured ratio U / C: chunk-cache U = pool size (`case.md:165-166`); memtable-attributable native ≈ 500 MiB at C = 512
(`case.md:167-171`), i.e. ≈ 1 × its cap including glibc retention (`MALLOC_ARENA_MAX=4`, `conf/cassandra-env.sh:143-144`).

## 3. Bounds that do not grow with the heap

- **Host RAM, not a container.** The shipped deployment has no cgroup limit; the budget the pools compete for is host RAM,
  128,850 MiB on pc89 (125 GiB class, pc96 likewise `case.md:255`). Under family A the native share was L − H = H; at the
  shipped budget it is 128,850 − 31,744 = **97,106 MiB = 3.06 × H**.
- **`file_cache_size` is capped at 512 MiB** (fixed, `DatabaseDescriptor.java:577`).
- **The memtable pool is a hard counted limit** (writers wait on `hasRoom`, `MemtableAllocator.java:185-187`), so M does
  not grow with write rate or duration; only its cap scales (¼ heap).
- **JDK direct allocations are capped at 15,872 MiB** (`-XX:MaxDirectMemorySize`, `conf/cassandra-env.sh:158`).

Arithmetic at the shipped budget (MiB):
- Measured-shape sum: H 31,744 + M 7,936 (U ≈ C) + F 512 + networking 128 + B (idle RssAnon − heap: ≈ 300 at 2,048 on
  apt149, `case.md:132,139`; ≈ 370 at 768 on pc96, `case.md:266`; allow **4,096** for G1 structures and threads at a
  31 GiB heap — an assumption, not measured) + load overhead ≈ 90 (`case.md:169`) ≈ **44,500 = 35 % of RAM**.
- Upper bound with every cap full and the memtable at 2 × its counted cap: 31,744 + 2 × 7,936 + 15,872 (all of direct)
  + 4,096 ≈ **67,600 = 52 % of RAM**. Headroom ≥ 61,000 MiB, against which the case's kills were within 2–4 % of L.

Does the 2 GiB survival carry over? The handoff's two conditions (`HANDOFF-default-heap.md:130-133`) hold, and the case
does not need them: (1) both caps grow at most as fast as the heap (¼ heap, and 512 fixed), while the native budget grows
from 1 × H (family A) to 3.06 × H; (2) the survivors were not saved by a time or operation cap — the held memory is
capped by the pools, not by the load length (pools full in the controls: F_only 192 of 192 `case.md:309`, B-family
512 of 512 `case.md:136`).

## 4. Verdict

**`no OOM by own bound`** — A11 category **`no – by own bound (not run)`**. The basis for the A11 column: the endpoint is
a memcg kill that needs a container of ≈ 2 × heap; at the shipped budget the two pools are capped at 7,936 + 512 MiB
(≈ 1 × the memtable cap measured), and heap + both pools + all direct memory + a generous baseline stay ≤ 52 % of the
125 GiB host. Neither pool's memory is in the heap, so there is no heap-OOM path either (on-heap memtable part is capped
at ¼ heap). Also, at the literally shipped settings (`heap_buffers`, `file_cache_enabled: false`) neither pool is on.

## 5. Ranking inputs

- **Likelihood 1** (very unlikely). **Node-hours ≈ 2** if run anyway (one node; 800 k preload + ≤ 240 s burst per arm,
  `case.md:103-106`, plus 31 GiB pre-touch starts; not recommended).
- Reasoning: the held memory is a set of fixed fractions of the heap (one of them capped at 512 MiB) whose sum with the
  heap is ≤ 52 % of host RAM; a longer or faster write load cannot raise it because both pools are hard caps. The case's
  failure exists only where the operator puts the JVM in a container of about twice the heap.
