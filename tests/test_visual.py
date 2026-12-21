"""Visual regression: the Demo gallery is compared with stored reference images.

The images are reduced before the comparison, so a change of a few pixels in
antialiasing passes while a moved panel, a lost layer or a new color fails.
Set ``GPMPLOT_UPDATE_BASELINES=1`` to write new references after an intended
visual change, then check them by eye before committing them.

The layout is placed from measured text sizes, and those change between
Matplotlib releases, so the references hold only for the Matplotlib version
written in ``baseline/matplotlib_version.txt``. Other versions skip this test;
the ``visual`` job of the continuous integration installs that version.
"""

import os
import tempfile
import unittest
from pathlib import Path

import matplotlib
from matplotlib.testing.compare import compare_images
from PIL import Image

from demo_cases import demo_gallery

BASELINE = Path(__file__).resolve().parent / "baseline"
VERSION_FILE = BASELINE / "matplotlib_version.txt"
UPDATE = os.environ.get("GPMPLOT_UPDATE_BASELINES") == "1"
#: Gallery image to reference file name.
IMAGES = {
    "profiles/demo/Demo_Demo_layout.png": "dtpm_demo.png",
    "profiles/exploratory/Demo_exploratory.png": "dtpm_exploratory.png",
    "profiles/grayscale/Demo_grayscale.png": "dtpm_grayscale.png",
    "profiles/high_contrast/Demo_high_contrast.png": "dtpm_high_contrast.png",
    "profiles/journal/Demo_journal.png": "dtpm_journal.png",
    "trpm/demo/Demo_TRPM_demo.png": "trpm_demo.png",
    "cmfm/demo/Demo_CMFM_demo.png": "cmfm_demo.png",
    "layers/DTPM.png": "dtpm_layers.png",
}
#: Width in pixels of the reduced images.
WIDTH = 480
#: Largest root-mean-square difference allowed, in 0-255 gray levels.
TOLERANCE = 2.0


def reduced(source: Path, target: Path) -> None:
    """Write ``source`` reduced to ``WIDTH`` pixels, on white and without alpha."""
    with Image.open(source) as image:
        rgba = image.convert("RGBA")
        flat = Image.new("RGB", rgba.size, "white")
        flat.paste(rgba, mask=rgba.split()[3])
        height = round(flat.height * WIDTH / flat.width)
        flat.resize((WIDTH, height), Image.Resampling.LANCZOS).save(target, optimize=True)


def reference_version() -> str:
    """Return the Matplotlib version that drew the reference images."""
    return VERSION_FILE.read_text(encoding="utf-8").strip()


class VisualRegression(unittest.TestCase):
    @unittest.skipUnless(UPDATE or matplotlib.__version__ == reference_version(),
                         f"references are drawn with Matplotlib {reference_version()}")
    def test_demo_gallery_matches_the_reference_images(self):
        gallery = demo_gallery()
        if UPDATE:
            BASELINE.mkdir(exist_ok=True)
            VERSION_FILE.write_text(matplotlib.__version__ + "\n", encoding="utf-8")
        # GPMPLOT_VISUAL_OUTPUT keeps the reduced images and the differences of failures.
        kept = os.environ.get("GPMPLOT_VISUAL_OUTPUT")
        with tempfile.TemporaryDirectory() as scratch:
            tmp = Path(kept or scratch)
            tmp.mkdir(parents=True, exist_ok=True)
            for source, name in IMAGES.items():
                with self.subTest(image=name):
                    expected = BASELINE / name
                    if UPDATE:
                        reduced(gallery / source, expected)
                        continue
                    actual = tmp / name
                    reduced(gallery / source, actual)
                    failure = compare_images(str(expected), str(actual), TOLERANCE)
                    self.assertIsNone(failure, failure)


if __name__ == "__main__":
    unittest.main()
