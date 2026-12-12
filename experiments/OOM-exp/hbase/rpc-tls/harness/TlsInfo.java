// U12 RPC-TLS: which TLS provider the 2.6.7 server would pick (X509Util.configureOpenSslIfAvailable:309-322 uses
// SslProvider.OPENSSL iff hbase.rpc.tls.useOpenSsl (default true) and the shaded OpenSsl.isAvailable()).
// Run with the distribution's lib/* on the classpath. Prints one line.
import org.apache.hbase.thirdparty.io.netty.handler.ssl.OpenSsl;

public class TlsInfo {
  public static void main(String[] a) {
    boolean av = OpenSsl.isAvailable();
    System.out.println("shaded OpenSsl.isAvailable=" + av + (av ? " version=" + OpenSsl.versionString()
      : " cause=" + OpenSsl.unavailabilityCause()) + " java=" + System.getProperty("java.version"));
  }
}
