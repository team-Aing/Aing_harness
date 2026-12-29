import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from .analyze import analyze
from .git_source import GitSourceError, load_snapshot


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="aing-analyze", description="Report the stacks in each directory of a local Git clone."
    )
    parser.add_argument("repo", type=Path, help="path to a local Git clone")
    parser.add_argument("--ref", default="HEAD", help="commit, branch, or tag (default: HEAD)")
    args = parser.parse_args(argv)

    try:
        analysis = analyze(load_snapshot(args.repo, args.ref))
    except GitSourceError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(analysis.to_dict(), ensure_ascii=False, indent=2))
    return 0
