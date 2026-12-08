# B30 diagnostic build 1 = S1 I1 patch unchanged (S1 design §2.8, I1): one location budget (dfs.ls.limit) per getBatchedListing call instead of one
# per listed path. Same charging rule as FSDirStatAndListingOp.getListing (located blocks x replication, EC: x units);
# when the call's budget is spent the loop stops and the existing hasMore/startAfter branch pages the rest.
# Attribution patch, not a proposed fix.
import sys
p = sys.argv[1]
s = open(p).read()
def rep(old, new):
    global s
    assert s.count(old) == 1, (old, s.count(old))
    s = s.replace(old, new)
rep("""      DirectoryListing lastListing = null;
      int numEntries = 0;
""", """      DirectoryListing lastListing = null;
      int numEntries = 0;
      // DIAG-I1 (OOM-exp S1 diagnostic build 1): one location budget per batched call
      int diagLocationBudget = dir.getLsLimit();
""")
rep("""          numEntries += listing.getPartialListing().size();
          lastListing = dirListing;
""", """          numEntries += listing.getPartialListing().size();
          if (needLocation) {
            for (HdfsFileStatus diagFs : listing.getPartialListing()) {
              if (diagFs instanceof HdfsLocatedFileStatus) {
                LocatedBlocks diagLbs =
                    ((HdfsLocatedFileStatus) diagFs).getLocatedBlocks();
                if (diagLbs != null) {
                  ErasureCodingPolicy diagEc = diagFs.getErasureCodingPolicy();
                  if (diagEc != null && !diagEc.isReplicationPolicy()) {
                    diagLocationBudget -= diagLbs.locatedBlockCount() *
                        (diagEc.getNumDataUnits() + diagEc.getNumParityUnits());
                  } else {
                    diagLocationBudget -=
                        diagLbs.locatedBlockCount() * diagFs.getReplication();
                  }
                }
              }
            }
          }
          lastListing = dirListing;
""")
rep("""        // Terminate if we've reached the maximum listing size
        if (numEntries >= dir.getListLimit()) {
          break;
        }
""", """        // Terminate if we've reached the maximum listing size
        if (numEntries >= dir.getListLimit()) {
          break;
        }
        if (needLocation && diagLocationBudget <= 0) {
          LOG.warn("DIAG-I1 batched listing stopped at path index {} of {}"
              + " (location budget {})", srcsIndex, srcs.length,
              diagLocationBudget);
          break;
        }
""")
open(p, 'w').write(s)
