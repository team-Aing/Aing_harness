"""Compare analyzer output with hand labels on pinned local clones."""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from aing_analyzer.analyze import analyze
from aing_analyzer.git_source import load_snapshot
from aing_analyzer.rules import SIGNALS, STACKS, TOOLS

Label = tuple[str, str, str]  # repository, unit path, finding
LABELS_DIR = Path(__file__).parent / "labels"


@dataclass(frozen=True)
class Score:
    tp: int
    fp: int
    fn: int
    precision: float | None
    recall: float | None


def score(expected: set[Label], predicted: set[Label]) -> Score:
    tp = len(expected & predicted)
    return Score(
        tp=tp,
        fp=len(predicted - expected),
        fn=len(expected - predicted),
        precision=tp / len(predicted) if predicted else None,
        recall=tp / len(expected) if expected else None,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos-dir", type=Path, required=True)
    args = parser.parse_args()

    expected: set[Label] = set()
    predicted: set[Label] = set()
    for file in sorted(LABELS_DIR.glob("*.json")):
        data = json.loads(file.read_text(encoding="utf-8"))
        repo = data["repo"]
        labels = {(repo, unit, name) for unit, names in data["units"].items() for name in names}
        if unknown := {name for *_, name in labels} - STACKS - TOOLS - SIGNALS:
            raise SystemExit(f"{file.name}: unknown findings {sorted(unknown)}")

        analysis = analyze(load_snapshot(args.repos_dir / file.stem, data["commit"]))
        found = {
            (repo, unit.path, name)
            for unit in analysis.units
            for name in unit.stacks + unit.tools + unit.signals
        }
        print(f"{repo}: {score(labels, found)}")
        for warning in analysis.warnings:
            print(f"  warning: {warning}")
        expected |= labels
        predicted |= found

    print(f"\nTotal: {score(expected, predicted)}")
    for title, items in (
        ("False positives", predicted - expected),
        ("Missed", expected - predicted),
    ):
        print(f"\n{title}:")
        for repo, unit, name in sorted(items):
            print(f"  {repo} {unit} {name}")


if __name__ == "__main__":
    main()
