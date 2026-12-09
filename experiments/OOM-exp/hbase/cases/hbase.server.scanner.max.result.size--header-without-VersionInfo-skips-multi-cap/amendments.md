# B6 — amendments after the freeze (stage 2)

Each amendment is dated and written **before** the readings it affects. Times are pc99's clock (MST).

## A1 — 2026-12-08 22:12 MST: a D3 hold diagnostic (added run; no frozen arm changed)

**Evidence that prompted it (run `cal-1000`, 22:03).** The design (§2.1 step 4, §2.7) confirms the Netty epoll write copy
(D3) through the RS `/jmx` metric `nettyDirectMemoryUsage`, sampled every 1 s. In `cal-1000` (N = 1,000, response
1,048,613,890 B, written in ≈ 0.33 s) the IPC bean's values change only about every 10 s (`sentBytes` stayed at 1.1 MiB
until ≈ +9.8 s although the whole response was read by +1.7 s): the Hadoop-metrics2 JMX cache refreshes the IPC source
once per metrics period (10 s, `hadoop-metrics2-hbase.properties`), so a 1-s poll cannot see a copy that lives
≈ 0.3 s. (The RS RSS did show a transient: 974 → 2,254 → 1,332 MiB at +0.8 / +1.8 / +2.8 s.)

**Change.** Add one diagnostic run **D3-hold** (1 run; not part of V1–V7 counting): 2 GiB heap, base build, no
VersionInfo, N = 1,000, k = 1 (the `cal-1000` load, which survives), with the attacker reading the response header and the
first 1 MiB of the cell block and then pausing **40 s** before draining (`B6Client --hold-s 40`; new option, default 0, so
every other arm is unchanged). The write then stays in flight for ≥ 40 s, longer than four metric periods.

**Prediction (fixed now).** If D3 is as the design says: during the hold `nettyDirectMemoryUsage` rises by ≈ the response
size (≈ 1,000 MiB, from ≈ 24–28 MiB) and NMT "Internal" by the same, while the JDK `BufferPool` "direct" stays at ≈ 121 MiB
(the pooled cell-block buffers, D2) and the heap keeps the ≈ 880 MiB heap part of the cell block until the write
completes; both fall back after the drain. If no copy is made, `nettyDirectMemoryUsage` stays within a few MiB of its
idle value during the hold. Either outcome is recorded; the run does not count toward V1–V7.

**Why it is not a design change of the test.** No arm, load, budget, constraint or prediction of §2.6 changes; the
added run only supplies the D3 reading the design asked stage 2 to take, with a reader that pauses (as OC-181's holder
would) only in this one diagnostic run.
