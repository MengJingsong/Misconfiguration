# B9 diagnostic build 1 (design §2.8, I1): BlockManager.createLocatedBlocks builds at most 10,000 LocatedBlocks per call
# (newLocatedBlocks(10000) instead of Integer.MAX_VALUE) and logs DIAG-I1 once per truncated call. Attribution patch only.
import sys
p = sys.argv[1]
s = open(p).read()
def rep(old, new):
    global s
    assert s.count(old) == 1, (old, s.count(old))
    s = s.replace(old, new)
rep("""      LocatedBlockBuilder locatedBlocks = providedStorageMap
          .newLocatedBlocks(Integer.MAX_VALUE)""",
"""      // DIAG-I1 (OOM-exp B9 diagnostic build 1): bound the per-call build to the max-blocks-per-file default
      LocatedBlockBuilder locatedBlocks = providedStorageMap
          .newLocatedBlocks(10000)""")
rep("""      createLocatedBlockList(locatedBlocks, blocks, offset, length, mode);
      if (!inSnapshot) {""",
"""      createLocatedBlockList(locatedBlocks, blocks, offset, length, mode);
      if (locatedBlocks.isBlockMax()) {
        LOG.warn("DIAG-I1 truncated located blocks of a " + blocks.length + "-block file to 10000");
      }
      if (!inSnapshot) {""")
open(p, 'w').write(s)
