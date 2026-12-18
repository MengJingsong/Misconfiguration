"""End-to-end: synthetic node-layout run directories -> pipeline.py -> decide.py (the chain the counted runs take)."""
import contextlib, io, os, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth as S  # noqa: E402
import a18common as C  # noqa: E402
import decide, pipeline  # noqa: E402

PLAN = C.load_json(os.path.join(S.ANALYSIS, "plan-hadoop.json"))
BUDGET = C.load_json(os.path.normpath(os.path.join(S.ANALYSIS, "..", "hooks", "hadoop", "f2", "budget.json")))
SPECS = C.load_json(os.path.join(S.ANALYSIS, "fingerprint-specs.json"))


def h8_d1_run(run, oom=False, gc_after_k=1000, diff=0, refuse=True):
    S.runlog(run, mode="D1", extra=[(S.T0 + 20, "H-B8 fetch end: TOTAL sent=100 k=90 refusedA18=10 late=0 connErr=0 "
                                                "seconds=20.0 fullyIssued=true")])
    S.w(os.path.join(run, "state"), "job=job_1_7\n")
    S.w(os.path.join(run, "logs", "nm.log"), "%s INFO up\n" % S.log4j(S.T0 - 20) +
        ("%s FATAL java.lang.OutOfMemoryError: Java heap space\n" % S.log4j(S.T0 + 30) if oom else ""))
    S.probe_log(run, "probe-nm.log", [(S.T0 + i, "OK", 4) for i in range(1, 51)])
    S.nm_gc_log(run, [S.full_gc(S.T0 + 30, gc_after_k)])
    site = "H-B8.entry@IndexCache"
    S.ledger_log(run, ["%.3f - - 0 0 %d D1 START budget=%d" % (S.T0 - 5, BUDGET["B"], BUDGET["B"])] +
                 (["%.3f %s JOB:job_1_7 100 5 %d D1 REFUSE" % (S.T0 + 3, site, BUDGET["B"])] if refuse else []))
    S.ledger_csv(run, [S.csv_row(S.T0 + 10, {site: 5000000}, {"H-B8": 5000000}, used=5000000, budget=BUDGET["B"])])
    S.recount_log(run, ["%.3f %s 5000000 %d %d" % (S.T0 + 11, site, 5000000 - diff, diff)])


class TestPipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="a18-pipe-")
        self.out = os.path.join(self.tmp, "results")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def go(self, runs):
        with contextlib.redirect_stderr(io.StringIO()):
            for r in runs:
                self.assertEqual(pipeline.run_one(r, self.out, BUDGET, PLAN, None, SPECS), "H-B8")
        return decide.Decider(PLAN, BUDGET, decide.load_results(self.out))

    def mk(self, n=3, **kw):
        runs = []
        for i in range(1, n + 1):
            r = os.path.join(self.tmp, "c-b8-d1-%d" % i)
            os.makedirs(r)
            h8_d1_run(r, **kw)
            runs.append(r)
        return runs

    def test_protects_end_to_end(self):
        d = self.go(self.mk())
        f = d.facts("c-b8-d1-1", "H-B8")
        self.assertEqual((f["counted"], f["E"], f["P"]["probe-nm.log"], f["held"], f["drift"], f["R_gt0"]),
                         (True, False, 1.0, "pass", True, True))
        self.assertIs(d.protects("H-B8/D1")[0], True)
        self.assertEqual(d.verdict("H-B8/D1")[0], "reported (x)")

    def test_held_fail_end_to_end(self):
        thr_k = BUDGET["held_check"]["H-B8"] // 1024
        d = self.go(self.mk(gc_after_k=thr_k + 1))
        self.assertEqual(d.facts("c-b8-d1-1", "H-B8")["held"], "fail")
        self.assertIs(d.protects("H-B8/D1")[0], False)

    def test_drift_and_R_end_to_end(self):
        lim = int(0.02 * BUDGET["B"])
        d = self.go(self.mk(diff=lim + 1))
        self.assertIs(d.facts("c-b8-d1-2", "H-B8")["drift"], False)
        shutil.rmtree(self.tmp); os.makedirs(self.tmp)
        d = self.go(self.mk(refuse=False))
        self.assertIs(d.protects("H-B8/D1")[0], False)

    def test_E_end_to_end(self):
        d = self.go(self.mk(oom=True))
        self.assertEqual((d.arm("H-B8/D1")["e"], d.protects("H-B8/D1")[0]), (3, False))

    def test_smoke_check_report(self):
        import runpy
        self.go(self.mk(n=1))
        buf = io.StringIO()
        sys.argv = ["smoke-check-report.py", os.path.join(self.out, "c-b8-d1-1")]
        with contextlib.redirect_stdout(buf):
            runpy.run_path(os.path.join(S.ANALYSIS, "smoke-check-report.py"), run_name="__main__")
        out = buf.getvalue()
        for what in ("endpoint: logs/nm.log read", "held: nm-gc.log Parallel Full GC records in the window",
                     "drift: ledger.csv + ledger-recount.log", "refusals: ledger.log + a18-summary"):
            self.assertIn("ok    " + what, out)
        self.assertIn("CHECK fingerprint: dump read", out)

    def test_missing_gc_log_undetermined(self):
        runs = self.mk()
        for r in runs:
            os.remove(os.path.join(r, "nm-gc.log"))
        d = self.go(runs)
        self.assertIs(d.protects("H-B8/D1")[0], None)


if __name__ == "__main__":
    unittest.main()
