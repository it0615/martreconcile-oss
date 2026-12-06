"""Check that problem statements and expected mart rows can be traced."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\[[^\]\n]+\]\(([^)\n]+)\)")
PHASES = {
    "01": {
        "P01-R01": ("P01-T01", "P01-T02"),
        "P01-R02": ("P01-T01",),
        "P01-R03": ("P01-T01", "P01-T03"),
        "P01-R04": ("P01-T02", "P01-T03"),
        "P01-R05": ("P01-T03",),
    },
    "02": {
        "P02-R01": ("P02-T01",),
        "P02-R02": ("P02-T01", "P02-T02"),
        "P02-R03": ("P02-T01", "P02-T02"),
        "P02-R04": ("P02-T02", "P02-T03"),
        "P02-R05": ("P02-T03",),
        "P02-R06": ("P02-T03",),
        "P02-R07": ("P02-T03",),
    },
    "03": {
        "P03-R01": ("P03-T01",),
        "P03-R02": ("P03-T01",),
        "P03-R03": ("P03-T01", "P03-T02"),
        "P03-R04": ("P03-T02",),
        "P03-R05": ("P03-T03",),
        "P03-R06": ("P03-T03",),
    },
    "04": {
        "P04-R01": ("P04-T01", "P04-T02"),
        "P04-R02": ("P04-T01", "P04-T02"),
        "P04-R03": ("P04-T02",),
        "P04-R04": ("P04-T01", "P04-T02"),
    },
    "05": {
        "P05-R01": ("P05-T01",),
        "P05-R02": ("P05-T01",),
        "P05-R03": ("P05-T01", "P05-T02", "P05-T03"),
        "P05-R04": ("P05-T02", "P05-T03"),
        "P05-R05": ("P05-T01", "P05-T02"),
    },
    "06": {
        "P06-R01": ("P06-T01", "P06-T02"),
        "P06-R02": ("P06-T01", "P06-T03"),
        "P06-R03": ("P06-T02", "P06-T03"),
        "P06-R04": ("P06-T02", "P06-T03"),
        "P06-R05": ("P06-T01", "P06-T02", "P06-T03"),
    },
    "07": {
        "P07-R01": ("P07-T01", "P07-T03"),
        "P07-R02": ("P07-T01", "P07-T02"),
        "P07-R03": ("P07-T01", "P07-T02", "P07-T03"),
        "P07-R04": ("P07-T02", "P07-T03"),
    },
    "08": {
        "P08-R01": ("P08-T01", "P08-T03"),
        "P08-R02": ("P08-T01", "P08-T02"),
        "P08-R03": ("P08-T01", "P08-T02"),
        "P08-R04": ("P08-T01", "P08-T02", "P08-T03"),
        "P08-R05": ("P08-T03",),
        "P08-R06": ("P08-T02", "P08-T03"),
    },
    "09": {
        "P09-R01": ("P09-T01", "P09-T03"),
        "P09-R02": ("P09-T01", "P09-T02", "P09-T03"),
        "P09-R03": ("P09-T01", "P09-T03"),
        "P09-R04": ("P09-T02", "P09-T03"),
        "P09-R05": ("P09-T03",),
    },
    "10": {
        "P10-R01": ("P10-T01", "P10-T04"),
        "P10-R02": ("P10-T01", "P10-T02"),
        "P10-R03": ("P10-T02", "P10-T03"),
        "P10-R04": ("P10-T02", "P10-T03", "P10-T04"),
        "P10-R05": ("P10-T03", "P10-T04"),
        "P10-R06": ("P10-T01", "P10-T02", "P10-T04"),
    },
}


class DocumentationTests(unittest.TestCase):
    def test_required_documents_and_local_links(self):
        paths = [
            ROOT / "README.md",
            ROOT / "AGENTS.md",
            ROOT / "docs/ARCHITECTURE.md",
            ROOT / "docs/DEPLOYMENT.md",
            ROOT / "docs/PORTFOLIO.md",
            ROOT / "docs/INTERVIEW.md",
            ROOT / "docs/RELIABILITY.md",
            ROOT / "docs/evaluation/PROTOCOL.md",
            ROOT / "docs/evaluation/RESULTS.md",
            ROOT / "docs/evaluation/RELEASE.md",
            ROOT / "docs/adr/0001-staged-dbt-publish.md",
            ROOT / "docs/adr/0002-independent-oracle.md",
            *(
                ROOT / "docs" / name
                for name in (
                    "SPEC.md",
                    "ROADMAP.md",
                    "PROGRESS.md",
                    "REQUIREMENTS_TRACEABILITY.md",
                )
            ),
            *(ROOT / f"docs/phases/phase-{phase}.md" for phase in PHASES),
        ]
        for page in paths:
            with self.subTest(page=page.name):
                self.assertTrue(page.is_file(), f"Missing {page.name}")
                for link in LINK.findall(page.read_text(encoding="utf-8")):
                    if link.startswith(("https://", "#")):
                        continue
                    target = (page.parent / link.split("#", 1)[0]).resolve()
                    self.assertTrue(target.is_relative_to(ROOT))
                    self.assertTrue(target.exists(), f"{page.name} -> {link}")

    def test_phase_requirements_point_to_documented_checks(self):
        table = ROOT / "docs/REQUIREMENTS_TRACEABILITY.md"
        self.assertTrue(table.is_file(), "Traceability table missing")
        rows = table.read_text(encoding="utf-8").splitlines()
        for phase, mapping in PHASES.items():
            with self.subTest(phase=phase):
                file = ROOT / f"docs/phases/phase-{phase}.md"
                self.assertTrue(file.is_file())
                spec = file.read_text(encoding="utf-8")
                self.assertEqual(
                    set(re.findall(r"^\- \*\*(P\d{2}-R\d+)\*\*", spec, re.MULTILINE)),
                    set(mapping),
                )
                for requirement, checks in mapping.items():
                    [row] = [
                        line for line in rows if line.startswith(f"| {requirement} |")
                    ]
                    self.assertIsNotNone(LINK.search(row))
                    for check in checks:
                        self.assertIn(check, spec)
                        self.assertIn(check, row)

    def test_mart_examples_distinguish_missing_rows_and_value_errors(self):
        spec = ROOT / "docs/SPEC.md"
        self.assertTrue(spec.is_file(), "Product specification missing")
        expected = {
            ("Initial", "2026-12-01"): ("10", "1"),
            ("Late arrival", "2026-12-01"): ("16", "2"),
            ("Late arrival", "2026-12-03"): ("8", "1"),
            ("Correction moves last key", "2026-12-03"): ("absent", "absent"),
            ("Cancellation removes last key", "2026-12-02"): ("absent", "absent"),
        }
        observed = {}
        for line in spec.read_text(encoding="utf-8").splitlines():
            if line.startswith("|"):
                fields = [field.strip() for field in line.strip("|").split("|")]
                if tuple(fields[:2]) in expected:
                    observed[tuple(fields[:2])] = tuple(fields[2:4])
        self.assertEqual(observed, expected)

    def test_input_revision_and_oracle_contract_is_explicit(self):
        spec = (ROOT / "docs/SPEC.md").read_text(encoding="utf-8")
        for field in (
            "schema",
            "batch_id",
            "event_key",
            "revision",
            "operation",
            "event_day",
            "units",
        ):
            self.assertIn(f"`{field}`", spec)
        for state in ("Accepted", "Published", "Verified"):
            self.assertIn(f"| {state} |", spec)
        for category in ("missing", "extra", "different"):
            self.assertIn(f"`{category}`", spec)
        self.assertIn("| X v5 zero-quantity upsert | 2026-12-01 | 0 | 1 |", spec)

    def test_dbt_and_publish_have_separate_transaction_boundaries(self):
        architecture = ROOT / "docs/ARCHITECTURE.md"
        self.assertTrue(architecture.is_file(), "Staging design missing")
        spec = architecture.read_text(encoding="utf-8")
        for rule in (
            "private staging",
            "separate PostgreSQL sessions",
            "REPEATABLE READ",
            "advisory lock",
            "accepted_history",
            "After publication before response",
        ):
            self.assertIn(rule, spec)

    def test_release_score_budget_and_traceability(self):
        self.assertEqual(sum(len(requirements) for requirements in PHASES.values()), 53)
        page = ROOT / "docs/evaluation/RELEASE.md"
        self.assertTrue(page.is_file(), "Release gate evidence missing")
        contents = page.read_text(encoding="utf-8")
        self.assertEqual(
            re.findall(r"^\| (G[1-8]) ", contents, re.MULTILINE),
            [f"G{gate}" for gate in range(1, 9)],
        )
        points = [
            int(value)
            for value in re.findall(
                r"^\| S[1-9] [^|]+ \| (\d+) \|", contents, re.MULTILINE
            )
        ]
        self.assertEqual(points, [20, 15, 15, 15, 10, 10, 5, 5, 5])
