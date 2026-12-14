"""Demo is the canonical, reproducible synthetic software fixture."""

import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from geopropmap import load_config, read_csv, validate
from geopropmap.demo.generate import N_RECORDS, SEED, generate
from geopropmap.query import load_target, query_target
from geopropmap.cli import main


CASE = Path(__file__).resolve().parents[1] / "src" / "geopropmap" / "demo"


class DemoContract(unittest.TestCase):
    def test_cli_demo_command_routes_to_installed_builder(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("geopropmap.demo.figure.build", return_value={"case": "Demo"}) as builder:
                with redirect_stdout(StringIO()) as stdout:
                    self.assertEqual(main(["demo", "--out", directory]), 0)
                builder.assert_called_once_with(Path(directory))
                self.assertIn('"case": "Demo"', stdout.getvalue())

    def test_fixed_seed_regenerates_bundled_data(self):
        self.assertEqual(SEED, 20261208)
        with tempfile.TemporaryDirectory() as directory:
            generated = generate(Path(directory) / "data.csv")
            self.assertEqual(generated.read_bytes(), (CASE / "data.csv").read_bytes())

    def test_demo_covers_validation_and_exact_target(self):
        config = load_config(CASE / "config.yaml")
        rows = read_csv(CASE / "data.csv")
        report = validate(rows, config)
        self.assertEqual(report["n_records"], N_RECORDS)
        self.assertEqual(report["n_above_upper"], 0)
        self.assertEqual({row["scenario"] for row in rows}, {"A", "B", "C"})
        self.assertLess(report["max_normalized_roundtrip_error"], 1e-12)
        result = query_target(rows, config, load_target(CASE / "target.yaml"))
        self.assertEqual(result["n_matches"], 7)


if __name__ == "__main__":
    unittest.main()
