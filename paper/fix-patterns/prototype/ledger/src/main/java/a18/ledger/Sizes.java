package a18.ledger;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

/**
 * Size helper shared by every mode that charges a given object (§2.1 "Sizes"; R-M3).
 * HotSpot 64-bit with compressed oops: object header 12 B, array header 16 B, reference 4 B, 8-byte alignment.
 */
public final class Sizes {
    private Sizes() {}

    public static final int OBJECT_HEADER = 12;
    public static final int ARRAY_HEADER = 16;
    public static final int REF = 4;

    /**
     * H-B13's calibrated FileStatus entry (R0a: histogram delta / entries, names included; E6) [A9].
     * The one calibrated constant left (§2.1).
     */
    public static final long FILESTATUS_ENTRY_R0A = 2094;

    /** True if this JVM runs G1 (any GC bean named "G1 ..."). */
    public static final boolean G1 = detectG1();
    /** G1 region size: -Da18.g1.region, else the VM option G1HeapRegionSize, else 0. */
    public static final long G1_REGION = detectRegion();

    public static long align8(long n) { return (n + 7) & ~7L; }

    /** byte[n] (or any array whose payload is n bytes): align8(16 + n). */
    public static long array(long n) { return align8(ARRAY_HEADER + n); }

    /** char[n]: align8(16 + 2n). */
    public static long charArray(long n) { return align8(ARRAY_HEADER + 2 * n); }

    /** An object shell whose instance fields take {@code fieldBytes} (refs 4 B each): align8(12 + fieldBytes). */
    public static long shell(long fieldBytes) { return align8(OBJECT_HEADER + fieldBytes); }

    /** ceil(n / region) x region for n >= region/2, on G1 only; n otherwise. */
    public static long g1Humongous(long n) { return G1 ? g1Humongous(n, G1_REGION) : n; }

    /** As {@link #g1Humongous(long)} with an explicit region size (region <= 0 means no rounding). */
    public static long g1Humongous(long n, long region) {
        if (region <= 0 || n < region / 2) return n;
        return ((n + region - 1) / region) * region;
    }

    private static boolean detectG1() {
        try {
            for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans())
                if (b.getName().startsWith("G1")) return true;
        } catch (Throwable t) { /* ignore */ }
        return false;
    }

    private static long detectRegion() {
        String p = System.getProperty("a18.g1.region");
        if (p != null) return Config.parseBytes(p);
        String v = Config.vmOption("G1HeapRegionSize");
        if (v != null) try { return Long.parseLong(v); } catch (NumberFormatException e) { /* ignore */ }
        return 0;
    }
}
