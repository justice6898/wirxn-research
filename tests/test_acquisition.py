import csv
import json
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from acquisition import run
from acquisition.plan import capture_argv, plan


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)/"run"

    def execute(self, role=None, fault=None, ready=2000, durations=(25,25,25)):
        commands, children = [], []

        def launch(name, cwd, interval):
            argv = [sys.executable, "-I", "-B", str(run.WORKER), name, str(interval)]
            if role == name:
                argv.extend(["--simulate", fault])
            commands.append(argv)
            child = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL, start_new_session=True)
            children.append(child)
            return child

        with patch.object(run, "spawn", side_effect=launch):
            result = run.supervise(self.out, "synthetic", durations, 10, ready)
        self.assertTrue(all(child.poll() is not None for child in children))
        self.assertTrue(all(c[:4] == [sys.executable,"-I","-B",str(run.WORKER)] for c in commands))
        self.assertTrue(result["cleanup_complete"])
        self.assertEqual(result, json.loads((self.out/"manifest.json").read_text()))
        return result

    def test_process_run_and_schedule(self):
        r = run.supervise(self.out, "synthetic", [40, 25, 35], 10)
        self.assertEqual(r["status"], "PASS", r["errors"])
        self.assertTrue(r["capture_valid"] and r["cleanup_complete"])
        self.assertEqual(len(r["outputs"]), 1)
        self.assertGreater(r["outputs"][0]["bytes"], 10000)
        self.assertTrue(all(c["acknowledged"] and c["exit_code"] == 0 for c in r["children"].values()))
        self.assertGreater(r["ready_elapsed_ns"], 0)
        with (self.out/"events.tsv").open() as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        self.assertEqual([x["event"] for x in rows], ["baseline_start","cue_scheduled","clear_scheduled","end_scheduled"])
        for row, event, planned in zip(rows,r["events"], [0,40,65,100]):
            self.assertEqual(int(row["epoch_ns"]),event["epoch_ns"])
            self.assertEqual(event["actual_offset_ns"]-event["lateness_ns"],planned*1_000_000)
            self.assertGreaterEqual(event["lateness_ns"],0)
        self.assertGreaterEqual(int((self.out/"probe.stopped").read_text()),1)

    def test_readiness_timeout(self):
        r = self.execute("logger", "no-ready", ready=350)
        self.assertEqual(r["status"],"FAIL")
        self.assertFalse(r["events"])
        self.assertTrue(any("readiness" in e for e in r["errors"]))

    def test_workers_exiting_early(self):
        for role in ("logger","probe"):
            with self.subTest(role=role):
                self.out = Path(self.temp.name)/role
                r = self.execute(role,"exit")
                self.assertEqual(r["status"],"FAIL")
                self.assertEqual(r["children"][role]["exit_code"],7)

    def test_logger_failure_during_schedule_leaves_partial_receipt(self):
        r = self.execute("logger","partial",durations=(1000,50,50))
        self.assertEqual(r["status"],"FAIL")
        self.assertEqual(r["children"]["logger"]["exit_code"],9)
        self.assertTrue(0 < len(r["events"]) < 4)
        self.assertFalse(r["capture_valid"])
        self.assertEqual(len(r["outputs"]),1)

    def test_missing_tiny_and_multiple_outputs(self):
        for fault, count in (("missing",0),("tiny",1),("multiple",2)):
            with self.subTest(fault=fault):
                self.out = Path(self.temp.name)/fault
                r = self.execute("logger",fault)
                self.assertEqual(len(r["outputs"]),count)
                self.assertFalse(r["capture_valid"])
                self.assertEqual(r["status"],"FAIL")

    def test_failure_between_starts_reaps_probe(self):
        start = run.spawn
        children = []
        def injected(role, cwd, interval):
            if role == "logger":
                raise OSError("injected second start failure")
            children.append(start(role,cwd,interval))
            return children[-1]
        with patch.object(run,"spawn",side_effect=injected):
            r = run.supervise(self.out,"synthetic",[10,10,10],10)
        self.assertEqual(r["status"],"FAIL")
        self.assertIsNotNone(children[0].poll())
        self.assertTrue(r["cleanup_complete"])

    def test_ignored_stop_escalates_and_fails(self):
        r = self.execute("probe","ignore")
        self.assertEqual(r["status"],"FAIL")
        self.assertEqual(r["children"]["probe"]["stop"],"SIGKILL")
        self.assertEqual(r["children"]["probe"]["exit_code"],-signal.SIGKILL)

    def test_supervisor_interrupts(self):
        for sig in (signal.SIGTERM,signal.SIGINT):
            with self.subTest(sig=sig):
                out = Path(self.temp.name)/sig.name
                cmd = [sys.executable,"-B","-m","acquisition.run","--output-dir",str(out),
                       "--run-id","interrupted","--durations-ms","3000","20","20"]
                with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                      start_new_session=True) as proc:
                    deadline = time.monotonic()+4
                    while not (out/"events.tsv").is_file() and time.monotonic()<deadline:
                        time.sleep(.01)
                    self.assertTrue((out/"events.tsv").is_file())
                    proc.send_signal(sig)
                    proc.communicate(timeout=5)
                    self.assertEqual(proc.returncode,1)
                receipt = json.loads((out/"manifest.json").read_text())
                self.assertTrue(receipt["cleanup_complete"])
                self.assertEqual(receipt["status"],"FAIL")
                self.assertTrue(any(sig.name in e for e in receipt["errors"]))

    def test_output_and_argument_guards(self):
        self.out.mkdir()
        keep = self.out/"preserve"
        keep.write_text("original")
        with self.assertRaises(FileExistsError):
            run.supervise(self.out,"valid",[10,10,10],10)
        self.assertEqual(keep.read_text(),"original")
        (self.out/"link.synthetic").symlink_to(keep)
        with self.assertRaises(ValueError):
            run.inspect_outputs(self.out,{"preserve"})
        alias = Path(self.temp.name)/"alias"
        alias.symlink_to(self.out, target_is_directory=True)
        with self.assertRaises(OSError):
            run.inspect_outputs(alias,set())
        for name,durations,interval in [("../bad",[2,3,4],1),("valid",[2,3,60000],1),("valid",[2,3,4],0)]:
            with self.assertRaises(ValueError):
                run.supervise(self.out/"untouched",name,durations,interval)
        self.assertFalse((self.out/"untouched").exists())

    def test_historical_arguments_and_no_live_mode(self):
        args = capture_argv("example0","192.0.2.1",3,200)
        self.assertEqual(args["logger"],["PicoScenes","-d debug -i 3 --mode logger"])
        self.assertEqual(args["probe"],["ping","-I","example0","-i","0.2","192.0.2.1"])
        self.assertEqual(plan("test","dry",[1,1,1],200)["logger_arguments"],
                         ["-d debug -i <receiver> --mode logger"])
        for interface,target,receiver in [("-x","192.0.2.1",1),("eth","bad;command",1),("eth","192.0.2.1",0)]:
            with self.assertRaises(ValueError):
                capture_argv(interface,target,receiver,200)
        proc = subprocess.run([sys.executable,"-B","-m","acquisition.run","--output-dir",str(self.out),
                               "--run-id","test","--lab","--execute"],capture_output=True)
        self.assertEqual(proc.returncode,2)
        self.assertFalse(self.out.exists())
