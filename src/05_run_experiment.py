"""Run phased experiments (plan v2); default call cap prevents an unbounded subscription run.

Order: preflight -> canary -> pilot -> (user fills pilot_review.csv) -> freeze ->
evaluation -> lock-predictions -> memory (run id <evaluation-run>-memory).
"""
import argparse
import json
import sys

from my_analysis.experiment import canary, execute, freeze, lock_predictions, preflight
from my_analysis.storage import ROOT, read_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["preflight", "canary", "pilot", "freeze", "evaluation", "lock-predictions", "memory", "status"])
    parser.add_argument("--run-id", default="pilot-v2")
    parser.add_argument("--pilot-run", default="pilot-v2")
    parser.add_argument("--max-calls", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--n-pitches", type=int, help="lock-predictions only: lock the first N evaluation pitches in the fixed random order (>= 150); default all")
    parser.add_argument("--confirm-no-extra-usage", action="store_true", help="Only use after personally verifying account extra usage is disabled")
    args = parser.parse_args()
    if args.max_calls < 1:
        parser.error("max-calls must be positive")
    try:
        if args.phase == "preflight":
            result = preflight(ROOT, args.confirm_no_extra_usage)
        elif args.phase == "canary":
            result = canary(ROOT)
        elif args.phase == "freeze":
            result = freeze(ROOT, args.pilot_run)
        elif args.phase == "lock-predictions":
            result = lock_predictions(ROOT, args.run_id, args.n_pitches)
        elif args.phase == "status":
            path = ROOT / f"data/derived/runs/{args.run_id}/status.json"
            result = read_json(path) if path.exists() else {"status": "not_started", "run_id": args.run_id}
        else:
            result = execute(ROOT, args.phase, args.run_id, args.max_calls, args.dry_run)
        print(json.dumps(result, indent=2))
    except (ValueError, RuntimeError, FileNotFoundError) as error:
        print(f"STOP: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
