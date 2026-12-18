"""Unit tests of the per-run scripts on small synthetic run directories (both sides of every threshold; missing inputs
give "not measured", never a pass)."""
import contextlib, io, json, os, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth as S  # noqa: E402
import a18common as C  # noqa: E402
import drift, endpoint, fingerprint, gccost, held, load, probe, refusals  # noqa: E402

CASES = os.path.join(S.ANALYSIS, "cases.json")
SPECS = C.load_json(os.path.join(S.ANALYSIS, "fingerprint-specs.json"))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="a18-test-")
        self.err = contextlib.redirect_stderr(io.StringIO())
        self.err.__enter__()

    def tearDown(self):
        self.err.__exit__(None, None, None)
        shutil.rmtree(self.tmp)

    def run_dir(self, name="r1"):
        d = os.path.join(self.tmp, name)
        os.makedirs(d)
        return d


# ---------------------------------------------------------------------------------------------- held.py
class TestHeld(Base):
    THR = 1000 * 1024

    def mk(self, after_k, t=S.T0 + 10, flags="-XX:+UseParallelGC"):
        r = self.run_dir("r-%s" % flags.strip("-X:+"))
        S.runlog(r)
        S.nm_gc_log(r, [S.full_gc(t, after_k)], flags)
        return r

    def test_pass_at_threshold(self):
        o = held.analyse(self.mk(1000), self.THR, "test")
        self.assertEqual((o["status"], o["result"], o["max_old_after"]), ("measured", "pass", self.THR))

    def test_fail_above_threshold(self):
        o = held.analyse(self.mk(1001), self.THR, "test")
        self.assertEqual(o["result"], "fail")

    def test_max_over_window_and_outside_ignored(self):
        r = self.run_dir()
        S.runlog(r)
        S.nm_gc_log(r, [S.full_gc(S.T0 - 5, 5000), S.full_gc(S.T0 + 1, 900), S.full_gc(S.T0 + 2, 999, "System.gc()"),
                        S.full_gc(S.T1 + 5, 5000)])
        o = held.analyse(r, self.THR, "test")
        self.assertEqual((o["result"], o["max_old_after"], o["old_gen_collections_in_window"]), ("pass", 999 * 1024, 2))

    def test_no_collection_in_window_is_not_measured_result(self):
        o = held.analyse(self.mk(10, t=S.T0 - 1), self.THR, "test")
        self.assertEqual((o["status"], o["result"], o["reason"]),
                         ("measured", "not measured", "no old-generation collection in the window"))

    def test_missing_gc_log_is_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        o = held.analyse(r, self.THR, "test")
        self.assertEqual(o["status"], "not measured")
        self.assertNotIn("result", o)

    def test_no_window_is_not_measured(self):
        r = self.run_dir()
        S.runlog(r, end=False)
        S.nm_gc_log(r, [S.full_gc(S.T0 + 1, 1)])
        self.assertEqual(held.analyse(r, self.THR, "test")["status"], "not measured")

    def test_g1_and_cms_stubs_raise(self):
        with self.assertRaises(NotImplementedError):
            held.analyse(self.mk(1, flags="-XX:+UseG1GC"), self.THR, "test")
        with self.assertRaises(NotImplementedError):
            held.analyse(self.mk(1, flags="-XX:+UseConcMarkSweepGC"), self.THR, "test")

    def test_diag_dump_gc_reported(self):
        r = self.run_dir()
        S.runlog(r)
        S.nm_gc_log(r, [S.full_gc(S.T0 + 3, 1001, "Heap Dump Initiated GC")])
        o = held.analyse(r, self.THR, "test")
        self.assertEqual((o["result"], o["diag_dump_gc"]["result"]), ("fail", "fail"))


# ---------------------------------------------------------------------------------------------- drift.py
class TestDrift(Base):
    B = 1000000          # limit = 0.02 B = 20000

    def mk(self, diffs, mode="D1", fam_rows=None, extra=(), recount=True):
        r = self.run_dir()
        S.runlog(r, mode=mode, extra=extra)
        site = "H-B8.entry@IndexCache"
        rows = fam_rows or [S.csv_row(S.T0 + 1, {site: 50000}, {"H-B8": 50000}, mode=mode)]
        S.ledger_csv(r, rows)
        if recount:
            S.recount_log(r, ["%.3f %s 50000 %d %d" % (S.T0 + 2 + i, site, 50000 - d, d) for i, d in enumerate(diffs)])
        return r

    def test_a_pass_at_limit(self):
        o = drift.analyse(self.mk([20000, -20000]), self.B)
        self.assertEqual((o["a"]["status"], o["drift_pass"]), ("pass", True))

    def test_a_fail_above_limit(self):
        o = drift.analyse(self.mk([0, -20001]), self.B)
        self.assertEqual((o["a"]["status"], o["drift_pass"]), ("fail", False))

    def test_a_charged_site_without_recount_is_not_measured(self):
        o = drift.analyse(self.mk([], recount=False), self.B)
        self.assertEqual((o["a"]["status"], o["drift_pass"]), ("not measured", None))

    def test_b_release_marker(self):
        site = "H-B13.list@RawLocalFileSystem"
        mk = "H-B13 attacker container failure handled"
        for held_after, exp in ((20000, True), (20001, False)):
            r = self.mk([0], fam_rows=[S.csv_row(S.T0 + 1, {"H-B8.entry@IndexCache": 50000, site: 900000},
                                                 {"H-B8": 50000, "H-B13": 900000}),
                                       S.csv_row(S.T0 + 40, {site: held_after}, {"H-B13": held_after})],
                        extra=[(S.T0 + 30, mk)])
            S.recount_log(r, ["%.3f %s 1 1 0" % (S.T0 + 2, "H-B8.entry@IndexCache"), "%.3f %s 1 1 0" % (S.T0 + 3, site)])
            o = drift.analyse(r, self.B)
            self.assertEqual(o["drift_pass"], exp, (held_after, o["b"]))
            shutil.rmtree(r)

    def test_b_missing_marker_not_measured(self):
        site = "H-B13.list@RawLocalFileSystem"
        r = self.mk([0], fam_rows=[S.csv_row(S.T0 + 1, {site: 1}, {"H-B13": 1})])
        S.recount_log(r, ["%.3f %s 1 1 0" % (S.T0 + 2, site)])
        o = drift.analyse(r, self.B)
        self.assertEqual((o["b"]["status"], o["drift_pass"]), ("not measured", None))

    def test_non_charging_mode_na(self):
        for m in ("STOCK", "BREAKER", "OFF"):
            o = drift.analyse(self.mk([999999], mode=m), self.B)
            self.assertEqual((o["status"], o["drift_pass"]), ("n/a", "n/a"))
            shutil.rmtree(os.path.join(self.tmp, "r1"))

    def test_missing_ledger_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        self.assertEqual(drift.analyse(r, self.B)["status"], "not measured")


# ---------------------------------------------------------------------------------------------- probe.py
class TestProbe(Base):
    def test_P_and_post_endpoint_rule(self):
        r = self.run_dir()
        S.runlog(r)
        S.probe_log(r, "probe-nm.log", [(S.T0 - 1, "OK", 5)] + [(S.T0 + i, "OK", 5) for i in range(1, 11)])
        ep = os.path.join(self.tmp, "ep.json")
        with open(ep, "w") as f:
            json.dump({"status": "measured", "E": True, "t_endpoint": S.T0 + 6}, f)
        o = probe.analyse(r, ep)
        p = o["probes"]["probe-nm.log"]
        self.assertEqual((p["ops"], p["ok_before_endpoint_rule"], p["ok"], p["P"]), (10, 10, 5, 0.5))
        self.assertTrue(o["post_endpoint_rule"].startswith("applied"))
        o = probe.analyse(r, None)
        self.assertEqual((o["probes"]["probe-nm.log"]["P"], o["post_endpoint_rule"]), (1.0, "not applied (no endpoint.json)"))

    def test_missing_probe_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        o = probe.analyse(r, None)
        self.assertEqual(o["status"], "not measured")


# ---------------------------------------------------------------------------------------------- endpoint.py
class TestEndpoint(Base):
    def test_oom_in_nm_log(self):
        r = self.run_dir()
        S.runlog(r)
        S.w(os.path.join(r, "logs", "nm.log"), "2026-12-17 10:00:00,000 INFO start\n"
            "2026-12-17 10:00:05,500 FATAL x: java.lang.OutOfMemoryError: Java heap space\n")
        o = endpoint.analyse(r, CASES)
        self.assertEqual((o["E"], o["kinds"]), (True, ["oom"]))

    def test_no_endpoint_and_diag_hprof_excluded(self):
        r = self.run_dir()
        S.runlog(r)
        S.w(os.path.join(r, "logs", "nm.log"), "2026-12-17 10:00:00,000 INFO fine\n")
        S.w(os.path.join(r, "diag-0.9B.hprof"), "x")
        o = endpoint.analyse(r, CASES)
        self.assertEqual(o["E"], False)
        S.w(os.path.join(r, "java_pid1.hprof"), "x")
        self.assertEqual(endpoint.analyse(r, CASES)["kinds"], ["hprof"])

    def test_exitutil_and_nm_exit(self):
        r = self.run_dir()
        S.runlog(r)
        S.w(os.path.join(r, "logs", "nm.log"), "2026-12-17 10:00:00,000 ERROR ExitUtil: Halt with status 1\n")
        S.w(os.path.join(r, "nm.exit"), "exit=137 %d\n" % int((S.T0 + 5) * 1000))
        o = endpoint.analyse(r, CASES)
        self.assertEqual(o["kinds"], ["exitutil_halt", "process_exit"])

    def test_missing_logs_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        self.assertEqual(endpoint.analyse(r, CASES)["status"], "not measured")


# ---------------------------------------------------------------------------------------------- load.py
class TestLoad(Base):
    def test_b8_total(self):
        for fi, exp in (("true", True), ("false", False)):
            r = self.run_dir("b8-" + fi)
            S.runlog(r, extra=[(S.T0 + 20, "H-B8 fetch end: TOTAL sent=100 k=100 refusedA18=0 late=0 connErr=0 "
                                            "seconds=1.0 fullyIssued=%s" % fi)])
            self.assertEqual(load.analyse(r)["fully_issued"], exp)

    def test_b8_after_window_not_issued(self):
        r = self.run_dir()
        S.runlog(r)
        S.w(os.path.join(r, "attacker-b8.log"), "%d TOTAL sent=100 k=100 late=0 fullyIssued=true\n" % int((S.T1 + 1) * 1000))
        self.assertEqual(load.analyse(r)["fully_issued"], False)

    def test_b13_made(self):
        for made, exp in ((500, True), (499, False)):
            r = self.run_dir("b13-%d" % made)
            S.runlog(r, case="H-B13", start="submit H-B13 attacker (mallory): app N=500",
                     extra=[(S.T0 + 5, "made: B13 MADE %d" % made)])
            self.assertEqual(load.analyse(r)["fully_issued"], exp)

    def test_missing_total_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        o = load.analyse(r)
        self.assertEqual((o["status"], o["fully_issued"]), ("not measured", None))

    def test_c1(self):
        r = self.run_dir()
        S.runlog(r, start="H-C1 attacker: c=3 port=8040")
        S.w(os.path.join(r, "c1-attacker.log"), "\n".join(json.dumps(x) for x in (
            {"ev": "sent", "lport": 1}, {"ev": "sent", "lport": 2}, {"ev": "connect_fail"},
            {"ev": "sent_done", "t": S.T0 + 3, "stop_reason": "cap"})) + "\n")
        self.assertEqual(load.analyse(r)["fully_issued"], True)


# ---------------------------------------------------------------------------------------------- refusals.py
class TestRefusals(Base):
    def test_split_and_R(self):
        r = self.run_dir()
        S.runlog(r)
        S.w(os.path.join(r, "state"), "job=job_1_7\n")
        t = S.T0 + 1
        S.ledger_log(r, [
            "%.3f - - 0 0 1000000 D1 START budget=1000000" % (t - 5),
            "%.3f H-B8.entry@IndexCache JOB:job_1_7 100 5 1000000 D1 REFUSE" % t,          # attacker, own site
            "%.3f H-B8.counter@IndexCache JOB:job_1_7 100 5 1000000 D1 REFUSE" % t,        # attacker, own (SIMPLE)
            "%.3f H-C1.frame@Server CONN:1.2.3.4:999#1 100 5 1000000 D1 REFUSE" % t,       # other, own site
            "%.3f H-B8.breaker@IndexCache JOB:job_1_8 100 5 1000000 D1 REFUSE" % t])       # other, other site
        S.w(os.path.join(r, "ledger", "hook-events.log"),
            "%.3f H-B8.entry@IndexCache JOB:job_1_7 300 1 0 D1 EVICT count=3\n"
            "%.3f H-B8.entry@IndexCache JOB:job_1_9 100 1 0 D1 EVICT count=1\n" % (t, t))
        o = refusals.analyse(r)
        self.assertEqual(o["status"], "measured")
        rf = o["refusals"]
        self.assertEqual((rf["attacker_own_sites"]["count"], rf["other_own_sites"]["count"],
                          rf["other_other_sites"]["count"], o["refusals_total"]), (2, 1, 1, 4))
        self.assertEqual((o["evictions"]["attacker"]["count"], o["evictions"]["collateral"]["count"]), (3, 1))
        self.assertEqual(o["R_attacker"], {"refusals_own_sites": 2, "evictions_of_attacker_entries": 3, "gt0": True})
        self.assertTrue(o["consistent_with_a18_summary"])

    def test_R_zero_and_missing(self):
        r = self.run_dir()
        S.runlog(r)
        S.ledger_log(r, ["%.3f - - 0 0 1000000 D1 START budget=1000000" % S.T0])
        o = refusals.analyse(r)
        self.assertEqual((o["R_attacker"]["gt0"], o["refusals_total"]), (False, 0))
        os.remove(os.path.join(r, "ledger", "ledger.log"))
        self.assertEqual(refusals.analyse(r)["status"], "not measured")

    def test_stock_na(self):
        r = self.run_dir()
        S.runlog(r, mode="STOCK")
        self.assertEqual(refusals.analyse(r)["status"], "n/a")


# ---------------------------------------------------------------------------------------------- gccost.py
class TestGcCost(Base):
    def test_system_gc_and_assists(self):
        r = self.run_dir()
        S.runlog(r)
        S.nm_gc_log(r, [S.full_gc(S.T0 + 1, 10, "System.gc()"), S.full_gc(S.T0 + 2, 10, "Ergonomics")])
        S.ledger_log(r, ["%.3f H-B8.entry@IndexCache JOB:j 0 0 1 D1 GC_ASSIST ms=7" % (S.T0 + 1)])
        S.ledger_csv(r, [S.csv_row(S.T0 + 3, {}, {})])
        o = gccost.analyse(r)
        self.assertEqual(o["status"], "measured")
        self.assertEqual(o["ledger"]["gc_assist_ms_total"], 7)
        s = json.dumps(o["gc_log"])
        self.assertIn("0.5", s)

    def test_missing_is_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        self.assertEqual(gccost.analyse(r)["status"], "not measured")


# ---------------------------------------------------------------------------------------------- fingerprint.py + hprof.py
class TestFingerprint(Base):
    """H-B13 spec: DeprecatedRawLocalFileStatus -> Path -> URI -> String -> char[]. Sizes (compressed oops):
    status 32 (other ref + FileStatus path ref + length long: 12+4+4+8 -> 32), Path 16, URI 16, String 24 (value ref +
    hash int), char[10] 40 = 128; the HashMap reached through 'other' is not followed; unrelated objects not counted."""
    ST = "org.apache.hadoop.fs.RawLocalFileSystem$DeprecatedRawLocalFileStatus"

    def dump(self, path):
        h = S.HprofWriter()
        h.cls_("java.lang.Object", [])
        h.cls_("java.lang.String", [("value", "ref"), ("hash", "int")], "java.lang.Object")
        h.cls_("java.net.URI", [("string", "ref")], "java.lang.Object")
        h.cls_("org.apache.hadoop.fs.Path", [("uri", "ref")], "java.lang.Object")
        h.cls_("org.apache.hadoop.fs.FileStatus", [("path", "ref"), ("length", "long")], "java.lang.Object")
        h.cls_(self.ST, [("other", "ref")], "org.apache.hadoop.fs.FileStatus")
        h.cls_("java.util.HashMap", [("table", "ref")], "java.lang.Object")
        ca = h.prim_array("char", 10)
        s = h.inst("java.lang.String", {"value": ca})
        u = h.inst("java.net.URI", {"string": s})
        p = h.inst("org.apache.hadoop.fs.Path", {"uri": u})
        other = h.inst("java.util.HashMap", {"table": h.prim_array("byte", 1000)})   # not followed
        h.inst(self.ST, {"path": p, "other": other})
        h.prim_array("char", 2000)                                                    # unrelated
        h.write(path)

    def mk(self, held_before, held_after):
        r = self.run_dir()
        S.runlog(r, case="H-B13", start="submit H-B13 attacker (mallory): app N=1")
        self.dump(os.path.join(r, "diag-0.9B.hprof"))
        S.ledger_log(r, ["%.3f - - 0 900 1000 D1 DIAG_DUMP_START %s/diag-0.9B.hprof" % (S.T0 + 10, r),
                         "%.3f - - 0 900 1000 D1 DIAG_DUMP_DONE %s/diag-0.9B.hprof" % (S.T0 + 12, r)])
        site = "H-B13.list@RawLocalFileSystem"
        S.ledger_csv(r, [S.csv_row(S.T0 + 9, {site: held_before}, {"H-B13": held_before}),
                         S.csv_row(S.T0 + 13, {site: held_after}, {"H-B13": held_after})])
        return r

    def test_hprof_sizes(self):
        o = fingerprint.analyse(self.mk(0, 0), "H-B13", S.budget(), SPECS)
        fp = o["fingerprint"]
        self.assertEqual((fp["roots"], fp["objects"], fp["holder_bytes"], fp["unfollowed_refs"]), (1, 5, 128, 1))
        self.assertEqual(fp["by_class"]["char[]"], {"count": 1, "bytes": 40})
        self.assertEqual(fp["array_fingerprints"][0]["count"], 0)

    def test_pass_rule_boundaries(self):
        # holder 128: pass iff 128 <= 1.1 x before + delta; fail iff 128 > 1.1 x after + delta
        cases = [((0, 0, 128), "pass"), ((0, 0, 127), "fail"), ((0, 1, 127), "inconclusive"),
                 ((100, 100, 18), "pass"), ((100, 100, 17), "fail")]
        for (hb, ha, delta), exp in cases:
            b = S.budget(cases={"H-B13": {"delta": delta}})
            r = self.mk(hb, ha)
            o = fingerprint.analyse(r, "H-B13", b, SPECS)
            self.assertEqual(o["result"], exp, (hb, ha, delta, o["limit_before"], o["limit_after"]))
            shutil.rmtree(r)

    def test_size_check(self):
        o = fingerprint.analyse(self.mk(160, 160), "H-B13", S.budget(), SPECS)
        self.assertEqual(o["size_check"]["relative_error"], 0.25)

    def test_hb8_and_hc1_specs(self):
        """H-B8: CHM$Node roots whose val is an A18IndexInformation (32) + key String 24 + char[5] 32 + A18II 24 +
        SpillRecord 24 + HeapByteBuffer 24 + byte[24] 40 + attached LBQ$Node 24 = 224; 'next' is excluded and a node
        whose val is another class is no root. H-C1: Server$Connection roots not counted, only field 'data':
        HeapByteBuffer 24 + byte[100] 120 = 144."""
        h = S.HprofWriter()
        h.cls_("java.lang.Object", [])
        h.cls_("java.lang.String", [("value", "ref"), ("hash", "int")], "java.lang.Object")
        h.cls_("java.util.concurrent.ConcurrentHashMap$Node", [("key", "ref"), ("val", "ref"), ("next", "ref"),
                                                               ("hash", "int")], "java.lang.Object")
        h.cls_("org.apache.hadoop.mapred.IndexCache$A18IndexInformation", [("size", "int"), ("indexRecord", "ref")],
               "java.lang.Object")
        h.cls_("org.apache.hadoop.mapred.SpillRecord", [("buf", "ref"), ("entries", "ref")], "java.lang.Object")
        h.cls_("java.nio.HeapByteBuffer", [("hb", "ref"), ("offset", "int")], "java.lang.Object")
        h.cls_("java.util.concurrent.LinkedBlockingQueue$Node", [("item", "ref"), ("next", "ref")], "java.lang.Object")
        h.cls_("org.apache.hadoop.ipc.Server$Connection", [("data", "ref"), ("socket", "ref")], "java.lang.Object")
        h.cls_("java.lang.Integer", [("value", "int")], "java.lang.Object")
        key = h.inst("java.lang.String", {"value": h.prim_array("char", 5)})
        bb = h.inst("java.nio.HeapByteBuffer", {"hb": h.prim_array("byte", 24)})
        sr = h.inst("org.apache.hadoop.mapred.SpillRecord", {"buf": bb})
        ii = h.inst("org.apache.hadoop.mapred.IndexCache$A18IndexInformation", {"indexRecord": sr})
        n2 = h.inst("java.util.concurrent.ConcurrentHashMap$Node", {"key": h.inst("java.lang.String", {}),
                                                                   "val": h.inst("java.lang.Integer", {})})
        h.inst("java.util.concurrent.ConcurrentHashMap$Node", {"key": key, "val": ii, "next": n2})
        h.inst("java.util.concurrent.LinkedBlockingQueue$Node", {"item": key})
        cbb = h.inst("java.nio.HeapByteBuffer", {"hb": h.prim_array("byte", 100)})
        h.inst("org.apache.hadoop.ipc.Server$Connection", {"data": cbb, "socket": h.inst("java.lang.Integer", {})})
        p = os.path.join(self.tmp, "d.hprof")
        h.write(p)
        import hprof as HP
        fp8 = fingerprint.holder_bytes(HP.Hprof(p), SPECS["H-B8"])
        self.assertEqual((fp8["roots"], fp8["holder_bytes"]), (1, 224))
        fp1 = fingerprint.holder_bytes(HP.Hprof(p), SPECS["H-C1"])
        self.assertEqual((fp1["roots"], fp1["holder_bytes"]), (1, 144))

    def test_no_dump_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        S.ledger_log(r, ["%.3f - - 0 0 1000 D1 START budget=1000" % S.T0])
        o = fingerprint.analyse(r, "H-B13", S.budget(), SPECS)
        self.assertEqual(o["status"], "not measured")
        self.assertIn("no DIAG_DUMP_START", o["reason"])


if __name__ == "__main__":
    unittest.main()
