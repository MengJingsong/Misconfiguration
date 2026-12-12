package a18.ledger;

import java.io.File;
import java.lang.management.ManagementFactory;

/**
 * Ledger configuration. The node ledger reads system properties (see IMPL-NOTES.md "Properties");
 * tests build instances directly.
 */
final class Config {
    Mode mode = Mode.OFF;
    /** B in bytes; if <= 0 it is computed as (1 - h) * xmx - cCache - lBase (§2.3, D1). */
    long budget = -1;
    long xmx = Runtime.getRuntime().maxMemory();
    double h = 0.15;
    /** k = number of site families hooked in the run; PARTITION caps each at B/k (F1 erratum E-Q7). */
    int families = 2;
    long cCache = 0;
    long lBase = 0;
    /** Directory for ledger.csv / ledger.log / ledger-recount.log; null = no files. */
    String outDir;
    long csvPeriodMs = 500;
    boolean startReaper = true;
    boolean registerJmx = false;
    boolean shutdownHook = false;
    /** null = read the VM option DisableExplicitGC. */
    Boolean disableExplicitGc;
    long phantomMinBytes = 64L * 1024;
    long gcMinIntervalMs = 2000;
    long victimMinIntervalMs = 100;
    long d14PauseMs = 5000;
    /** "Budget still full" at the 5 s check = a refusal within this window (IMPL-NOTES choice). */
    long d14FullWindowMs = 1000;
    /** Frozen fallback R-m14: if the OP_READ pause does not work, D14 closes at once. */
    boolean d14CloseAtOnce = false;
    double breakerFraction = 0.95;
    /** Diagnostic run (§5.1 holder fingerprint): dumpHeap(live) here the first time used >= 0.9 B. */
    String diagHprof;

    long resolvedBudget() {
        if (budget > 0) return budget;
        return (long) ((1.0 - h) * xmx) - cCache - lBase;
    }

    static Config fromSystemProperties() {
        Config c = new Config();
        c.mode = Mode.parse(System.getProperty("a18.mode"));
        String x = System.getProperty("a18.xmx");
        if (x != null) c.xmx = parseBytes(x);
        String b = System.getProperty("a18.budget");
        if (b != null) c.budget = parseBytes(b);
        c.h = Double.parseDouble(System.getProperty("a18.h", "0.15"));
        c.families = Integer.parseInt(System.getProperty("a18.families", "2"));
        if (c.families < 1) throw new IllegalArgumentException("a18.families must be >= 1");
        String cc = System.getProperty("a18.ccache");
        if (cc != null) c.cCache = parseBytes(cc);
        String lb = System.getProperty("a18.lbase");
        if (lb != null) c.lBase = parseBytes(lb);
        String out = System.getProperty("a18.out");
        if (out == null) out = new File(System.getProperty("java.io.tmpdir"), "a18-ledger-" + pid()).getPath();
        c.outDir = c.mode == Mode.OFF ? null : out;
        c.csvPeriodMs = Long.parseLong(System.getProperty("a18.csv.ms", "500"));
        c.d14CloseAtOnce = Boolean.parseBoolean(System.getProperty("a18.d14.closeAtOnce", "false"));
        c.diagHprof = System.getProperty("a18.diag.hprof");
        c.registerJmx = c.mode != Mode.OFF;
        c.shutdownHook = c.mode != Mode.OFF;
        return c;
    }

    static Config forTest(Mode mode, long budget) {
        Config c = new Config();
        c.mode = mode;
        c.budget = budget;
        return c;
    }

    /** Parses "123", "64k", "512m", "2g" (binary units). */
    static long parseBytes(String s) {
        String t = s.trim().toLowerCase();
        long mul = 1;
        if (t.endsWith("b")) t = t.substring(0, t.length() - 1);
        char last = t.isEmpty() ? ' ' : t.charAt(t.length() - 1);
        if (last == 'k') mul = 1L << 10; else if (last == 'm') mul = 1L << 20; else if (last == 'g') mul = 1L << 30;
        if (mul != 1) t = t.substring(0, t.length() - 1);
        return (long) (Double.parseDouble(t) * mul);
    }

    static String pid() {
        String n = ManagementFactory.getRuntimeMXBean().getName();
        int at = n.indexOf('@');
        return at > 0 ? n.substring(0, at) : n;
    }

    /** Value of a HotSpot VM option, or null if unavailable. */
    static String vmOption(String name) {
        try {
            com.sun.management.HotSpotDiagnosticMXBean hs =
                    ManagementFactory.getPlatformMXBean(com.sun.management.HotSpotDiagnosticMXBean.class);
            return hs.getVMOption(name).getValue();
        } catch (Throwable t) {
            return null;
        }
    }
}
