package a18.ledger;

/** Evictable holders of a site (§2.5 step 2; H-B8 IndexCache FIFO eviction, HB-S8 flush request). */
public interface Reclaimer {
    /**
     * Called once per when-full event of {@code site}, from the refused thread, under the slow-path lock.
     * The reclaimer frees what it can (calling {@link Ledger#release}) and returns the bytes it freed or
     * asked to free (for reporting; may be 0). {@link Ledger#headroom(Site)} tells how much is still missing.
     */
    long reclaim(Site site, long bytesNeeded);
}
