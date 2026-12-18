// JmxAttach: read platform/application MBeans of a local JVM by pid, without a JMX port.
// Part of experiments/measure-lib (see README.md). Compiled for Java 8; run with the TARGET JVM's own java
// (JDK 8 needs lib/tools.jar on the classpath; jvm.py does this).
//
//   JmxAttach <pid> get  <objectName> <attr>[ <attr>...]
//   JmxAttach <pid> poll <intervalMs> <durationS> <objectName>#<attr> [...]
//   JmxAttach <pid> query <objectNamePattern>
//
// Output: get   -> one line per value "<attr>[.<key>]\t<value>"
//         poll  -> TSV: header "epoch_ms\t<spec>...", then one row per sample; stops early when the JVM goes away;
//                  a sample whose bean/attribute cannot be read is written as NA (reason on stderr)
//         get retries a missing bean (InstanceNotFound) for up to 30 s (metrics2 re-registration)
//         query -> one ObjectName per line
// Side effect: starts the target's LOCAL management agent once (a few threads, ~1-2 MB). Do it during warm-up,
// before any baseline (README.md "Perturbation").
import com.sun.tools.attach.VirtualMachine;
import javax.management.*;
import javax.management.openmbean.CompositeData;
import javax.management.remote.*;
import java.util.*;

public class JmxAttach {
    static MBeanServerConnection connect(String pid) throws Exception {
        VirtualMachine vm = VirtualMachine.attach(pid);
        String addr;
        try { addr = vm.startLocalManagementAgent(); } finally { vm.detach(); }
        JMXConnector c = JMXConnectorFactory.connect(new JMXServiceURL(addr));
        return c.getMBeanServerConnection();
    }

    static void flatten(String name, Object v, List<String[]> out) {
        if (v instanceof CompositeData) {
            CompositeData cd = (CompositeData) v;
            for (String k : new TreeSet<String>(cd.getCompositeType().keySet())) flatten(name + "." + k, cd.get(k), out);
        } else if (v != null && v.getClass().isArray() && !(v instanceof String)) {
            out.add(new String[]{name, Arrays.deepToString(new Object[]{v}).replaceAll("^\\[|\\]$", "")});
        } else {
            out.add(new String[]{name, String.valueOf(v)});
        }
    }

    public static void main(String[] a) throws Exception {
        if (a.length < 2) { System.err.println("usage: JmxAttach <pid> get|poll|query ..."); System.exit(2); }
        MBeanServerConnection m = connect(a[0]);
        if (a[1].equals("get")) {
            ObjectName on = new ObjectName(a[2]);
            List<String[]> out = new ArrayList<String[]>();
            // Hadoop/HBase metrics2 unregisters and re-registers its MBeans when sources are added (e.g. a new
            // table's region metrics): a bean can be missing for a moment. Retry InstanceNotFound for up to 30 s.
            for (int i = 3; i < a.length; i++) {
                for (int tries = 0; ; tries++) {
                    try { flatten(a[i], m.getAttribute(on, a[i]), out); break; }
                    catch (InstanceNotFoundException e) {
                        if (tries >= 30) throw e;
                        System.err.println("not registered (yet/again), retry " + (tries + 1) + ": " + on);
                        Thread.sleep(1000);
                    }
                }
            }
            for (String[] kv : out) System.out.println(kv[0] + "\t" + kv[1]);
        } else if (a[1].equals("query")) {
            for (ObjectName on : new TreeSet<ObjectName>(m.queryNames(new ObjectName(a[2]), null))) System.out.println(on);
        } else if (a[1].equals("poll")) {
            long interval = Long.parseLong(a[2]);
            long end = System.currentTimeMillis() + 1000L * Long.parseLong(a[3]);
            int n = a.length - 4;
            ObjectName[] on = new ObjectName[n]; String[] at = new String[n];
            StringBuilder h = new StringBuilder("epoch_ms");
            for (int i = 0; i < n; i++) {
                String s = a[4 + i]; int k = s.lastIndexOf('#');
                on[i] = new ObjectName(s.substring(0, k)); at[i] = s.substring(k + 1); h.append('\t').append(s);
            }
            System.out.println(h); System.out.flush();
            long next = System.currentTimeMillis();
            while (System.currentTimeMillis() < end) {
                StringBuilder row = new StringBuilder(String.valueOf(System.currentTimeMillis()));
                try {
                    for (int i = 0; i < n; i++) {
                        String attr = at[i], key = null; int d = attr.indexOf('.');
                        if (d > 0) { key = attr.substring(d + 1); attr = attr.substring(0, d); }
                        Object v;
                        try {
                            v = m.getAttribute(on[i], attr);
                            if (key != null && v instanceof CompositeData) v = ((CompositeData) v).get(key);
                        } catch (JMException | RuntimeException miss) {
                            // e.g. a metrics2 bean re-registering: this sample is NA, never the previous value
                            System.err.println("NA at " + System.currentTimeMillis() + " " + a[4 + i] + ": " + miss);
                            v = "NA";
                        }
                        row.append('\t').append(v);
                    }
                } catch (java.io.IOException gone) { System.err.println("JVM gone: " + gone); break; }
                System.out.println(row); System.out.flush();
                next += interval;
                long sl = next - System.currentTimeMillis();
                if (sl > 0) Thread.sleep(sl);
            }
        } else { System.err.println("unknown command " + a[1]); System.exit(2); }
        System.exit(0);
    }
}
