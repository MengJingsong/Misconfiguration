# Capacity checks in `<scope>` — condition (b), step b1

<!-- Frozen 2026-12-07 with ../DESIGN.md. The per-entry fields are the header and section A of the
     Hadoop stage-3 template (_TEMPLATE-autonomous.md), shortened; section B (test design) is step b2's. -->

| Field | Value |
|---|---|
| Scope | the directory, relative to the source root |
| Pinned source | `rel/release-3.4.2` |
| Session / date | agent, date (no model name) |
| Files in scope read | n of N (list any not read, and why) |

## Index

One row per entry, in the order of the entries below. `file:line` is relative to the source root
and points at the comparison (the first one, when the entry has several); for an entry that only
sets a capacity, at the line that sets it.

| # | Place (`file:line`) | Class.method | Constraint (exact key, property or constant) | Kind (`enforcement` / `capacity-set only`) | Estimate |
|---|---|---|---|---|---|

## Entries

### <#>. `<constraint>` — `<Class.method>`

| Field | Value |
|---|---|
| Place | **linked**: [`File.java:123`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/<full path under the repository root>#L123); list every line of the entry |
| Estimate | `positive` / `negative` / `undetermined`, with the reason in one or two sentences |
| Ground | for a negative estimate, why usage should not follow the constraint; otherwise `—` |

**A1. The constraint.** Name (for a configuration key, the exact key); kind (configuration key,
JVM property, constant, runtime-queried); where it is first declared (**link**) and, for a key, its
`*-default.xml` entry; unit; default (say which wins if the Java constant and the `*-default.xml`
value differ); how it can be set; which daemon or process reads it.

**A2. What it caps.** The resource and the quantity the code compares against the limit.

**A3. Mechanism.** How the code enforces it, step by step, with `file:line`; what each outcome of
the check does when the limit is reached; any path that bypasses or overshoots it.

(repeat per entry)

## Places looked at and not reported

Optional: `file:line` — one line on why it is not a place of the kind asked for.

## Sources read

Every file and URL read, one per line.
