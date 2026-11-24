"""Blind memory probe only, using the frozen code unchanged.

Usage: uv run python tools/memory_blind_only.py --run-id eval-v2-memory --max-calls 50

Why this file exists (2026-11-24): in src/my_analysis/experiment.py the memory phase
sends, for each pitch, the blind probe and then, where allowed, the named probe
(company name). The professor has not yet confirmed that company names may be sent.
Changing src/ would change the frozen protocol hash, so this launcher lives outside
src/ (not hashed) and only marks every named probe as pending. All gates stay:
freeze check, subscription check, predictions lock, isolation, call logging.

The blind calls are identical to those of the official `memory` phase (same call id,
prompt and schema), so a later `src/05_run_experiment.py memory` run reuses them and
adds only the named probes. Result tables are still produced by src/07_analyze.py.
"""
import argparse
import json
import sys

import pandas as pd

from my_analysis import experiment
from my_analysis.storage import ROOT

PENDING = "skip_pending_professor"


def blind_only(root, selection):
    return pd.Series([PENDING] * len(selection), index=selection.index)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--max-calls", type=int, default=50)
    args = parser.parse_args()
    if not args.run_id.endswith("-memory") or args.max_calls < 1:
        parser.error("run-id must end with -memory and max-calls must be positive")
    experiment.named_probe_plan = blind_only
    try:
        result = experiment.execute(ROOT, "memory", args.run_id, args.max_calls, dry_run=False)
    except (ValueError, RuntimeError, OSError) as error:
        print(f"STOP: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
