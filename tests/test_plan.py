from contextlib import chdir, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from acquisition.plan import main, plan, validate_capture_receipt, validate_schedule


class OfflinePlanTests(unittest.TestCase):
    def test_cli_only_emits_plan(self):
        with TemporaryDirectory() as tmp, chdir(tmp), \
                patch("subprocess.Popen", side_effect=AssertionError), \
                patch("socket.socket", side_effect=AssertionError), \
                patch("builtins.open", side_effect=AssertionError), \
                patch("io.open", side_effect=AssertionError), \
                patch("sys.argv",["plan","--run-id","synthetic"]), redirect_stdout(StringIO()) as output:
            main()
            result = json.loads(output.getvalue())
            self.assertEqual(result["kind"],"offline_plan")
            self.assertEqual([e["offset_ms"] for e in result["events"]],[0,2000,2500,5500])
            self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_bad_arguments_and_capture_receipt(self):
        for args in [("../bad","ok",[1,1,1],1),("ok","a/b",[1,1,1],1),
                     ("ok","ok",[1,0,2],1),("ok","ok",[1,2,3],0)]:
            with self.assertRaises(ValueError):
                plan(*args)
        events = plan("syn","ok",[1,1,1],1)["events"]
        for index, change in [(2,{"id":"cue_scheduled"}),(1,{"offset_ms":0})]:
            bad = [event.copy() for event in events]
            bad[index].update(change)
            with self.assertRaises(ValueError):
                validate_schedule(bad)
        validate_capture_receipt([10001])
        for sizes in ([],[10000],[20000,21000],[-1]):
            with self.assertRaises(ValueError):
                validate_capture_receipt(sizes)
