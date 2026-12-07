// Order 65 stage-4 (2026-12-06), post-run instrument: dumps every transaction of a ZooKeeper 3.8 transaction-log
// directory as  zxid(hex),time_ms,type,where,path,dataLength  (multi transactions are expanded into their sub-ops).
// Usage: java -cp "$(hadoop classpath):." TxnSizes <dataDir>/version-2 > txn-sizes.csv
import java.io.File;
import java.nio.ByteBuffer;
import org.apache.jute.Record;
import org.apache.zookeeper.ZooDefs.OpCode;
import org.apache.zookeeper.server.ByteBufferInputStream;
import org.apache.zookeeper.server.persistence.FileTxnLog;
import org.apache.zookeeper.server.persistence.TxnLog;
import org.apache.zookeeper.txn.CreateTxn;
import org.apache.zookeeper.txn.DeleteTxn;
import org.apache.zookeeper.txn.MultiTxn;
import org.apache.zookeeper.txn.SetDataTxn;
import org.apache.zookeeper.txn.Txn;
import org.apache.zookeeper.txn.TxnHeader;

public class TxnSizes {
  public static void main(String[] a) throws Exception {
    FileTxnLog log = new FileTxnLog(new File(a[0]));
    TxnLog.TxnIterator it = log.read(0);
    try {
      while (it.getHeader() != null) {
        TxnHeader h = it.getHeader();
        print(h.getZxid(), h.getTime(), h.getType(), it.getTxn(), "top");
        if (!it.next()) {
          break;
        }
      }
    } finally {
      it.close();
    }
  }

  static void print(long zxid, long time, int type, Record r, String where) throws Exception {
    if (r instanceof MultiTxn) {
      int i = 0;
      for (Txn t : ((MultiTxn) r).getTxns()) {
        Record sub = null;
        switch (t.getType()) {
          case OpCode.create: case OpCode.create2: case OpCode.createContainer:
            sub = new CreateTxn(); break;
          case OpCode.setData:
            sub = new SetDataTxn(); break;
          case OpCode.delete: case OpCode.deleteContainer:
            sub = new DeleteTxn(); break;
          default:
            break;
        }
        if (sub != null) {
          ByteBufferInputStream.byteBuffer2Record(ByteBuffer.wrap(t.getData()), sub);
        }
        print(zxid, time, t.getType(), sub, "multi[" + i + "]");
        i++;
      }
      return;
    }
    String path = "";
    int len = -1;
    if (r instanceof CreateTxn) {
      path = ((CreateTxn) r).getPath();
      len = ((CreateTxn) r).getData() == null ? 0 : ((CreateTxn) r).getData().length;
    } else if (r instanceof SetDataTxn) {
      path = ((SetDataTxn) r).getPath();
      len = ((SetDataTxn) r).getData() == null ? 0 : ((SetDataTxn) r).getData().length;
    } else if (r instanceof DeleteTxn) {
      path = ((DeleteTxn) r).getPath();
    }
    System.out.println("0x" + Long.toHexString(zxid) + "," + time + "," + type + "," + where + "," + path + "," + len);
  }
}
