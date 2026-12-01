"""Resample complete contributing matches to measure uncertainty in the selected approach share."""
import argparse
import json
import random
from pathlib import Path

from common import DATA, dump


def percentile(sorted_values, q):
    index = (len(sorted_values) - 1) * q
    lower = int(index)
    return sorted_values[lower] + (index - lower) * (sorted_values[min(lower + 1, len(sorted_values) - 1)] - sorted_values[lower])


def build(folder, draws=5000):
    source = json.loads((folder / "strategy-audit.json").read_text())
    groups = [tuple(v) for _, v in sorted(source["by_match"].items())]
    rng = random.Random(714)
    samples = []
    for _ in range(draws):
        batch = rng.choices(groups, k=len(groups))
        samples.append(sum(x[1] for x in batch) / sum(x[0] for x in batch))
    samples.sort()
    sensitivity = [r for r in source["sensitivity"] if r["short"] == 6.4 and r["deep"] == 9.1425]
    result = dict(matches=len(groups), draws=draws, seed=714,
                  bootstrap_unit="whole contributing match", estimate=sum(v[1] for v in groups) / sum(v[0] for v in groups),
                  percentile_95=[percentile(samples, p) for p in (.025,.975)], center_width_examples=sensitivity)
    dump(folder / "coverage-audit.json", result)
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DATA)
    build(parser.parse_args().data)
