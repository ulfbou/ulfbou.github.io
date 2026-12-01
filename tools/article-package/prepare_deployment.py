#!/usr/bin/env python3
"""Verify an acquired package and stage only its renderer inputs in the workflow checkout."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import consumer


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--site", type=Path, required=True)
    args = parser.parse_args()
    try:
        shutil.rmtree(args.source, ignore_errors=True)
        social = args.site / "assets/social/articles"
        shutil.rmtree(social, ignore_errors=True)
        result = consumer.prepare(args.package, args.source, args.site)
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0
    except (consumer.PackageError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
