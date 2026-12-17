# Cassandra U2 — OOM at the shipped default heap? (A11 step 0 check)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/native_transport_max_concurrent_connections--prelogin-frame-multiplicity/native_transport_max_concurrent_connections--prelogin-frame-multiplicity.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/U2.md`.

## Draft

- Category: **yes** (`REPO/paper/a11-columns/default-heap-draft.md:33`, "Default run at" 31,744 MiB, source `CASE:466`).
- Check reason (`default-heap-draft.md:115`): "index row silent; from case file; direct-memory endpoint: the default direct limit (heap/2) matters too".

## Proposed

**`yes`** — direct-memory OOM (Netty `OutOfDirectMemoryError`, escalated by Cassandra to a forced "Java heap space" OOM and the shipped `kill -9`) at the shipped budget **3/3** (AT1–AT3), plus 1/1 uninstrumented (AU1) and 1/1 in stage 3-b under `PasswordAuthenticator` (T-A-1).

## Budget actually run

Heap **31,744 MiB** (`-Xms/-Xmx31744M`, `MAX_HEAP_SIZE` unset, G1) and direct **15,872 MiB** (`MaxDirectMemorySize` = 16,642,998,272 B, auto) on pc84 (125 GiB). Both the shipped heap and the shipped direct limit, so the direct-endpoint concern in the check reason is met.

## Deciding quotes

- `CASE:16-20`: "At shipped defaults and the budget `cassandra-env.sh` resolves by itself for a ≥ 64 GiB host (heap 31,744 MiB, `MaxDirectMemorySize` 15,872 MiB), 927 unauthenticated v4 connections each holding a stalled 16 MiB − 1 B pre-login frame exhaust Netty's direct limit (`OutOfDirectMemoryError`, used = max = 16,642,998,272 B); Cassandra turns the error into a forced "Java heap space" OOM and the shipped `OnOutOfMemoryError="kill -9 %p"` kills the node (exit 137) 40 s later, 4/4 runs (3 instrumented + 1 uninstrumented)."
- `CASE:379-380`: "**Resolved budgets:** A (automatic, `MAX_HEAP_SIZE`/`MAX_DIRECT_MEMORY_SIZE` unset): `-Xms/-Xmx31744M`, `-XX:MaxDirectMemorySize=15872M` = 16,642,998,272 B = Netty `maxDirectMemory`, 64 arenas"
- `CASE:388-391` (run table): "| AT1 | test | A 31 / 15.5 GiB | **927** stalled ok, 952 attempted | OODME (used = max = 16,642,998,272) … → "Force heap space" → `Java heap space` → 8.8 GB dump (32 s) → `kill -9`; **rc 137, t_exit − t_oom 40 s**"; AT2 and AT3 "same, rc 137, 40 s"; AU1 "same OODME message, same escalation, rc 137, 42 s".
- `CASE:454` (V1): "AT1–AT3 3/3 (k* = 927 each), plus AU1 1/1, BT1–BT3 3/3, M1 1/1".
- `3B:91-92`: "**Automatic budget, 31,744 / 15,872 MiB (`T-A-1`):** k* = **911**, 91.1 s after the attack started. The kill came 357 s later, after a 13.1 GB heap dump."
- Index `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md:121`: "verified-OOM · deployment (unprotected configuration). V1–V7 are all met. The endpoint is Netty's OutOfDirectMemoryError…" (states no budget; hence "index row silent").

## Conflicts and resolution

None on the category. The only "check" trigger is that the index row does not name the budget and the endpoint is direct memory; the case file names both the shipped heap and the shipped direct limit for the test arm. Note for the owner: the endpoint is a direct-buffer OOM that Cassandra converts into a forced heap OOM; A17 already counts this kind as `yes` (B13: "yes (direct endpoint …)", `REPO/experiments/OOM-exp/cassandra/default-heap/README.md`, Results table).

## Confidence

**High.**
