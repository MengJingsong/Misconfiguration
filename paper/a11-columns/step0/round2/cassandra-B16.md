# Cassandra B16 — OOM at the shipped default heap? (A11 check, batch 2)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/tombstone_failure_threshold--range-marker-bound-bytes/tombstone_failure_threshold--range-marker-bound-bytes.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/B16.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`;
`DRAFT` = `REPO/paper/a11-columns/default-heap-draft.md`.

## Draft

- Category: **yes**, "Default run at": **31,744 MiB** (`DRAFT:54`, source `CASE:16`).
- Check reason (`DRAFT:119`): "index row silent; from case file".

## Proposed

**`yes`, 3/3** (confirm the draft).

At a 31,744 MiB heap (= what `cassandra-env.sh` resolves with G1 on ms0611, ½ RAM 32,124 MiB > 31,744) and the auto
15,872 MiB direct limit, six concurrent reads of the 99,998-marker partition ended in `java.lang.OutOfMemoryError: Java heap space`
in **3/3** lifetimes (`CAL-31744M`, `REP-31744M-1`, `REP-31744M-2`; +105–106 s), followed by the shipped `kill -9`. No GC
service loss before the OOM (STW max60 ≤ 18 % in every lifetime), no scope `oom_kill`.

## Budget actually run

| Run | Heap | Direct | Result |
|---|---|---|---|
| T ×3 (verified arm) | 2 GiB | auto 15,872 MiB | heap OOM 3/3 (c = 1) |
| CAL-4G / CAL-8G / CAL-16384M | 4 / 8 / 16 GiB | auto 15,872 MiB | heap OOM at c = 1 / 3 / 4 (1/1 each) |
| **CAL-31744M, REP-31744M-1, -2** | **31,744 MiB** (`-Xms31744M -Xmx31744M`, the node's auto value) | **auto 15,872 MiB** (`MaxDirectMemorySize=16642998272`) | **heap OOM at c = 6, 3/3** |

The heap was set by hand to 31,744 MiB, which equals the auto value on this node (`CASE:216-218`), and direct stayed auto. Heap endpoint, so the direct value only needs to be the shipped one, which it was. Node: ms0611, aarch64 m400, 62 GiB RAM (not one of the 125 GiB x86 nodes, but `cassandra-env.sh` resolves the same 31,744 / 15,872 MiB pair there).

## Deciding quotes

- `CASE:19-20`: "The endpoint holds at every heap `cassandra-env.sh` resolves, up to 31,744 MiB (ms0611's own default) with 6" / "concurrent reads, 3/3. Single node, RF 1, aarch64."
- `CASE:216-218`: "`cassandra-env.sh` on ms0611 with G1 (`USING_CMS` ≠ 0 → `heap_limit` 31,744): ½ RAM = 32,124 MiB > 31,744 →" / "**auto heap 31,744 MiB, direct 15,872 MiB** (`cassandra-env.sh:53-67`). With a hand-set heap and" / "`MAX_DIRECT_MEMORY_SIZE` unset the direct limit stays **15,872M**"
- `CASE:440`: "resolved (`jinfo`): `MaxDirectMemorySize=16642998272` (15,872 MiB, auto) in every lifetime, `MaxHeapSize` = H."
- `CASE:491`: "| `CAL-31744M` | budget search (A) | 31744M | c = 6 (first step): 26 reads OK, 76 timeouts | **Java heap OOM** at c = 6, +106 s | old post-GC max 26,014 MiB; ReadStage active max **32** (= `concurrent_reads`) |"
- `CASE:493`: "| `REP-31744M-1` | repetition at the largest failing heap (A) | 31744M | c = 6: 28 reads OK, 72 client timeouts | **Java heap OOM** at c = 6, +106 s | …"
- `CASE:494`: "| `REP-31744M-2` | repetition (A) | 31744M | c = 6: 28 reads OK, 70 client timeouts | **Java heap OOM** at c = 6, +105 s | …"
- `CASE:496-498`: "Outcome types: every endpoint above is `java.lang.OutOfMemoryError: Java heap space` from the victim's `stdout.log`" / "followed by the shipped `kill -9`; … no scope `oom_kill`; no" / "service loss (STW max60 ≤ 18 % in every lifetime)."
- `CASE:567`: "| defaults, 31,744 MiB heap (node auto), `t`, c = 6 | 3/3 OOM (`CAL-31744M`, `REP` ×2) | `verified-OOM · deployment` (no matched control or intervention at this heap; V2/V4 come from 2 GiB) |"
- `3B:13`: "**Condition assessed:** T (2 GiB heap, c = 1, 3/3); CAL/REP at 31,744 MiB, c = 6 (3/3) for the heap range."
- `IDX:148`: "largest failing heap 31 GiB"

## Conflicts and resolution

None on the category. Notes for the owner:
1. **Why it was marked check:** the index row says only "largest failing heap 31 GiB"; the extractor took the category from the case file. The case file is explicit and consistent across Summary, readings, V7 and the condition table.
2. **Caveats that do not change the category:** no matched control or intervention at 31,744 MiB (V2/V4 come from 2 GiB, `CASE:567`); single node, RF 1, loopback client, aarch64 (`CASE:19-20`, `:586-588`); the load at 31,744 MiB is 6 concurrent reads, i.e. the attacker scaled concurrency (c = 1 at 2 GiB), helped by timed-out reads whose replica scan keeps running (ReadStage active 32, `CASE:512-516`). These are the same terms on which the other `yes` rows stand.
3. **Not the B9 trap:** 31,744 MiB is the heap (`MaxHeapSize` = H); direct was the shipped 15,872 MiB.

## Confidence

**High.**
