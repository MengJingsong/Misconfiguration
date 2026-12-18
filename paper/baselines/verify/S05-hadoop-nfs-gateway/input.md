# S05-hadoop input — BL1 claim to screen (hadoop; DESIGN §9 Amendment 12 (b): stage 1 only)

Kit D (BL1-d, effort-scaled agent).

## Claim D147 (hadoop-d2-147)

- constraint: nfs.rtmax; nfs.wtmax; nfs.max.open.files; nfs.file.dump; nfs.stream.timeout; nfs.exports.cache.size
- location: RpcProgramNfs3.java:779-782; RpcProgramNfs3.java:1989-2007; WRITE3Request.java:41; OpenFileCtx.java:697; OpenFileCtxCache.java:53-54; OpenFileCtx.java:251; WriteManager.java:90-96; NfsExports.java:52-56

Claim text, as the analysis wrote it:

> **NFS gateway** — paths under `hadoop-hdfs-nfs/.../hdfs/nfs/nfs3/` - `nfs.rtmax` (1 MB) **H** - Constraint: one array per READ, times concurrent reads. - Location: `RpcProgramNfs3.java:779-782` - `nfs.wtmax` (1 MB) **H** - Constraint: advertised only, not enforced; WRITE buffers come from the client's length. - Location: `RpcProgramNfs3.java:1989-2007`, `WRITE3Request.java:41`, `OpenFileCtx.java:697` - `nfs.max.open.files` (256) **H/T** - Location: `OpenFileCtxCache.java:53-54,121-124` - `nfs.file.dump` (true) **H** - Constraint: false, or a failed dump-dir setup, means pending writes are unbounded. - Location: `OpenFileCtx.java:251,272-299,321,340` - `nfs.stream.timeout` (10 min) **H** - Location: `WriteManager.java:90-96` - `nfs.exports.cache.size` (512), `.expirytime.millis` **H** - Location: hadoop-nfs `NfsExports.java:52-56,155-158`

Adjudicator a1 ruled P with this evidence:

> nfs.wtmax is advertised but not enforced: WRITE3Request.java:41 allocates the client-declared length after RpcUtil.java:84-92 buffers a frame of client-chosen size, so NFS gateway heap per WRITE is unbounded by the 1 MB setting.

Adjudicator a2 ruled P with this evidence:

> Bundle includes nfs.wtmax, which WRITE does not enforce: WRITE3Request.java:41 -> XDR.readFixedOpaque allocates new byte[size] from the client-declared count (XDR.java:138-141), after RpcUtil's frame decoder accepts any fragment length (RpcUtil.java:84-96); memory follows the client, not the 1 MB advertised.
