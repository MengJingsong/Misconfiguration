package a18.ledger;

/** Read-only JMX view of the node ledger, registered as {@code a18.ledger:type=Ledger} when the mode is not OFF. */
public interface LedgerMXBean {
    String getMode();
    long getUsed();
    long getBudget();
    long getExternalUsed();
    long getPhantomBytes();
    long getRefusals();
    long getGcAssists();
    long getAssistStwMillis();
    long getReaperReleasedBytes();
    long getReaperBacklog();
    long getReclaims();
    long getReclaimedBytes();
    long getVictimActions();
    long getFootprintBytes();
    int getOwners();
    String getSiteHeld();
    String getTopOwners();
}
