# Adjudicator brief — is each claimed place a capacity check, and which claims are the same check?

<!-- Frozen 2026-12-07 with ../DESIGN.md. The definitions are quoted or condensed from
     experiments/capacity-enforcement-exp/README.md §3.1, §3.4, §3.5 and §3.7 (Rules 1 and 2 only). -->

You judge a list of **claims** about **Apache Hadoop 3.4.2** (source copy at `~/hadoop-3.4.2/`,
tag `rel/release-3.4.2`; your working directory). Each claim says: *at this `file:line`, in this
`Class.method`, the code enforces (or sets a capacity from) this constraint*. The claims come from
several sources, mixed and shuffled; you are not told which source made which claim, how it
estimated the claim, or why. Do not try to find out. Read only the source copy, this brief and the
claims file; do not read anything under `/proj/` or any other directory of this machine.

## What counts as a capacity check

A **capacity check** is a place where code compares a **usage-side** quantity (current consumption,
or the size of one item such as a request, a message or a record) with a **limit-side** value, in
any form (`if`, ternary, loop condition, `return`, a boolean stored or passed on, `Math.min` against
the remaining capacity, a library call that enforces a bound such as a bounded queue's
`offer`/`put` or a `Semaphore`, an overflow check, an exception used as the decision), **and both
of these hold**:

- **Rule 1 — the limit is a capacity.** The limit-side value represents a limit, threshold or
  counter cap — configured, hard-coded or queried at runtime (for example a device's free space).
- **Rule 2 — the limit bounds memory or disk.** The object or resource the check gates holds
  memory (heap or off-heap) or disk, non-negligibly, and the limit's value bounds the **maximum
  total bytes** held — directly (bytes, a buffer size) or through a count of **held** objects
  whose per-object size is fixed or derivable (total = count × size). A limit on a rate, on
  concurrency or throughput, on time, on threads or connections as such, or on a count of items
  that are only **scanned**, not held, fails Rule 2. Memory or disk on another host that Hadoop
  hands out (YARN container memory, DataNode block storage, NodeManager local and log directories)
  counts.

A **capacity-set place** — where a container's, pool's, buffer's, queue's or budget's capacity is
given its value from such a limit (including an initial-size hint) — also counts as a capacity
check **when nothing in the same scope compares usage with that capacity**; otherwise it belongs to
the check that enforces it. A size taken from the data (`new byte[len]` with `len` from a request)
is not a capacity.

**Do not judge whether the check works** (whether usage really stays under the limit, whether it
can be bypassed). A check that is real but leaky is still a capacity check.

## What to decide for each claim

1. **Verdict:** `check` (a capacity check as defined above exists at or right next to the claimed
   place, in the claimed method), `not-a-check` (the place exists but fails Rule 1 or Rule 2, or there
   is no comparison or capacity there), or `unclear` (say what would decide it). One-line reason with
   `file:line`.
2. **Item key**, for every `check`: `<constraint>@<Class.method>`, where `<constraint>` is the
   name first declared along the path that sets the limit (the exact configuration key, the
   property's declaring variable, the constant's name, or `Class_method` for a runtime-queried
   value with no declared variable), and `<Class.method>` is the method that contains the
   comparison (for a capacity-set-only check, the method that sets it; an inner class as
   `Outer$Inner`). **The same constraint compared in the same method is one item**, however many
   lines and claims point at it; the same constraint in two methods is two items. If a claim's
   line is off but the claimed method holds the claimed check a few lines away, resolve it to that
   check and say so.
3. **Place:** the `file:line` of the comparison (first one) for the item.

## Output

A CSV file, one row per claim, in the order of the claims file:

```
claim_id,verdict,item_key,place,reason
```

Then, below a line `# items`, one row per distinct item key you assigned: `item_key,place,one-line description`.
Save it under the output path you were given.
