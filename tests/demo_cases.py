"""Demo records, and edited copies of them, shared by the tests.

Every test uses the bundled Demo case. When a test needs a situation that Demo
does not contain, it starts from a copy of Demo records and edits that copy.
"""

import atexit
import csv
import shutil
import tempfile
from pathlib import Path

import yaml

import gpmplot
from gpmplot import load_config, read_csv

DEMO = Path(gpmplot.__file__).resolve().parent / "demo"
COLUMNS = ("record_id", "starch", "protein", "fiber", "moisture", "temperature", "rpm",
           "hardness_supplied", "expansion_supplied")
# Four records with round shares and responses on both sides of the test facies
# cuts. DEMO-004 has temperature 170, above its upper bound of 160.
FOUR = (("DEMO-001", "0.60", "0.30", "0.10", "25", "150", "125", "28.25", "2.15"),
        ("DEMO-002", "0.30", "0.50", "0.20", "28", "130", "175", "38", "1.50"),
        ("DEMO-003", "0.15", "0.25", "0.60", "22", "155", "150", "15", "3.00"),
        ("DEMO-004", "0.45", "0.40", "0.15", "25", "170", "125", "25", "2.80"))


def demo_config():
    """Return the Demo configuration."""
    return load_config(DEMO / "config.yaml")


def demo_rows():
    """Return the 60 Demo records."""
    return read_csv(DEMO / "data.csv")


def four_records():
    """Return copies of the first four Demo records with the values in ``FOUR``."""
    return [dict(row, **dict(zip(COLUMNS, values, strict=True)))
            for row, values in zip(demo_rows()[:len(FOUR)], FOUR, strict=True)]


def edited_config(directory, edit):
    """Write a copy of the Demo configuration changed by ``edit`` and load it."""
    data = yaml.safe_load((DEMO / "config.yaml").read_text(encoding="utf-8"))
    edit(data)
    path = Path(directory) / "config.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return load_config(path)


def write_csv(rows, path):
    """Write records to a CSV file and return its path."""
    path = Path(path)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


_GALLERY = None


def demo_gallery():
    """Build the complete Demo gallery once per test process and return its folder.

    Building it takes most of the test time, so every test that reads gallery
    files shares one copy. The folder is removed when the process ends. It is
    drawn with the Matplotlib defaults, so a local matplotlibrc (another font,
    for example) cannot change the images that tests/test_visual.py compares.
    """
    global _GALLERY
    if _GALLERY is None:
        import matplotlib

        from gpmplot.demo.figure import build
        folder = Path(tempfile.mkdtemp(prefix="gpmplot-demo-"))
        atexit.register(shutil.rmtree, folder, True)
        with matplotlib.style.context("default"):
            build(folder)
        _GALLERY = folder
    return _GALLERY
