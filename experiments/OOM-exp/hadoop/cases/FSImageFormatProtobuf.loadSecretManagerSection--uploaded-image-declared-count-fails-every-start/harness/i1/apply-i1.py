"""U34 diagnostic build I1 (design §2.8): bounded pre-allocation in FSImageFormatProtobuf.Loader. In loadSecretManagerSection
and loadCacheManagerSection the initial capacities become Math.min(n, 1024), and every parseDelimitedFrom that returns null
before the declared count throws IOException("<SECTION> section truncated: <i> of <n> entries"). Usage: apply-i1.py <file>"""
import sys
p = sys.argv[1]; s = open(p).read()
R = [
("""      ArrayList<SecretManagerSection.DelegationKey> keys = Lists
          .newArrayListWithCapacity(numKeys);
      ArrayList<SecretManagerSection.PersistToken> tokens = Lists
          .newArrayListWithCapacity(numTokens);

      for (int i = 0; i < numKeys; ++i)
        keys.add(SecretManagerSection.DelegationKey.parseDelimitedFrom(in));
""",
"""      ArrayList<SecretManagerSection.DelegationKey> keys = Lists
          .newArrayListWithCapacity(Math.min(numKeys, 1024));
      ArrayList<SecretManagerSection.PersistToken> tokens = Lists
          .newArrayListWithCapacity(Math.min(numTokens, 1024));

      for (int i = 0; i < numKeys; ++i) {
        SecretManagerSection.DelegationKey k =
            SecretManagerSection.DelegationKey.parseDelimitedFrom(in);
        if (k == null) {
          throw new IOException("SECRET_MANAGER section truncated: " + i
              + " of " + numKeys + " entries");
        }
        keys.add(k);
      }
"""),
("""      for (int i = 0; i < numTokens; ++i) {
        tokens.add(SecretManagerSection.PersistToken.parseDelimitedFrom(in));
      }
""",
"""      for (int i = 0; i < numTokens; ++i) {
        SecretManagerSection.PersistToken t =
            SecretManagerSection.PersistToken.parseDelimitedFrom(in);
        if (t == null) {
          throw new IOException("SECRET_MANAGER section truncated: " + i
              + " of " + numTokens + " entries");
        }
        tokens.add(t);
      }
"""),
("""      ArrayList<CachePoolInfoProto> pools = Lists
          .newArrayListWithCapacity(numPools);
      ArrayList<CacheDirectiveInfoProto> directives = Lists
          .newArrayListWithCapacity(s.getNumDirectives());
""",
"""      ArrayList<CachePoolInfoProto> pools = Lists
          .newArrayListWithCapacity(Math.min(numPools, 1024));
      ArrayList<CacheDirectiveInfoProto> directives = Lists
          .newArrayListWithCapacity(Math.min(s.getNumDirectives(), 1024));
"""),
("""      for (int i = 0; i < numPools; ++i) {
        pools.add(CachePoolInfoProto.parseDelimitedFrom(in));
        counter.increment();
      }
      for (int i = 0; i < s.getNumDirectives(); ++i)
        directives.add(CacheDirectiveInfoProto.parseDelimitedFrom(in));
""",
"""      for (int i = 0; i < numPools; ++i) {
        CachePoolInfoProto p = CachePoolInfoProto.parseDelimitedFrom(in);
        if (p == null) {
          throw new IOException("CACHE_MANAGER section truncated: " + i
              + " of " + numPools + " entries");
        }
        pools.add(p);
        counter.increment();
      }
      for (int i = 0; i < s.getNumDirectives(); ++i) {
        CacheDirectiveInfoProto d = CacheDirectiveInfoProto.parseDelimitedFrom(in);
        if (d == null) {
          throw new IOException("CACHE_MANAGER section truncated: " + i
              + " of " + s.getNumDirectives() + " entries");
        }
        directives.add(d);
      }
"""),
]
for a, b in R:
    assert s.count(a) == 1, "anchor not found once: " + a[:60]
    s = s.replace(a, b)
open(p, "w").write(s)
print("i1 applied: %d replacements" % len(R))
