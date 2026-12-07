import sys
p = sys.argv[1]; s = open(p).read()
old = """        setupResponse(call, call.responseParams.returnStatus,
            call.responseParams.detailedErr, call.rv,
            call.responseParams.errorClass,
            call.responseParams.error);
      }"""
assert s.count(old) == 1
s = s.replace(old, old[:-8] + """
        // DIAG-I2 (OOM-exp U6 diagnostic build 2): drop the response proto once serialized
        call.rv = null;
      }""")
open(p, "w").write(s); print("patched")
