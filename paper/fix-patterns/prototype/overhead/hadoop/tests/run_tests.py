#!/usr/bin/env python3
"""Run the overhead.py tests: python3 -I tests/run_tests.py (exit 0 = all pass)."""
import os, sys, unittest, warnings

sys.dont_write_bytecode = True
warnings.simplefilter("ignore", ResourceWarning)
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.path.insert(0, os.path.dirname(here))
suite = unittest.defaultTestLoader.discover(here, pattern="test_*.py", top_level_dir=here)
res = unittest.TextTestRunner(stream=sys.stdout, verbosity=1).run(suite)
sys.exit(0 if res.wasSuccessful() else 1)
