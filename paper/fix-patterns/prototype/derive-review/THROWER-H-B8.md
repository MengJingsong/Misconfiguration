# THROWER site for H-B8, by rule R-THR (applied 2026-12-12)

The rule is `THROWER-RULE.md` (sha256 `e122202888a2511a9d617952c8ca3a442f181eaa666a0cd672d5a76775abd28f`). It was
written and hashed before this file.

**Step 1: the stack.**
- The case file (`experiments/OOM-exp/hadoop/cases/mapreduce.reduce.shuffle.indexcache.mb--uncounted-variant-mapid-keys/…md`)
  has no stack fence.
- The OOM thread stacks are in the run table as `←` chains.
- The prototype runs H-B8 at NM 2 GiB, and the first counted T arm at 2 GiB is **T2G-1** (case L531):
  `OutOfMemoryError: GC overhead limit exceeded` in `Container Monitor`:
  `ProcfsBasedProcessTree.getProcessList` ← `ContainersMonitorImpl$MonitoringThread.run:539`, then
  `YarnUncaughtExceptionHandler` → `ExitUtil.halt(-1)`.

**Step 2: frames skipped.**
- `YarnUncaughtExceptionHandler` and `ExitUtil.halt` (exit and error handling).

**Step 3: the thrower frame.**
- `ProcfsBasedProcessTree.getProcessList`
  (`hadoop-yarn-common/…/yarn/util/ProcfsBasedProcessTree.java:484-499`). The chain gives no line number for it.

**Step 4: the THROWER row.**
- The frame has no line, so the frame line is taken to be the method declaration (`:484`). This is the convention the
  frozen tool uses for a frame without a line (`derive/IMPL-NOTES.md` §3). The rule did not state it, and the gap is
  recorded here.
- The nearest allocation is `:486` `new AndFileFilter(DirectoryFileFilter.INSTANCE, new RegexFileFilter(numberPattern))`.
- The other allocations in the method are `:489` `new File`, `:493` `new ArrayList<String>(processDirs.length)` and the
  `:495` `add` calls.
- **THROWER row:** `ProcfsBasedProcessTree.java:486`. Its size is the actual object sizes (a few hundred bytes per
  monitor tick). Release is phantom only, through a per-tick `Batch` (E-Q1).

**Reading.**
- This is a "GC overhead limit exceeded" OOM. That OOM is thrown in whatever thread allocates next, which here is the
  container monitor, not the shuffle path that holds the memory (the `IndexCache` keys; dump holder chain at case L401
  and L531).
- So THROWER on H-B8 charges an unrelated, tiny site and cannot refuse the attack. This is the naive baseline's known
  weakness on gradual accumulation.
- The H-B8 THROWER cell in §5.2 is `x` (no prediction). It is run and reported, not scored.
- The second T-2G run (T2G-2, L532) threw in the netty path-cache loader (`getMapOutputInfo:345`). Under step 1 that run
  is not used, and nothing is re-picked after this result.
