"""U34 diagnostic build I2 (design §2.8): validate an uploaded image in ImageServlet.doPut after handleUploadImageRequest and
before saveDigestAndRenameCheckpointImage. Each received fsimage.ckpt_<txid> is checked: magic, FSImageUtil.loadSummary, and
each declared count (SECRET_MANAGER keys + tokens, CACHE_MANAGER pools + directives, STRING_TABLE entries, INODE inodes) <=
its section's length in bytes. On failure the ckpt files are deleted and an IOException is thrown (-> 410 PutImage failed).
Compressed images (codec set) skip the count check (not used at defaults). Usage: apply-i2.py <file>"""
import sys
p = sys.argv[1]; s = open(p).read()
A = """                          parsedParams.getFileSize(), getThrottler(conf));
                  nnImage.saveDigestAndRenameCheckpointImage(nnf, txid,
"""
B = """                          parsedParams.getFileSize(), getThrottler(conf));
                  validateUploadedImage(nnImage, txid);
                  nnImage.saveDigestAndRenameCheckpointImage(nnf, txid,
"""
assert s.count(A) == 1; s = s.replace(A, B)
M = """  private void sendError(HttpServletResponse response, int code, String message)
"""
V = """  /** U34 diagnostic I2: reject an uploaded image whose section headers declare more entries than the section has bytes. */
  private static void validateUploadedImage(FSImage nnImage, long txid)
      throws IOException {
    List<File> files = nnImage.getStorage().getFiles(
        NNStorage.NameNodeDirType.IMAGE, NNStorage.getCheckpointImageFileName(txid));
    for (File f : files) {
      String err = checkImageCounts(f);
      if (err != null) {
        for (File g : files) {
          if (!g.delete()) {
            LOG.warn("Could not delete " + g);
          }
        }
        throw new IOException("Uploaded image " + f.getName() + " rejected: " + err);
      }
    }
  }

  private static String checkImageCounts(File f) throws IOException {
    try (RandomAccessFile raf = new RandomAccessFile(f, "r")) {
      if (!FSImageUtil.checkFileFormat(raf)) {
        return "not a protobuf fsimage (magic)";
      }
      FsImageProto.FileSummary summary = FSImageUtil.loadSummary(raf);
      if (summary.hasCodec() && !summary.getCodec().isEmpty()) {
        return null;
      }
      for (FsImageProto.FileSummary.Section sec : summary.getSectionsList()) {
        String name = sec.getName();
        long declared;
        try (FileInputStream fin = new FileInputStream(f)) {
          fin.getChannel().position(sec.getOffset());
          InputStream in = new BufferedInputStream(
              new org.apache.hadoop.util.LimitInputStream(fin, sec.getLength()));
          if ("SECRET_MANAGER".equals(name)) {
            FsImageProto.SecretManagerSection h =
                FsImageProto.SecretManagerSection.parseDelimitedFrom(in);
            declared = (long) h.getNumKeys() + h.getNumTokens();
          } else if ("CACHE_MANAGER".equals(name)) {
            FsImageProto.CacheManagerSection h =
                FsImageProto.CacheManagerSection.parseDelimitedFrom(in);
            declared = (long) h.getNumPools() + h.getNumDirectives();
          } else if ("STRING_TABLE".equals(name)) {
            declared = FsImageProto.StringTableSection.parseDelimitedFrom(in).getNumEntry();
          } else if ("INODE".equals(name)) {
            declared = FsImageProto.INodeSection.parseDelimitedFrom(in).getNumInodes();
          } else {
            continue;
          }
        }
        if (declared > sec.getLength()) {
          return name + " declares " + declared + " entries in "
              + sec.getLength() + " bytes";
        }
      }
    }
    return null;
  }

"""
assert s.count(M) == 1; s = s.replace(M, V + M)
open(p, "w").write(s)
print("i2 applied")
