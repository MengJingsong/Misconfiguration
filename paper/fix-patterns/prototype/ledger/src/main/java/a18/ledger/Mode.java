package a18.ledger;

/**
 * Ledger modes (DESIGN.md §2.1), selected with {@code -Da18.mode=}.
 * Each mode enables a set of {@link Site.Role}s; a site is active in a mode iff it carries one of them.
 */
public enum Mode {
    /** Nothing is charged; the guards stay compiled in. */
    OFF(0),
    /** Existing accounting points, existing quantity; one budget B. */
    SIMPLE(Site.Role.SIMPLE.bit | Site.Role.SIMPLE_COINCIDENT.bit),
    /** Existing points, actual size (same {@link Sizes} helper as D1); one budget B. */
    SIMPLE_PLUS(Site.Role.SIMPLE_PLUS.bit),
    /** Nothing charged; admit iff heap used + request <= 0.95 x Xmx (G1: one filler-induced young GC, re-check once). */
    BREAKER(Site.Role.BREAKER.bit),
    /** The allocation in the OOM thrower frame only; one budget B; release by phantom fallback only. */
    THROWER(Site.Role.THROWER.bit),
    /** D1's points; one independent budget B per site family; no sum. */
    PERSITE(Site.Role.D1.bit),
    /** D1's points; static partition B/k per site family (k = a18.families, default 2; F1 erratum E-Q7). */
    PARTITION(Site.Role.D1.bit),
    /** D1's points plus SIMPLE's points not coinciding with a D1 point (F1 erratum E-Q2); one budget B. */
    D1(Site.Role.D1.bit | Site.Role.SIMPLE.bit),
    /** As D1, GC assist disabled. */
    D1_NOGC(Site.Role.D1.bit | Site.Role.SIMPLE.bit),
    /** As D1, plus the largest-owner action (§2.5 step 4). */
    D14(Site.Role.D1.bit | Site.Role.SIMPLE.bit);

    /** Bit mask of the {@link Site.Role}s active in this mode. */
    public final int roles;

    Mode(int roles) { this.roles = roles; }

    /** True for modes that put bytes in a counter (all but OFF and BREAKER). */
    public boolean charges() { return this != OFF && this != BREAKER; }

    /** True for PERSITE and PARTITION: admission against one counter per site family, no sum. */
    public boolean perFamily() { return this == PERSITE || this == PARTITION; }

    /** True for the single-sum modes, whose admission includes the registered external pool counters. */
    public boolean singleSum() { return charges() && !perFamily(); }

    /** True if the when-full sequence may run the gated GC assist (§2.5 step 3). */
    public boolean gcAssist() { return charges() && this != D1_NOGC; }

    public static Mode parse(String s) {
        if (s == null || s.trim().isEmpty()) return OFF;
        String t = s.trim().toUpperCase().replace('-', '_').replace('+', '_');
        if (t.equals("SIMPLE_")) t = "SIMPLE_PLUS"; // "SIMPLE+"
        if (t.equals("D1_4") || t.equals("D1PLUS4")) t = "D14"; // "D1+4"
        return Mode.valueOf(t);
    }
}
