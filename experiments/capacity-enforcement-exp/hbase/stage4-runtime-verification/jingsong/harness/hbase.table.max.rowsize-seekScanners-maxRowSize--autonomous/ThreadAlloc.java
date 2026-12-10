// ThreadAlloc: per-thread allocated heap bytes of a local JVM, by attach (order 101 harness).
// measure-lib's JmxAttach reads attributes only; com.sun.management.ThreadMXBean#getThreadAllocatedBytes(long[])
// is an operation, so this small helper calls it through a platform MXBean proxy.
// Usage: java -cp .:$JAVA_HOME/lib/tools.jar ThreadAlloc <pid>
// Output: "T\t<epoch_ms>" then one line per live thread: "<id>\t<allocatedBytes>\t<name>" (name tabs/newlines -> _).
import com.sun.tools.attach.VirtualMachine;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import javax.management.MBeanServerConnection;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

public class ThreadAlloc {
  public static void main(String[] a) throws Exception {
    VirtualMachine vm = VirtualMachine.attach(a[0]);
    String addr;
    try {
      addr = vm.startLocalManagementAgent();
    } finally {
      vm.detach();
    }
    JMXConnector c = JMXConnectorFactory.connect(new JMXServiceURL(addr));
    try {
      MBeanServerConnection m = c.getMBeanServerConnection();
      com.sun.management.ThreadMXBean t = ManagementFactory.newPlatformMXBeanProxy(m,
        ManagementFactory.THREAD_MXBEAN_NAME, com.sun.management.ThreadMXBean.class);
      long[] ids = t.getAllThreadIds();
      long[] al = t.getThreadAllocatedBytes(ids);
      ThreadInfo[] ti = t.getThreadInfo(ids);
      StringBuilder sb = new StringBuilder();
      sb.append("T\t").append(System.currentTimeMillis()).append('\n');
      for (int i = 0; i < ids.length; i++) {
        if (ti[i] == null || al[i] < 0) {
          continue;
        }
        sb.append(ids[i]).append('\t').append(al[i]).append('\t')
          .append(ti[i].getThreadName().replaceAll("[\\t\\n\\r]", "_")).append('\n');
      }
      System.out.print(sb);
    } finally {
      c.close();
    }
  }
}
