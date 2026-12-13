"""Regenerate the deterministic, wholly synthetic Demo fixture."""

import csv
import json
from pathlib import Path

import numpy as np


SEED = 20261208
N_RECORDS = 60
N_MATRICES = 24
COLUMNS = ("record_id", "scenario", "starch", "protein", "fiber", "moisture",
           "temperature", "rpm", "hardness_supplied", "expansion_supplied")


def generate(path: Path | None = None) -> Path:
    """Write independent artificial inputs/responses; no food observations."""
    destination = path or Path(__file__).with_name("data.csv")
    rng = np.random.default_rng(SEED)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        for i in range(N_RECORDS):
            ingredients = rng.dirichlet([2, 2, 2])
            process = rng.uniform([20, 120, 100], [30, 160, 200])
            responses = rng.uniform([10, 1], [45, 3.6])
            writer.writerow([f"DEMO-{i+1:03d}", ("A", "B", "C")[i % 3],
                             *ingredients, *process, *responses])
    return destination


def generate_matrices(path: Path | None = None) -> Path:
    """Write artificial 3x4 joint matrices and two independent responses.

    The first two records share their six summary classes by construction but
    hold different cells. Row and column names are abstract, not chemistry.
    """
    destination = path or Path(__file__).with_name("matrix_data.json")
    rng = np.random.default_rng(SEED)
    first = np.zeros((3, 4))
    first[0] = [.10, .30, .05, .05]
    first[1] = [.15, .05, .20, .10]
    swap = np.zeros((3, 4))
    swap[0, 1:3], swap[1, 1:3] = [-.25, .15], [.25, -.15]
    matrices = [first, first + swap]
    matrices += [rng.dirichlet(np.full(12, .6)).reshape(3, 4) for _ in range(N_MATRICES - 2)]
    records = []
    for i, matrix in enumerate(matrices):
        responses = rng.uniform([10, 1], [45, 3.6])
        records.append({"record_id": f"MATRIX-{i+1:02d}", "scenario": ("A", "B", "C")[i % 3],
                        # Truncation, unlike rounding, cannot push a closed total above one.
                        "matrix": (np.floor(matrix * 1e6 + 1e-6) / 1e6).tolist(),
                        "hardness_supplied": round(float(responses[0]), 6),
                        "expansion_supplied": round(float(responses[1]), 6)})
    destination.write_text(json.dumps(records, indent=1) + "\n", encoding="utf-8", newline="\n")
    return destination


if __name__ == "__main__":
    print(generate())
    print(generate_matrices())
