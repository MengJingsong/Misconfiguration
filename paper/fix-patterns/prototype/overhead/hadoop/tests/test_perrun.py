#!/usr/bin/env python3
"""overhead.py per-run parsing and budget tests on synthetic run directories (tests/synth.py)."""
import json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import overhead as O  # noqa: E402
import synth as S     # noqa: E402

F2_BUDGET = os.path.join(HERE, "..", "..", "..", "hooks", "hadoop", "f2", "budget.json")


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="oh-test-")

    def tearDown(self):
        shutil.rmtree(self.d)


class NNBench(Base):
    def test_throughput_cpu_gc_alloc(self):
        m = O.run_metrics(S.make_run(self.d, "r1", wl="nnbench"))
        M = m["metrics"]
        self.assertTrue(m["valid"], m["invalid"])
        self.assertEqual(M["thr.create.ops_per_s"], 10000.0)
        self.assertEqual(M["lat.create.avg_ms"], 6.0)
        # the tool's measured section, 80 s (cpu-samples.log): nn 5, nm 7, node 400 ticks/s at CLK_TCK 100
        self.assertEqual(m["nnbench"]["create"]["window"][1] - m["nnbench"]["create"]["window"][0], 80.0)
        self.assertAlmostEqual(M["cpu.nn-create.nn_cpu_s"], 4.0, places=6)
        self.assertAlmostEqual(M["cpu.nn-create.nm_cpu_s"], 5.6, places=6)
        self.assertAlmostEqual(M["cpu.nn-create.node_cpu_s"], 320.0, places=6)
        self.assertAlmostEqual(M["cpu.create.nn_cpu_ms_per_kop"], 40.0, places=3)
        # GC record at +10 s (0.5 s) counted; the one 5 s before the phase is not
        self.assertAlmostEqual(M["gc.nn-create.nn_pause_frac"], 0.5 / 80, places=6)
        self.assertAlmostEqual(M["gc.nn-create.nn_stopped_frac"], 0.6 / 80, places=6)
        self.assertEqual(M["alloc.nn-create.nn_MBps"], 0.102)    # 100 KB/s eden growth, no GC in the window
        for op in ("create", "mkdirs", "fileStatus"):
            self.assertIn("thr.%s.ops_per_s" % op, M)

    def test_window_falls_back_to_phase(self):
        rd = S.make_run(self.d, "r1", wl="nnbench")
        p = os.path.join(rd, "nnbench-create.out")
        with open(p) as f:
            t = f.read().replace("Starting 100000 create(s).", "Starting")
        with open(p, "w") as f:
            f.write(t)
        m = O.run_metrics(rd)
        self.assertIsNone(m["nnbench"]["create"]["window"])
        self.assertEqual(m["metrics"]["cpu.nn-create.nn_cpu_s"], 6.0)    # cpu.log phase snapshots
        self.assertNotIn("cpu.create.nn_cpu_ms_per_kop", m["metrics"])

    def test_missing_ops_line_invalid(self):
        rd = S.make_run(self.d, "r1", wl="nnbench")
        open(os.path.join(rd, "nnbench-mkdirs.out"), "w").write("ExitException\n")
        m = O.run_metrics(rd)
        self.assertFalse(m["valid"])
        self.assertNotIn("thr.mkdirs.ops_per_s", m["metrics"])

    def test_dead_daemon_invalid(self):
        m = O.run_metrics(S.make_run(self.d, "r1", wl="nnbench", dead=True))
        self.assertFalse(m["valid"])
        self.assertTrue(any("exited" in x for x in m["invalid"]))


class Alloc(unittest.TestCase):
    def test_gc_between_samples(self):
        # (t, EC, EU, YGC, FGC) KB: eden 1000 KB; GC between t=1 and t=2
        s = [(0.0, 1000.0, 100.0, 0, 0), (1.0, 1000.0, 400.0, 0, 0), (2.0, 1000.0, 50.0, 1, 0)]
        # 300 + (1000 - 400) + 50 = 950 KB over 2 s
        self.assertAlmostEqual(O.alloc_phase(s, 0, 2), 950 * 1024 / 2.0, places=3)

    def test_two_gcs_and_full_gc(self):
        s = [(0.0, 1000.0, 900.0, 0, 0), (1.0, 1000.0, 10.0, 1, 1)]
        self.assertAlmostEqual(O.alloc_phase(s, 0, 1), (100 + 10 + 1000) * 1024, places=3)

    def test_too_few_samples(self):
        self.assertIsNone(O.alloc_phase([(0.0, 1.0, 1.0, 0, 0)], 0, 5))
        self.assertIsNone(O.alloc_phase(None, 0, 5))


class Ledger(Base):
    def test_refusals_guard_evictions_footprint_histogram(self):
        m = O.run_metrics(S.make_run(self.d, "r1", wl="cfail", refuse=2, guard=1, evict=3))
        self.assertEqual(m["refusals"], 3)                      # 2 REFUSE lines + 1 guard
        self.assertEqual(m["evicted_entries"], 12)              # 3 EVICT lines x count=4
        led = m["daemons"]["nm"]["ledger"]
        self.assertEqual(led["refuse_by_site"], {"H-B13.listing@X": 2})
        self.assertEqual(led["ledger_footprint_bytes_max"], 1090)
        self.assertEqual(led["owners_max"], 11)
        self.assertEqual(led["refusals"], 2)                    # last ledger.csv row
        h = m["daemons"]["nm"]["histogram_end"]
        self.assertEqual(h["a18_instances"], 240)
        self.assertEqual(h["a18_bytes"], 8320)
        self.assertEqual(h["live_total_bytes"], 99999999)

    def test_system_gc_count_and_stw(self):
        m = O.run_metrics(S.make_run(self.d, "r1", wl="terasort", sysgc=2))
        self.assertEqual(m["system_gc_collections"], 2)
        self.assertEqual(m["system_gc_stw_ms"], 500.0)
        self.assertEqual(m["daemons"]["nm"]["system_gc"]["collections"], 2)

    def test_base_has_no_ledger_and_is_valid(self):
        m = O.run_metrics(S.make_run(self.d, "r1", wl="cfail", arm="B1"))
        self.assertTrue(m["valid"], m["invalid"])
        self.assertEqual(m["daemons"]["nn"]["ledger"]["status"], "absent")
        self.assertEqual(m["refusals"], 0)

    def test_on_without_ledger_output_invalid(self):
        rd = S.make_run(self.d, "r1", wl="cfail", arm="ON")
        shutil.rmtree(os.path.join(rd, "ledger-nn"))
        self.assertFalse(O.run_metrics(rd)["valid"])


class TeraSort(Base):
    def test_throughput_and_task_percentiles(self):
        m = O.run_metrics(S.make_run(self.d, "r1", wl="terasort"))
        M = m["metrics"]
        self.assertTrue(m["valid"], m["invalid"])
        self.assertEqual(M["thr.teragen.MBps"], 10.0)
        self.assertEqual(M["thr.terasort.MBps"], 10.0)
        self.assertEqual(M["lat.terasort.map_p50_ms"], 3000)
        self.assertEqual(M["lat.terasort.map_p99_ms"], 4000)
        self.assertEqual(M["lat.terasort.shuffle_p50_ms"], 1000)
        self.assertEqual(M["lat.terasort.shuffle_p99_ms"], 1000)
        self.assertNotIn("lat.teragen.shuffle_p50_ms", M)
        self.assertEqual(m["jobs"]["TeraSort"], {"status": "SUCCEEDED", "maps": 4, "reduces": 2})

    def test_failed_job_invalid(self):
        rd = S.make_run(self.d, "r1", wl="terasort")
        open(os.path.join(rd, "terasort.out"), "w").write("Job job_1_0002 failed with state FAILED\n")
        m = O.run_metrics(rd)
        self.assertFalse(m["valid"])
        self.assertNotIn("thr.terasort.MBps", m["metrics"])


class CFail(Base):
    def test_exit_handling_and_lifetime(self):
        m = O.run_metrics(S.make_run(self.d, "r1", wl="cfail"))
        M = m["metrics"]
        self.assertTrue(m["valid"], m["invalid"])
        self.assertEqual(m["cfail"]["exited_failure"], 2)
        self.assertEqual(m["cfail"]["exit_handling_ms"], [8.0, 16.0])
        self.assertEqual(M["lat.cfail.exit_handling_p50_ms"], 16.0)
        self.assertEqual(M["lat.cfail.lifetime_p50_ms"], 508.0)
        self.assertEqual(M["thr.cfail.containers_per_s"], 0.2)

    def test_wrong_failure_count_invalid(self):
        rd = S.make_run(self.d, "r1", wl="cfail")
        p = os.path.join(rd, "logs", "hadoop-u-nodemanager-h.log")
        t = open(p).read().replace("EXITED_WITH_SUCCESS", "EXITED_WITH_FAILURE")
        open(p, "w").write(t)
        self.assertFalse(O.run_metrics(rd)["valid"])


class Budget(Base):
    def test_rule_and_f2_value_for_nm_2g(self):
        for i, (nn, nm) in enumerate(((50000000, 47000000), (53000000, 47900000), (52000000, 47800000)), 1):
            S.make_warmup(self.d, "wu-2g-%d" % i, "2g", nn, nm)
        S.make_warmup(self.d, "wu-default-1", "default", 60000000, 55000000, 21473787904, 21473787904, 32210157568)
        out = os.path.join(self.d, "b.json")
        sys.argv = ["overhead.py"]
        O.cmd_budget(type("A", (), {"runs": sorted(os.path.join(self.d, x) for x in os.listdir(self.d)),
                                    "f2_budget": F2_BUDGET, "out": out}))
        b = json.load(open(out))["daemons"]
        self.assertEqual(b["nn@2g"]["L_base"], 53000000)
        self.assertEqual(b["nn@2g"]["B"], int(0.85 * 1431830528 - 53000000))
        self.assertEqual(b["nm@2g"]["B_rule"], int(0.85 * 1431830528 - 47900000))
        self.assertEqual(b["nm@2g"]["B"], 1178556620)           # frozen F2 B
        self.assertTrue(b["nm@2g"]["F2_H_equal"])
        self.assertEqual(b["nn@default"]["B"], int(0.85 * 21473787904 - 60000000))
        self.assertEqual(b["nn@default"]["xmx"], [32210157568])

    def test_h_disagreement_not_measured(self):
        S.make_warmup(self.d, "wu-default-1", "default", 1, 1, 100, 100)
        S.make_warmup(self.d, "wu-default-2", "default", 1, 1, 101, 100)
        out = os.path.join(self.d, "b.json")
        O.cmd_budget(type("A", (), {"runs": [os.path.join(self.d, "wu-default-1"), os.path.join(self.d, "wu-default-2")],
                                    "f2_budget": None, "out": out}))
        b = json.load(open(out))["daemons"]
        self.assertIsNone(b["nn@default"]["B"])
        self.assertFalse(b["nn@default"]["H_agree"])
        self.assertEqual(b["nm@default"]["B"], int(0.85 * 100 - 1))


class EndToEnd(Base):
    def test_report_from_run_dirs(self):
        runs = []
        for r in range(1, 6):
            for arm, ops in (("B1", 10000.0), ("B2", 10100.0), ("OFF", 10000.0), ("ON", 9800.0)):
                runs.append(S.make_run(self.d, "oh-nnbench-default-r%02d-%s" % (r, arm), arm=arm, rnd=r, ops_per_s=ops))
        rep = O.build_report(O.load_metrics(runs))
        c = rep["cells"]["nnbench:default"]
        self.assertEqual(c["n_rounds"], 5)
        self.assertAlmostEqual(c["metrics"]["thr.create.ops_per_s"]["ON"]["mean"], 9800 / 10050.0 - 1, places=6)
        self.assertTrue(c["thresholds_ON"]["throughput"]["thr.create.ops_per_s"]["met"])

    def test_cli_and_frozen_hash_refusal(self):
        rd = S.make_run(self.d, "r1", wl="cfail")
        py = os.path.join(os.path.dirname(HERE), "overhead.py")
        p = subprocess.run([sys.executable, "-I", py, "run", rd], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(json.loads(p.stdout)["valid"])
        an = os.path.join(self.d, "an")
        os.makedirs(an)
        src = os.path.join(HERE, "..", "..", "..", "analysis")
        for f in O.FROZEN:
            shutil.copy(os.path.join(src, f), an)
        with open(os.path.join(an, "held.py"), "a") as f:
            f.write("\n# changed\n")
        env = dict(os.environ, A18_ANALYSIS=an)
        p = subprocess.run([sys.executable, "-I", py, "run", rd], capture_output=True, text=True, env=env)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("frozen sha256", p.stderr)


if __name__ == "__main__":
    unittest.main()


class AvroJhist(Base):
    def test_binary_jhist_decodes(self):
        p = os.path.join(self.d, "job.jhist")
        S.jhist_binary(p, "TeraSort", [(1000, 2000), (1000, 4000), (1500, 1600)], [(2000, 2500, 9000), (2000, 3000, 9100)])
        j = O.jhist(p)
        self.assertEqual(j["name"], "TeraSort")
        self.assertEqual(j["status"], "SUCCEEDED")
        self.assertEqual(sorted(j["maps"]), [100, 1000, 3000])
        self.assertEqual([r["shuffle"] for r in j["reduces"]], [500, 1000])
        self.assertEqual([r["total"] for r in j["reduces"]], [7000, 7100])

    def test_truncated_binary_stops_cleanly(self):
        p = os.path.join(self.d, "job.jhist")
        S.jhist_binary(p, "TeraGen", [(0, 10), (0, 20)], [])
        with open(p, "rb") as f:
            data = f.read()
        with open(p, "wb") as f:
            f.write(data[:-12])
        j = O.jhist(p)
        self.assertEqual(j["name"], "TeraGen")
        self.assertIsNone(j["status"])
        self.assertLessEqual(len(j["maps"]), 2)
