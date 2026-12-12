package a18.ledger;

import java.util.concurrent.ConcurrentHashMap;

/**
 * A charge or check point. {@code family} is the charge-point family of one case (all of its §3.2 rows),
 * used by PERSITE and PARTITION for their per-family caps (§2.1).
 */
public final class Site {
    /** Which arms use this point (§4.2 table columns). */
    public enum Role {
        SIMPLE, SIMPLE_PLUS, BREAKER, THROWER, D1,
        /**
         * A SIMPLE point at the same place as a D1 point (F1 erratum E-Q2, e.g. H-B8 IndexCache:132): active in
         * SIMPLE only, skipped by D1 / D1_NOGC / D14 so that the same bytes are not charged twice.
         */
        SIMPLE_COINCIDENT;
        final int bit = 1 << ordinal();
    }

    private static final ConcurrentHashMap<String, Site> REGISTRY = new ConcurrentHashMap<String, Site>();

    public final String name;
    public final String family;
    /** Bit mask of roles. Read by {@link Ledger#on(Site)}. */
    final int roles;

    private Site(String name, String family, int roles) {
        this.name = Output.clean(name);
        this.family = Output.clean(family);
        this.roles = roles;
    }

    /**
     * Defines (or returns the already defined) site. Names are unique; redefining a name with a different
     * family or role set is an error.
     */
    public static Site of(String name, String family, Role... roles) {
        int mask = 0;
        for (Role r : roles) mask |= r.bit;
        Site s = new Site(name, family, mask);
        Site prev = REGISTRY.putIfAbsent(s.name, s);
        if (prev == null) return s;
        if (prev.roles != mask || !prev.family.equals(s.family))
            throw new IllegalArgumentException("site " + name + " already defined with other family/roles");
        return prev;
    }

    public boolean has(Role r) { return (roles & r.bit) != 0; }

    @Override public String toString() { return name; }
}
