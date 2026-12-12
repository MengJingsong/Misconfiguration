package a18.ledger;

/** Thrown when the budget is full (§2.5 step 4). The hook maps it to the system's error path (§4.4). */
public final class LedgerFullException extends RuntimeException {
    private static final long serialVersionUID = 1L;
    public final String site;
    public final String owner;
    public final long bytes;
    /** The admission counter at refusal (sum incl. externals; family held in PERSITE/PARTITION; heap used in BREAKER). */
    public final long used;
    /** The applicable cap (B; B per family; B/2 per family; 0.95 x Xmx in BREAKER). */
    public final long budget;
    public final Mode mode;

    LedgerFullException(String site, String owner, long bytes, long used, long budget, Mode mode) {
        super("a18 ledger full: site=" + site + " owner=" + owner + " bytes=" + bytes + " used=" + used
                + " budget=" + budget + " mode=" + mode, null, false, false);
        this.site = site; this.owner = owner; this.bytes = bytes; this.used = used; this.budget = budget; this.mode = mode;
    }
}
