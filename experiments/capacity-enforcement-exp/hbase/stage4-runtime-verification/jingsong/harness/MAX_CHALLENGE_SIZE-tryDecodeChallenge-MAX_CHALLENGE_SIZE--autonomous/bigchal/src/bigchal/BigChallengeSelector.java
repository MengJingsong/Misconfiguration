package bigchal;
import java.util.Collection;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.security.User;
import org.apache.hadoop.hbase.security.provider.AuthenticationProviderSelector;
import org.apache.hadoop.hbase.security.provider.SaslClientAuthenticationProvider;
import org.apache.hadoop.hbase.util.Pair;
import org.apache.hadoop.security.token.Token;
import org.apache.hadoop.security.token.TokenIdentifier;
public class BigChallengeSelector implements AuthenticationProviderSelector {
  private SaslClientAuthenticationProvider big;
  public void configure(Configuration conf, Collection<SaslClientAuthenticationProvider> ps) {
    big = ps.stream().filter(p -> p instanceof BigChallengeClientProvider).findFirst()
      .orElseThrow(() -> new IllegalStateException("BigChallengeClientProvider not loaded"));
  }
  public Pair<SaslClientAuthenticationProvider, Token<? extends TokenIdentifier>>
    selectProvider(String clusterId, User user) {
    return new Pair<>(big, null);
  }
}
