import java.io.*;
import org.apache.hadoop.hdfs.server.namenode.FSImageUtil;
import org.apache.hadoop.hdfs.server.namenode.FsImageProto.*;
/** Parses an fsimage the way FSImageFormatProtobuf.Loader does up to the section headers; allocates nothing from counts. */
public class ImgCheck {
  public static void main(String[] a) throws Exception {
    File f = new File(a[0]);
    try (RandomAccessFile raf = new RandomAccessFile(f, "r")) {
      System.out.println("magic ok: " + FSImageUtil.checkFileFormat(raf));
      FileSummary s = FSImageUtil.loadSummary(raf);
      System.out.println("ondisk " + s.getOndiskVersion() + " layout " + s.getLayoutVersion() + " codec '" + s.getCodec() + "'");
      for (FileSummary.Section sec : s.getSectionsList()) {
        try (FileInputStream in = new FileInputStream(f)) {
          in.getChannel().position(sec.getOffset());
          InputStream is = new BufferedInputStream(new org.apache.hadoop.util.LimitInputStream(in, sec.getLength()));
          String h;
          switch (sec.getName()) {
            case "NS_INFO": h = NameSystemSection.parseDelimitedFrom(is).toString(); break;
            case "INODE": h = INodeSection.parseDelimitedFrom(is).toString(); break;
            case "SECRET_MANAGER": h = SecretManagerSection.parseDelimitedFrom(is).toString(); break;
            case "CACHE_MANAGER": h = CacheManagerSection.parseDelimitedFrom(is).toString(); break;
            case "STRING_TABLE": h = StringTableSection.parseDelimitedFrom(is).toString(); break;
            default: h = "(not parsed)";
          }
          System.out.println(sec.getName() + " off " + sec.getOffset() + " len " + sec.getLength() + ": " + h.replace('\n', ' '));
        }
      }
    }
  }
}
