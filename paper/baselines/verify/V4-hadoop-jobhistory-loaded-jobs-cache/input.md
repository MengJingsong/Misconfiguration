# V4 input — BL1 claim(s) to verify (hadoop)

Constraint (summary): mapreduce.jobhistory.loadedjobs.cache.size (count of loaded jobs; each holds all its tasks)

## Claim H023 (hadoop-r3-11, replica 3)

- constraint: mapreduce.jobhistory.loadedjobs.cache.size
- location: hadoop-mapreduce-project/.../hs/CachedHistoryStorage.java:80

Claim text, as the one-instruction agent wrote it:

> `mapreduce.jobhistory.loadedjobs.cache.size` | `hadoop-mapreduce-project/.../hs/CachedHistoryStorage.java:80` | Fully loaded jobs are cached in the JobHistoryServer. Big jobs × a large cache size means OOM.

Adjudicator a1 ruled P (plausible, matches no verified case) with this path:

> Cache bound is a job count (default 5, CachedHistoryStorage.java:80-82, :108-112), but each cached job is loaded whole with all tasks and counters (CompletedJob.java:370-399, loadAllTasks :337); 5 large jobs exceed the default JHS heap.

Adjudicator a2 ruled P (plausible, matches no verified case) with this path:

> Count-only cache: CachedHistoryStorage.java:80-82 (default 5 jobs) -> :108-112 maximumSize by count when loadedtasks.cache.size is unset -> loadJob :169 -> CompletedJob.java:105,370-381 parses all tasks/attempts of each job; 5 very large jobs exceed the JHS heap at defaults.

## Claim H037 (hadoop-r1-12, replica 1)

- constraint: mapreduce.jobhistory.loadedjobs.cache.size; loadedtasks.cache.size
- location: hs/CachedHistoryStorage.java:80-90

Claim text, as the one-instruction agent wrote it:

> `mapreduce.jobhistory.loadedjobs.cache.size` / `loadedtasks.cache.size` | `hs/CachedHistoryStorage.java:80-90` | The cache size is a count of jobs (or tasks), not bytes. A few very large jobs can fill the JobHistoryServer's heap.

Adjudicator a1 ruled P (plausible, matches no verified case) with this path:

> Cache counts jobs (default 5) unless loadedtasks.cache.size is set (CachedHistoryStorage.java:80-112); each job is loaded whole with all tasks (CompletedJob.java:370-399), so a few large jobs exceed the JHS heap with defaults.

Adjudicator a2 ruled P (plausible, matches no verified case) with this path:

> CachedHistoryStorage.java:80-82 (default 5 jobs) -> :108-112 Guava cache bounded by count only when loadedtasks.cache.size is unset (default) -> loadJob :169 -> CompletedJob.java:105,370-381 loads every task/attempt; a few very large jobs exceed the JHS heap at defaults.
