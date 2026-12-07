# B9 diagnostic build 2 (design §2.8, I2): FSDirConcatOp.concat applies the max-blocks-per-file check that addBlock makes.
import sys
p = sys.argv[1]
s = open(p).read()
def rep(old, new):
    global s
    assert s.count(old) == 1, (old, s.count(old))
    s = s.replace(old, new)
rep("""    INodeFile[] srcFiles = verifySrcFiles(fsd, srcs, targetIIP, pc);
""",
"""    INodeFile[] srcFiles = verifySrcFiles(fsd, srcs, targetIIP, pc);
    // DIAG-I2 (OOM-exp B9 diagnostic build 2, reused by S1 I2): the per-file block limit, applied to concat
    long diagTotal = targetIIP.getLastINode().asFile().numBlocks();
    for (INodeFile f : srcFiles) {
      diagTotal += f.numBlocks();
    }
    final long diagMax = fsd.getFSNamesystem().maxBlocksPerFile;
    if (diagTotal > diagMax) {
      throw new IOException("DIAG-I2 concat would make " + diagTotal
          + " blocks >= max-blocks-per-file " + diagMax);
    }
""")
open(p, 'w').write(s)
