package a18.ledger;

import java.util.Collections;
import java.util.List;
import java.util.Map;

/** A point-in-time view of the ledger (§2.1 snapshot()); also what each ledger.csv row is made of. */
public final class Snapshot {
    public final long epochMillis;
    public final Mode mode;
    /** Sum of the ledger's own charges. */
    public final long used;
    public final long budget;
    /** Sum of the registered external pool counters (counted in single-sum modes only). */
    public final long external;
    public final long phantomBytes;
    public final int phantomRefs;
    public final Map<String, Long> siteHeld;
    public final Map<String, Long> familyHeld;
    /** Up to 5 owners by held bytes, descending (owner key -> bytes). */
    public final List<Map.Entry<String, Long>> topOwners;
    public final int owners;
    public final long liveCharges;
    public final long refusals;
    public final long gcRequests;
    public final long gcAssists;
    public final long assistStwMillis;
    public final long reaperReleasedBytes;
    public final long reaperBacklog;
    public final long reclaims;
    public final long reclaimedBytes;
    public final long victimActions;
    public final long explicitReleasesIgnored;
    public final long breakerG1Runs;
    public final long footprintBytes;

    Snapshot(long epochMillis, Mode mode, long used, long budget, long external, long phantomBytes, int phantomRefs,
             Map<String, Long> siteHeld, Map<String, Long> familyHeld, List<Map.Entry<String, Long>> topOwners,
             int owners, long liveCharges, long refusals, long gcRequests, long gcAssists, long assistStwMillis,
             long reaperReleasedBytes, long reaperBacklog, long reclaims, long reclaimedBytes, long victimActions,
             long explicitReleasesIgnored, long breakerG1Runs, long footprintBytes) {
        this.epochMillis = epochMillis; this.mode = mode; this.used = used; this.budget = budget;
        this.external = external; this.phantomBytes = phantomBytes; this.phantomRefs = phantomRefs;
        this.siteHeld = Collections.unmodifiableMap(siteHeld); this.familyHeld = Collections.unmodifiableMap(familyHeld);
        this.topOwners = Collections.unmodifiableList(topOwners); this.owners = owners; this.liveCharges = liveCharges;
        this.refusals = refusals; this.gcRequests = gcRequests; this.gcAssists = gcAssists;
        this.assistStwMillis = assistStwMillis; this.reaperReleasedBytes = reaperReleasedBytes;
        this.reaperBacklog = reaperBacklog; this.reclaims = reclaims; this.reclaimedBytes = reclaimedBytes;
        this.victimActions = victimActions; this.explicitReleasesIgnored = explicitReleasesIgnored;
        this.breakerG1Runs = breakerG1Runs; this.footprintBytes = footprintBytes;
    }

    static String join(Map<String, Long> m) {
        StringBuilder b = new StringBuilder();
        for (Map.Entry<String, Long> e : m.entrySet()) {
            if (b.length() > 0) b.append(';');
            b.append(e.getKey()).append('=').append(e.getValue());
        }
        return b.toString();
    }

    static String join(List<Map.Entry<String, Long>> l) {
        StringBuilder b = new StringBuilder();
        for (Map.Entry<String, Long> e : l) {
            if (b.length() > 0) b.append(';');
            b.append(e.getKey()).append('=').append(e.getValue());
        }
        return b.toString();
    }

    static final String CSV_HEADER = "epoch,mode,used,budget,external,phantom_bytes,site_held,family_held,top5_owners,"
            + "refusals,gc_requests,gc_assists,assist_stw_ms,reaper_released_bytes,reaper_backlog,ledger_footprint_bytes,"
            + "reclaims,reclaimed_bytes,victim_actions,owners,live_charges,phantom_refs,explicit_release_ignored,breaker_g1_runs";

    String csvRow() {
        return Output.epoch(epochMillis) + "," + mode + "," + used + "," + budget + "," + external + "," + phantomBytes
                + "," + join(siteHeld) + "," + join(familyHeld) + "," + join(topOwners) + "," + refusals + ","
                + gcRequests + "," + gcAssists + "," + assistStwMillis + "," + reaperReleasedBytes + "," + reaperBacklog
                + "," + footprintBytes + "," + reclaims + "," + reclaimedBytes + "," + victimActions + "," + owners
                + "," + liveCharges + "," + phantomRefs + "," + explicitReleasesIgnored + "," + breakerG1Runs;
    }

    @Override public String toString() { return CSV_HEADER + "\n" + csvRow(); }
}
