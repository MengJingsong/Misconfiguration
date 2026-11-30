import sys
src = open('case-as-filed.md').read()
def ins_after(anchor, text):
    global src
    assert src.count(anchor) == 1, anchor
    src = src.replace(anchor, anchor + text)
D = "2026-11-29 (stage 4, before any reading)"
ins_after("JVM options: the `testsome` defaults. The test directory `build/test/cassandra` is inside `$U`, which is local.\n", f"""
> **Amendment S4-A1 ({D}) — paths on the run node.** Node `pc91` (x86_64). `W=/mydata/jingsong-cass-s4/o202`. A loop-mounted
> ext4 filesystem of fixed size (16 GiB, image `$W/vol.img`, mounted at `$W/vol`) holds both tiers, so no tier can fill `/mydata`.
> `$U=$W/vol/unit`, and `$U/cassandra` is `cp -a /mydata/s4/cassandra-base` (already built with `ant build-test`; the source
> files this case cites are md5-checked against the repository's `systems/cassandra/source/`). `ant testsome` then only compiles
> the probe class. The test JVM's heap is the `testsome` default (`maxmemory="1024m"`, `build.xml:1153`).

> **Amendment S4-A2 ({D}) — JUnit lifecycle and output (API fix, no design change).** As written, `before()`/`after()` are new
> `@Before`/`@After` methods beside `CQLTester.beforeTest()`/`afterTest()`, which are themselves annotated: JUnit would run
> `CQLTester.afterTest()` a second time after `after()`, and the second call dereferences the `keyspaces` list the first call set to
> `null` (`CQLTester.java:461-470`, `copy()` at `:719-722`), failing every method. The probe overrides `beforeTest()` and
> `afterTest()` instead, with the same bodies, exactly as `CommitLogSegmentManagerCDCTest.java:62-78` does. The result line is
> printed with `System.out.println(String.format(...))` (the test logger splits `printf` output; seen on order 123).

> **Amendment S4-A3 ({D}) — `apparent()` must survive U4 (API fix).** `Files.walk` throws `UncheckedIOException`
> (`AccessDeniedException`) when it reaches U4's unreadable `hidden` directory, so U4 would die before printing its line.
> `apparent()` is implemented with its own `Files.walkFileTree` visitor that adds `attrs.size()` for `attrs.isRegularFile()` and
> returns `CONTINUE` from `visitFileFailed`. It stays independent of `DirectorySizeCalculator` (separate code, regular files only),
> and, as B2d already says, it cannot see U4's hidden bytes either.
""")
ins_after("- About 3 mutations fit in a 5 MiB segment, so the workload needs up to about 330 segments, against 4 to 16 allowed. The limit is crossed after about 12 to 48 mutations.\n", f"""
> **Amendment S4-A4 ({D}) — workload arithmetic.** Only **2** mutations fit in a 5 MiB segment: 3 × (1,747,626 B payload +
> row and entry overhead) > 5,242,880 B. The capped U1 runs therefore cross the limit after about 8, 16 and 32 mutations (still
> within B2f's upper bounds), and U1ctl, whose 1024 MiB limit allows about 204 segments, is expected to stop near 2 × 204 ≈ 408
> accepted mutations, not ≥ 500. B2f's U1ctl `accepted` prediction is corrected to **≥ 300**, and B2g's "≫" is defined in S4-A5.
""")
ins_after("- `walked ≤ limit + SEG` always, even allowing for the A3-6(a) race.\n", f"""
> **Amendment S4-A4 applies to the U1ctl row above:** `accepted` **≥ 300** (2 per segment), in place of ≥ 500.
""")
ins_after("| U5 ≠ 73,400,320 | The base class does not sum apparent sizes. |\n", f"""
> **Amendment S4-A5 ({D}) — thresholds and verdict labels for B2g.** Terms: "doubling" = accepted(40)/accepted(20) and
> accepted(80)/accepted(40) each in [1.5, 2.5]; "U1ctl ≫ U1-80" = U1ctl accepted ≥ 300 **and** ≥ 5 × U1-80 accepted;
> "U2 ≈ 10/16 of U1-80" = U2 accepted in [0.45, 0.80] × U1-80; "≈ U1-80" (U2, U3, U4) = ≥ 0.9 × U1-80 accepted;
> "U4 ≈ U2" = U4 accepted ≤ 0.80 × U1-80; "immediate rejection" (U3) = accepted ≤ 6 with `walked` ≥ 1,073,741,824.
> `walked == apparent` is exact (0 B difference). The unit verdict:
> - **U-C (Confirmed)**: at 20, 40 and 80 MiB, row 1 or row 2 holds (`walked` ≤ limit + SEG, `rejected=true`, state FORBIDDEN),
>   accepted is doubling, `walked == apparent`; U1ctl ≫ U1-80; U2 counted (≈ 10/16 with the junk file in `walked`); U3 counted
>   (immediate rejection); U5 exact; and U4 either skipped (row "U4 ≈ U1-80": the A3-6(c) bypass confirmed — Effect
>   `caps only on some paths (bypass)`) or counted with `id -u` ≠ 0 (then the third bullet of B1 fails on that point: label U-P).
>   Effect: `caps` when U4 is not a confirmed skip, `caps only on some paths (bypass)` when it is.
> - **U-R (Refuted, does not cap)**: row 3 at any of 20/40/80 (`walked` > limit + SEG, or no rejection with `walked` > limit), or
>   accepted not doubling while U1ctl ≫ U1-80.
> - **U-P (Partial — caps; a line-47 sub-claim refuted)**: U1 as in U-C, but one of `walked ≠ apparent`, U2 ignored, U3 not
>   counted, U4 counted (non-root), U5 ≠ 73,400,320. Effect `caps`.
> - **U-N (Not confirmed)**: U1ctl not ≫ U1-80 (inconclusive workload), or a probe line missing for a U1 limit.
""")
ins_after("Ports the node and agent use" if False else "- If the default ports (7000, 9042, 7199) are taken on the shared machine, change `native_transport_port` and `storage_port` and set `JMX_PORT` in `conf/cassandra-env.sh`. Pass the same port to `cqlsh`, `nodetool -p` and `cassandra-stress -port native=`.\n", f"""
> **Amendment S4-A6 ({D}) — paths and node settings on the run node.** `$R=$W/vol/cl` on the S4-A1 loop filesystem (16 GiB;
> the cluster tier's peak is about 5 GiB of commit log, cdc_raw and sstables, so `df` stays far from full, which B3h asks to
> check), and `$R/cassandra` is `cp -a /mydata/s4/cassandra-base` (built; `tools/bin/cassandra-stress` runs from
> `build/classes/stress`), so `ant jar` is not re-run. The default ports 7000, 7199, 9042 were free on `pc91` (checked
> 2026-11-29 20:15 MST); they are re-checked before each start. `ulimit -n 100000` before `bin/cassandra`.
""")
ins_after("- `A` is the proxy for the operand.\n", f"""
> **Amendment S4-A7 ({D}) — the sampler's implementation (instrument, same observables).** A `cqlsh -e` call starts a Python
> interpreter and a driver connection (about 1 s each), so two probes per row cannot keep a 2 s period. The sampler is one Python
> process (`cdc-sampler202.py`) using the driver bundled in `lib/cassandra-driver-internal-only-3.29.0.zip` with one persistent
> session (5 s request timeout). Each row is started ≥ 2 s after the previous one and records epoch ms, `A` (sum of `st_size` of
> regular files under `$R/cdc_raw`, recursively — what `find -printf '%s'` sums), `D` (`du -sB1 $R/cdc_raw`), `J`
> (`du -sB1 $R/commitlog $R/cdc_raw`, summed), `N`, `P`, `Q`, `L` and the free bytes of the filesystem. `P` = 1 if the insert
> succeeds, 0 if the error names `CDC`/`Rejecting mutation`/`CDCWriteFailure`, `E` for any other error (timeout etc.), recorded
> with its text. `Q` = 1 / `E`. The probes write the B3d statements (key −1 into `cdcks.t`, key 1 into `cdcks.plain`).
""")
ins_after("| Release control: `P` stays 0 | Freed space is not noticed. The mechanism in A3-4 is wrong. |\n", f"""
> **Amendment S4-A8 ({D}) — thresholds and verdict labels for B3g.** S = 8,388,608 B. For each run: `Amax` = max `A` over all
> rows up to the flush (B3e step 6); the **plateau** = the median of `A` over rows from the first `P` = 0 to the end of stress
> (blocking capped runs); `Dmax` the same for `D`. "Inserts still succeeding" = the stress interval log shows successful op rate
> > 0 in an interval in which `A` > T + S, or `P` = 1 in a row with `A` > T + S. "About 2× / 4×" and "scales with T" =
> plateau(128)/plateau(64) and plateau(256)/plateau(128) each in [1.5, 2.5]. `Q` = 1 means no `Q` = 0 row and `E` in ≤ 10 % of rows.
> The cluster verdict:
> - **K-C (Confirmed — caps)**: for T = 64, 128, 256: `Amax` ≤ T + S and `Dmax` ≤ T + S, plateau in (T − S, T + S], `P` = 0 in
>   every row after the first `P` = 0 until the release, `Q` = 1, `L` ≥ 1; plateau scales with T; the uncapped run's `Amax`
>   > 512 MiB (2 × the largest cap) with no `P` = 0 row; the release control returns `P` = 1 within its 5 probes in each capped run.
>   A plateau in (T + 64 KiB, T + S] is recorded as the A3-6(a) overshoot. The non-blocking and sparse runs are read by their own
>   rows (informative; they do not change K-C unless they show a refuting row of their own).
> - **K-R (Refuted — does not cap)**: in a capped blocking run, `A` or `D` > T + S while inserts are still succeeding; or the
>   plateau does not scale with T; or `P` stays 1 throughout a capped blocking run.
> - **K-P (Partial — caps)**: K-C's cap rows hold, but the release control leaves `P` = 0 (A3-4 wrong), or `D` > `A` after flush
>   (operand under-counts real disk), or the sparse run does not reject.
> - **K-N (Not confirmed)**: the uncapped run's `Amax` ≤ 256 MiB (workload too small), or a capped run never reaches `P` = 0
>   with `Amax` < T − S (limit never reached), or the node or probes fail so that a row cannot be read.
""")
open('case-frozen.md','w').write(src)
