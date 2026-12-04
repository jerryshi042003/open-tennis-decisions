"""Count continuations after a run of alternating crosscourt groundstrokes.

A sample is a window, not a point. Windows can overlap. An interrupted rally
never borrows shots from another point. Film is tracked separately from labels.
"""
import csv
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "docs/data"
PATTERNS = {1: "one-cross", 2: "two-cross", 3: "three-cross"}


def build(path):
    points = defaultdict(dict)
    with gzip.open(path, "rt") as stream:
        for row in csv.DictReader(stream):
            shots = points[row["match"], row["point"]]
            index = int(row["shot"])
            if index in shots:
                raise ValueError("Duplicate shot in source")
            shots[index] = row

    result = {}
    for count, name in PATTERNS.items():
        directions = Counter()
        eligible_matches = set()
        matches_with_line = set()
        examples = []
        for (match, point), shots in points.items():
            for end, final in shots.items():
                start = end - 2 * count
                prior = [shots.get(i) for i in range(start, end)]
                if final["stroke"] != "Groundstroke":
                    continue
                if not all(r and r["stroke"] == "Groundstroke" and r["direction"] == "Crosscourt"
                           and (r["hitter"] == final["hitter"]) == (j % 2 == 0)
                           for j, r in enumerate(prior)):
                    continue
                eligible_matches.add(match)
                directions[final["direction"]] += 1
                if final["direction"] == "Down the line":
                    if match not in matches_with_line and len(examples) < 8:
                        examples.append(dict(match=match, point=int(point), start=start,
                                             end=end, hitter=final["hitter"]))
                    matches_with_line.add(match)
        result[name] = dict(directions=dict(directions), total=directions.total(),
                            matches=len(eligible_matches), lineMatches=len(matches_with_line),
                            examples=examples)
    return result


if __name__ == "__main__":
    result = build(DATA / "position-book.csv.gz")
    (DATA / "pattern-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    for name, row in result.items():
        print(name, row["total"], row["directions"], row["lineMatches"])
