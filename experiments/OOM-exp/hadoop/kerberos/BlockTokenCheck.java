// Smoke check (e) of the Kerberos kit: does the DataNode refuse a block write without a valid block token?
// Logs in from the keytab as the given principal, then talks DataTransferProtocol to the DataNode directly
// (the stock client classes: SaslDataTransferClient + Sender), bypassing DFSOutputStream:
//   E0  no SASL handshake at all, plain writeBlock op            -> DN drops the connection (no SASL magic number)
//   E1  SASL with a tampered block-token password                 -> SASL handshake refused
//   E2  SASL ok, writeBlock(new block) with an EMPTY token        -> ERROR_ACCESS_TOKEN
//   E3  SASL ok, writeBlock(new block) with ANOTHER block's token  -> ERROR_ACCESS_TOKEN
//   E4  SASL ok, writeBlock(new block) with its own write token   -> SUCCESS (positive control)
// Usage: java -cp <dir>:$(hadoop classpath) BlockTokenCheck <principal> <keytab>
import java.io.*;
import java.net.*;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.*;
import org.apache.hadoop.hdfs.*;
import org.apache.hadoop.hdfs.client.HdfsDataOutputStream;
import org.apache.hadoop.hdfs.protocol.*;
import org.apache.hadoop.hdfs.protocol.datatransfer.*;
import org.apache.hadoop.hdfs.protocol.datatransfer.sasl.*;
import org.apache.hadoop.hdfs.protocol.proto.DataTransferProtos.BlockOpResponseProto;
import org.apache.hadoop.hdfs.protocolPB.PBHelperClient;
import org.apache.hadoop.hdfs.security.token.block.BlockTokenIdentifier;
import org.apache.hadoop.hdfs.server.datanode.CachingStrategy;
import org.apache.hadoop.net.NetUtils;
import org.apache.hadoop.security.UserGroupInformation;
import org.apache.hadoop.security.token.Token;
import org.apache.hadoop.util.DataChecksum;
import org.apache.hadoop.fs.StorageType;

public class BlockTokenCheck {
  static Configuration conf;
  static DFSClient c;
  static int fails = 0;

  static void report(String id, boolean pass, String what) {
    System.out.println(new Date() + " " + id + " " + (pass ? "PASS" : "FAIL") + ": " + what);
    if (!pass) fails++;
  }

  // one writeBlock op; sasl=false sends it on the raw socket. Returns the DN's status or a description of the failure.
  static String writeBlock(DatanodeInfo dn, ExtendedBlock blk, Token<BlockTokenIdentifier> saslTok,
      Token<BlockTokenIdentifier> opTok, String storageId, boolean sasl) throws IOException {
    try (Socket s = new Socket()) {
      s.connect(NetUtils.createSocketAddr(dn.getXferAddr()), 10000);
      s.setSoTimeout(20000);
      OutputStream out = s.getOutputStream();
      InputStream in = s.getInputStream();
      if (sasl) {
        SaslDataTransferClient sc = new SaslDataTransferClient(conf,
            DataTransferSaslUtil.getSaslPropertiesResolver(conf), TrustedChannelResolver.getInstance(conf));
        try {
          IOStreamPair p = sc.socketSend(s, out, in, c, saslTok, dn);
          out = p.out; in = p.in;
        } catch (IOException e) {
          return "SASL-REFUSED " + e;
        }
      }
      DataOutputStream dos = new DataOutputStream(new BufferedOutputStream(out));
      new Sender(dos).writeBlock(blk, StorageType.DEFAULT, opTok, "BlockTokenCheck", new DatanodeInfo[0],
          new StorageType[0], null, BlockConstructionStage.PIPELINE_SETUP_CREATE, 1, 0, 0,
          blk.getGenerationStamp(), DataChecksum.newDataChecksum(DataChecksum.Type.CRC32C, 512),
          CachingStrategy.newDefaultStrategy(), false, false, new boolean[0], storageId, new String[0]);
      dos.flush();
      try {
        BlockOpResponseProto r = BlockOpResponseProto.parseFrom(PBHelperClient.vintPrefixed(new DataInputStream(in)));
        return r.getStatus() + (r.hasMessage() ? " message=" + r.getMessage() : "");
      } catch (IOException e) {
        return "NO-RESPONSE " + e;
      }
    }
  }

  public static void main(String[] a) throws Exception {
    conf = new HdfsConfiguration();
    UserGroupInformation.setConfiguration(conf);
    UserGroupInformation.loginUserFromKeytab(a[0], a[1]);
    System.out.println(new Date() + " logged in as " + UserGroupInformation.getLoginUser());
    DistributedFileSystem fs = (DistributedFileSystem) FileSystem.get(conf);
    c = fs.getClient();
    String home = fs.getHomeDirectory().toUri().getPath();
    Path p1 = new Path(home, "bt-check-1"), p2 = new Path(home, "bt-check-2");
    fs.delete(p1, false); fs.delete(p2, false);
    try (FSDataOutputStream o = fs.create(p1)) { o.write(new byte[4096]); }
    LocatedBlock lb1 = c.getLocatedBlocks(p1.toString(), 0).get(0);       // read token of block 1
    DatanodeInfo dn = lb1.getLocations()[0];
    // file 2: create, then allocate a block from the NameNode by hand -> a block id and its WRITE token
    HdfsDataOutputStream os2 = (HdfsDataOutputStream) fs.create(p2);
    long fileId = ((DFSOutputStream) os2.getWrappedStream()).getFileId();
    LocatedBlock lb2 = c.getNamenode().addBlock(p2.toString(), c.getClientName(), null, null, fileId, null, null);
    ExtendedBlock b2 = lb2.getBlock();
    String sid = lb2.getStorageIDs() != null && lb2.getStorageIDs().length > 0 ? lb2.getStorageIDs()[0] : null;
    Token<BlockTokenIdentifier> good = lb2.getBlockToken();
    System.out.println(new Date() + " DataNode " + dn.getXferAddr() + ", new block " + b2 + ", token kind "
        + good.getKind());

    String r = writeBlock(dn, b2, null, good, sid, false);
    report("E0", !r.startsWith("SUCCESS"), "writeBlock without SASL handshake (valid token in op) -> " + r);

    byte[] bad = good.getPassword().clone(); bad[0] ^= 0x55;
    Token<BlockTokenIdentifier> tampered = new Token<>(good.getIdentifier(), bad, good.getKind(), good.getService());
    r = writeBlock(dn, b2, tampered, good, sid, true);
    report("E1", r.startsWith("SASL-REFUSED"), "SASL with tampered block-token password -> " + r);

    r = writeBlock(dn, b2, good, new Token<BlockTokenIdentifier>(), sid, true);
    report("E2", r.startsWith("ERROR_ACCESS_TOKEN"), "writeBlock with empty block token -> " + r);

    r = writeBlock(dn, b2, good, lb1.getBlockToken(), sid, true);
    report("E3", r.startsWith("ERROR_ACCESS_TOKEN"), "writeBlock with another block's (read) token -> " + r);

    r = writeBlock(dn, b2, good, good, sid, true);
    report("E4", r.startsWith("SUCCESS"), "writeBlock with its own write token (control) -> " + r);

    try { c.getNamenode().abandonBlock(b2, fileId, p2.toString(), c.getClientName()); } catch (Exception e) { }
    fs.delete(p2, false); fs.delete(p1, false);
    try { os2.close(); } catch (Exception e) { }
    System.out.println(new Date() + " done, " + fails + " failed");
    System.exit(fails == 0 ? 0 : 1);
  }
}
