I found six configuration constraints that guard against running out of memory. Three are checked when a RegionServer starts or when its heap tuner runs. The other three are clamped quietly or only throttle work. All six are on the RegionServer side, which is the only place this code ties settings to heap limits.

## 1. Memstore + block cache must leave a minimum of free heap (the main one)

**Constraint:** `memstore % + blockCache % ≤ 100% − minFreeHeap %`. All values are truncated to whole percentages.
- Memstore: `hbase.regionserver.global.memstore.size` (default 0.4), or the absolute `hbase.regionserver.global.memstore.memory.size`. The old name `hbase.regionserver.global.memstore.upperLimit` still works but logs a warning.
- Block cache: `hfile.block.cache.size` (default 0.4), or the absolute `hfile.block.cache.memory.size`.
- Free heap: `hbase.regionserver.free.heap.min.memory.size`. If unset, it defaults to 20% (`HConstants.HBASE_CLUSTER_MINIMUM_MEMORY_THRESHOLD = 0.2f`, `hbase-common/.../HConstants.java:1095`). Setting it to 0 turns the check off.

With the defaults, 40 + 40 + 20 = 100, so there is no headroom at all.

Where it's used:
- The check itself: `hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java:95-122`. It throws a `RuntimeException` at line 109.
- How the free-heap fraction is worked out: `MemorySizeUtil.java:143-155`, falling back to 20% at line 154.
- Called when the RegionServer starts: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java:637`.
- Called again when the heap tuner starts: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java:114` and `:135`.
- The tuner's own comparison: `HeapMemoryManager.java:233-243`.

## 2. Auto-tuning min/max ranges must also leave free heap

**Constraint:** the same rule applied to the tuning ranges.
- `hbase.regionserver.global.memstore.size.max.range` + `hfile.block.cache.size.min.range` must fit.
- `hbase.regionserver.global.memstore.size.min.range` + `hfile.block.cache.size.max.range` must fit.

Where it's used:
- Checked when the tuner starts, throwing an error if not: `HeapMemoryManager.java:193-196`, with the check at `:245-256`.
- Ranges smaller than the starting size are silently widened to include it: `HeapMemoryManager.java:141-185`.
- At runtime, a tuning step that would break the limit is skipped: `HeapMemoryManager.java:381-388`. Tuned values are first clamped to the ranges at `:360-379`.

## 3. Memstore fraction must be in (0, 0.8]

**Constraint:** `0 < hbase.regionserver.global.memstore.size ≤ 0.8`, and the same for the absolute `...memstore.memory.size` divided by max heap. A value outside the range does not fail: it falls back to 0.4 (or to the percentage setting) with a warning.

Where it's used: `MemorySizeUtil.java:56-57` (bounds), `:168-179` (absolute size), and `:185-192` (fraction). The resulting heap limit is computed at `:259-267`.

## 4. Block cache fraction must be ≤ 1.0

**Constraint:** `hfile.block.cache.size ≤ 1.0`, otherwise an `IllegalArgumentException` is thrown. If `hfile.onheap.block.cache.fixed.size` is set to a value smaller than that fraction of the heap, it overrides it.

Where it's used: `MemorySizeUtil.java:304-329`. The throw is at `:309-312` and the fixed-size override at `:319-324`.

## 5. Per-region blocking memstore size

**Constraint:** a region rejects writes (`RegionTooBusyException`) once its memstore exceeds `hbase.hregion.memstore.flush.size × hbase.hregion.memstore.block.multiplier`. `hbase-default.xml:761-767` says that without this upper bound, a memstore that keeps growing can cause an OOM error ("or worse, we OOME").

Where it's used: computed at `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java:940-942` and enforced at `HRegion.java:5113-5129`.

## 6. Short-circuit read buffer size (direct memory)

**Constraint:** if `dfs.client.read.shortcircuit.buffer.size` is unset, HBase sets it to `hbase.dfs.client.read.shortcircuit.buffer.size`, which defaults to 2 × the default block size. That is far below the DFS client's own 1 MB. `hbase-default.xml:1533-1543` warns that 1 MB per open file block "soon starts to add up and threaten OOME" in direct memory.

Where it's used: `hbase-server/src/main/java/org/apache/hadoop/hbase/util/FSUtils.java:1732-1743`. A copy of the same function is at `hbase-common/src/main/java/org/apache/hadoop/hbase/util/CommonFSUtils.java:746-758`.

## Gaps in the checks

- **Global memstore lower limit:** `hbase.regionserver.global.memstore.size.lower.limit` is capped at 1.0, but it only logs an error rather than rejecting the value (`MemorySizeUtil.java:200-229`).
- **Off-heap sizes:** nothing checks `hbase.regionserver.offheap.global.memstore.size` (`MemorySizeUtil.java:233-242`) or `hbase.bucketcache.size` (`:350-358`) against `-XX:MaxDirectMemorySize`. `DirectMemoryUtils.getDirectMemorySize()` only feeds the web UI. Off-heap sizes set too large can therefore cause a direct-memory OOM without any warning first.