"""Generate a deterministic artificial density fixture; no source observations."""

import csv
from pathlib import Path

import numpy as np


def main() -> None:
    rng = np.random.default_rng(20261208)
    out = Path(__file__).with_name("synthetic_dense_v02.csv")
    names = ("record_id", "starch", "protein", "fiber", "moisture",
             "temperature", "rpm", "hardness_supplied", "expansion_supplied")
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(names)
        for i in range(60):
            ingredients = rng.dirichlet([2, 2, 2])
            process = rng.uniform([20, 120, 100], [30, 160, 200])
            response = rng.uniform([10, 1], [45, 3.6])
            writer.writerow([f"D{i+1:03d}", *ingredients, *process, *response])


if __name__ == "__main__":
    main()
