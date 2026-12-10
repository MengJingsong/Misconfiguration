// kinit from a keytab without the krb5-user package: Kerby's KrbClient (on MiniKdc's classpath) gets a TGT and
// stores it as an MIT-format ticket cache that the JDK/Hadoop client reads via KRB5CCNAME.
// (The JDK's own sun.security.krb5.internal.tools.Kinit is Windows-only and absent from OpenJDK 8 on Linux.)
// Usage: java -cp <classes>:<minikdc classpath> KitKinit <dir with krb5.conf> <keytab> <principal> <ccache file>
//        java -cp ... KitKinit --list <keytab>        (principals, kvno and enctypes in the keytab)
import java.io.File;
import org.apache.kerby.kerberos.kerb.client.KrbClient;
import org.apache.kerby.kerberos.kerb.keytab.Keytab;
import org.apache.kerby.kerberos.kerb.keytab.KeytabEntry;
import org.apache.kerby.kerberos.kerb.type.base.PrincipalName;
import org.apache.kerby.kerberos.kerb.type.ticket.TgtTicket;

public class KitKinit {
  public static void main(String[] a) throws Exception {
    if (a[0].equals("--list")) {
      Keytab kt = Keytab.loadKeytab(new File(a[1]));
      for (PrincipalName p : kt.getPrincipals()) {
        StringBuilder sb = new StringBuilder(p.getName()).append(" :");
        for (KeytabEntry e : kt.getKeytabEntries(p)) {
          sb.append(" ").append(e.getKey().getKeyType().getName()).append("(kvno ").append(e.getKvno()).append(")");
        }
        System.out.println(sb);
      }
      return;
    }
    KrbClient client = new KrbClient(new File(a[0]));
    client.init();
    TgtTicket tgt = client.requestTgt(a[2], new File(a[1]));
    File cc = new File(a[3]);
    if (cc.exists() && !cc.delete()) throw new RuntimeException("cannot replace " + cc);
    client.storeTicket(tgt, cc);
    System.out.println("TGT for " + tgt.getClientPrincipal().getName() + " enctype "
        + tgt.getSessionKey().getKeyType().getName() + " valid until " + tgt.getEncKdcRepPart().getEndTime()
        + " -> " + cc);
  }
}
