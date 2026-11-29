"""Reset the database and seed the demo school.

    uv run python scripts/seed_demo.py           # school, Class 8B (40 students + parents), chapter
    uv run python scripts/seed_demo.py --full    # + yesterday's published lecture, quiz history, 8A/8C trends
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import seed  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="also add history so the dashboards look real")
    args = ap.parse_args()
    print(json.dumps(seed.reset(full=args.full), indent=2))


if __name__ == "__main__":
    main()
