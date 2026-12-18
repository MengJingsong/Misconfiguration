#!/usr/bin/env python3
"""Run all analysis unit tests: python3 -I analysis/tests/run_tests.py (exit 0 = all pass)."""
import contextlib, io, os, sys, unittest

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.path.insert(0, os.path.dirname(here))
suite = unittest.defaultTestLoader.discover(here, pattern="test_*.py", top_level_dir=here)
with contextlib.redirect_stderr(io.StringIO()) as err:     # the scripts' NOT MEASURED notes go to stderr
    res = unittest.TextTestRunner(stream=sys.stdout, verbosity=1).run(suite)
sys.exit(0 if res.wasSuccessful() else 1)
