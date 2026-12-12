# THROWER arm: the selection rule (written 2026-12-12, before it was applied)

**Scope.**
- `DESIGN.md` §3.2 ("THROWER rows", frozen at F1) already fixes the THROWER site of C-B19, C-U3, H-B13, HB-B3, HB-S8
  and C-C6. Those rows were written before any run, and this rule does not change them.
- THROWER is not run on H-C1 (§4.2).
- The only case left open is **H-B8** ("taken from the case's thrower stack by the tool"). The frozen tool found no
  thrower chain in the H-B8 case file. This rule decides that case. It also serves as the fallback for any later case
  where the tool's THROWER row is missing or is not an allocation.

**Why it is written down first.** THROWER is a baseline that D1 is compared against. If its site were picked after
seeing D1's results, the baseline could be made weak on purpose. So the rule is fixed and hashed here, then applied
mechanically. The result and the line of evidence are recorded in `THROWER-H-B8.md`.

**Rule R-THR.**
1. **Input.** The OOM thread's stack as written in the case `.md`: a stack fence, an `at …` list, or a `←`/`→` chain
   that ends in or starts from `OutOfMemoryError`. These are the §3.1 allowed sections. If several such stacks exist,
   take the one from the counted STOCK (or T) arm at the case's frozen heap. If that is ambiguous, take the first one in
   the file.
2. **Skip frames.** Walk the stack from the innermost frame outwards and skip:
   - JDK and library frames: `java.*`, `javax.*`, `sun.*`, `jdk.*`, and the `io.netty.*` and `com.google.*` shaded
     libraries;
   - exit and error-handling frames: `ExitUtil.*`, `System.exit`, `Runtime.halt`, `JVMStabilityInspector.*`,
     `*UncaughtExceptionHandler*`, `Thread.dispatchUncaughtException`, `OutOfMemoryError.<init>`;
   - logging frames: `LOG.*`, `Logger.*`, `*Log4j*`, `org.slf4j.*`.
3. **Thrower frame.** The first frame left is the thrower frame.
4. **THROWER row.**
   - If the frame has a line number and that line holds an allocation (`new …[`, `new <Type>(`, `allocate(`,
     `heapBuffer(`, `toString()`, `Arrays.copyOf`, a collection `add`/`put`), that allocation is the row.
   - Otherwise the row is the allocation nearest to the frame line inside the same method, ties going to the earlier
     line.
   - If the method has no allocation, move one frame outwards and repeat step 4.
5. **Size and release.** The size is the allocation's actual size (the `Sizes` helper, the same as D1). Release is the
   phantom fallback only, as in §2.1. A holder under 64 KiB is charged through a per-request `Batch` (ERRATUM-F1
   E-Q1).
6. **No stack.** If the case file has no OOM stack at all, THROWER is **not run** for that case and this is reported.
   The site is never taken from a dump holder, a clue or D1's rows.
