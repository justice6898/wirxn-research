import csv
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class EvidenceTests(unittest.TestCase):
    def test_historical_scope_and_coverage(self):
        with (ROOT/"evidence/capture-quality.csv").open() as f:
            rows = list(csv.DictReader(f))
        scope = json.loads((ROOT/"evidence/measurement-scope.json").read_text())
        self.assertEqual(sum(int(r["decoded"]) for r in rows),scope["december_decoded"])
        self.assertEqual(sum(int(r["selected"]) for r in rows),scope["december_selected"])
        for r in rows:
            self.assertEqual(int(r["selected"])+int(r["excluded"]),int(r["decoded"]))
            self.assertEqual(int(r["selected_gi400"])+int(r["selected_gi800"]),int(r["selected"]))
            self.assertGreater(float(r["max_selected_gap_s"]),float(r["max_decoded_gap_s"]))
        self.assertEqual(scope["historical_decoded"]+scope["december_decoded"],25209)
        with (ROOT/"evidence/motion-calibration.csv").open() as f:
            segments = list(csv.DictReader(f))
        self.assertEqual(len(segments),17)
        self.assertTrue(all(0<int(r["supported_activity_seconds"])<=int(r["eligible_seconds"]) for r in segments))
        self.assertLess(sum(int(r["supported_activity_seconds"]) for r in segments),scope["motion_supported_seconds"])

    def test_document_links_and_figures(self):
        for path in [ROOT/"README.md",*(ROOT/"docs").glob("*.md"),ROOT/"evidence/README.md"]:
            for link in re.findall(r'\[[^]\n]*\]\(([^)\n]+)\)',path.read_text()):
                if link.startswith(("https://","#")):
                    continue
                with self.subTest(document=path.name,link=link):
                    target = (path.parent/link).resolve()
                    self.assertTrue(target.is_relative_to(ROOT) and target.is_file())
        readme = (ROOT/"README.md").read_text()
        for png in ("figures/motion-calibration.png","figures/capture-quality.png"):
            self.assertIn("("+png+")",readme)
            self.assertTrue((ROOT/png).read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
