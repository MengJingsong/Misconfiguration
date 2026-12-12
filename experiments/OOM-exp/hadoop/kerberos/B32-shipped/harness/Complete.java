// U32 arm CC encoder: a stock READ_BLOCK from the distribution's own Sender (design §2.5 "Wire format, arm CC").
import java.io.*;
import org.apache.hadoop.hdfs.protocol.ExtendedBlock;
import org.apache.hadoop.hdfs.protocol.datatransfer.Sender;
import org.apache.hadoop.hdfs.protocol.proto.DataTransferProtos;
import org.apache.hadoop.hdfs.protocolPB.PBHelperClient;
import org.apache.hadoop.hdfs.server.datanode.CachingStrategy;
import org.apache.hadoop.security.token.Token;

public class Complete {
  static void write(DataOutputStream out, String bpid, String clientName) throws IOException {
    new Sender(out).readBlock(new ExtendedBlock(bpid, 1L, 0L, 1L), new Token<>(), clientName, 0L, 1L, true,
        CachingStrategy.newDefaultStrategy());
  }
  static byte[] baseHeader(String bpid) {
    return DataTransferProtos.BaseHeaderProto.newBuilder()
        .setBlock(PBHelperClient.convert(new ExtendedBlock(bpid, 1L, 0L, 1L)))
        .setToken(PBHelperClient.convert(new Token<>())).build().toByteArray();
  }
}
