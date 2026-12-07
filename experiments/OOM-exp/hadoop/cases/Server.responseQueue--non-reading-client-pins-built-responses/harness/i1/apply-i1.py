import sys
p = sys.argv[1]
s = open(p).read()
def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old, s.count(old))
    s = s.replace(old, new)
rep("""    private LinkedList<RpcCall> responseQueue;
    // number of outstanding rpcs""",
"""    private LinkedList<RpcCall> responseQueue;
    // DIAG-I1 (OOM-exp U6 diagnostic build 1): bytes of queued, unsent responses;
    // guarded by the responseQueue lock
    private long queuedRespBytes;
    // number of outstanding rpcs""")
rep("""          if (!call.rpcResponse.hasRemaining()) {
            //Clear out the response buffer so it can be collected
            call.rpcResponse = null;""",
"""          if (!call.rpcResponse.hasRemaining()) {
            // DIAG-I1: the response has left the queue
            call.connection.queuedRespBytes -= call.rpcResponse.limit();
            //Clear out the response buffer so it can be collected
            call.rpcResponse = null;""")
rep("""        if (call.connection.useWrap) {
          wrapWithSasl(call);
        }
        call.connection.responseQueue.addLast(call);""",
"""        if (call.connection.useWrap) {
          wrapWithSasl(call);
        }
        // DIAG-I1: bound the bytes of queued responses per connection (64 MiB)
        call.connection.queuedRespBytes += call.rpcResponse.remaining();
        if (call.connection.queuedRespBytes > DIAG_I1_MAX_QUEUED_BYTES) {
          LOG.warn("DIAG-I1 closing " + call.connection
              + ": queued response bytes " + call.connection.queuedRespBytes);
          call.connection.responseQueue.clear();
          call.connection.queuedRespBytes = 0;
          closeConnection(call.connection);
          return;
        }
        call.connection.responseQueue.addLast(call);""")
rep("""    private synchronized void incPending() {   // call waiting to be enqueued.""",
"""    // DIAG-I1 bound on queued response bytes per connection
    private static final long DIAG_I1_MAX_QUEUED_BYTES = 64L * 1024 * 1024;

    private synchronized void incPending() {   // call waiting to be enqueued.""")
open(p, "w").write(s)
print("patched")
