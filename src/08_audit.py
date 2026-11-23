"""Independent reconstruction of the v2 headline from the original call records.

Usage: uv run python src/08_audit.py --run-id RUN   (omit --run-id for pending)
Writes results/audit.json. Imports no project helper on purpose: it reads
private.csv and calls.jsonl itself, rebuilds every per-pitch panel forecast
(five personas, five plain calls, their mean and vote fraction), and checks the
predictions, accuracy denominators and paired differences written by
src/07_analyze.py. Primary: majority of five forced decisions (persona_vote vs
plain_vote); also mean p_deal per panel. It does not certify AUC, Brier, calibration, baselines or
bootstrap intervals. It is an AI-side check, not the user's recomputation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from numbers import Real
from pathlib import Path

import pandas as pd

ROLES = ("visionary", "value", "consumer", "skeptic", "impact")
PLAIN_REPEATS = 5


def audit(root, run_id=None):
    root = Path(root)
    destination = root / "results/audit.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    report = dict(status="pending", reason="no_run_selected", run_id=run_id,
                  checked=["per-pitch panel forecasts", "accuracy and denominators per predictor",
                           "paired accuracy differences and discordant counts"],
                  not_checked=["AUC", "Brier", "calibration", "baselines", "bootstrap intervals"],
                  discrepancies=[])

    def finish():
        destination.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        return report

    finish()  # Replace stale audit claims even if validation later fails.
    if run_id is None:
        return report
    try:
        if not run_id or Path(run_id).name != run_id or run_id in (".", ".."):
            raise ValueError("invalid run-id")
        base = (root / "data/derived/runs").resolve()
        calls_path = (base / run_id / "calls.jsonl").resolve()
        if not calls_path.is_relative_to(base):
            raise ValueError("invalid run path")
        lock_path = base / run_id / "predictions_lock.json"
        if not lock_path.is_file():
            report["reason"] = "predictions_not_locked"
            return finish()
        locked = set(json.loads(lock_path.read_text())["pitch_ids"])
        private_path = root / "data/derived/private.csv"
        directory = root / "results/analysis"
        paths = [calls_path, private_path, directory / "analysis_status.json",
                 directory / "metrics.csv", directory / "paired_comparisons.csv", directory / "predictions.csv"]
        if not all(p.is_file() for p in paths):
            report["reason"] = "inputs_or_analysis_pending"
            return finish()
        status = json.loads((directory / "analysis_status.json").read_text())
        if status.get("status") not in {"complete", "partial"}:
            report["reason"] = "analysis_pending"
            return finish()
        if status.get("run_id") != run_id:
            raise ValueError("analysis belongs to a different run")
        for name, path in (("private_sha256", private_path), ("calls_sha256", calls_path)):
            if status.get("sources", {}).get(name) != hashlib.sha256(path.read_bytes()).hexdigest():
                raise ValueError(f"source fingerprint mismatch: {name}")
        private = pd.read_csv(private_path, dtype={"pitch_id": str, "company_group": str})
        if private.pitch_id.duplicated().any() or private.pitch_id.isna().any():
            raise ValueError("invalid private pitch IDs")
        if private.company_group.isna().any() or (private.groupby("company_group")["split"].nunique() > 1).any():
            raise ValueError("invalid or cross-split company groups")
        if not private.got_deal.isin([0, 1]).all():
            raise ValueError("invalid binary outcomes")
        evaluation = private.loc[(private["split"] == "evaluation") & private.pitch_id.isin(locked)].set_index("pitch_id")
        if len(evaluation) != len(locked):
            raise ValueError("lock lists pitches outside the evaluation split")

        successes, seen = {}, set()
        for line in calls_path.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            signature = json.dumps(row, sort_keys=True, allow_nan=False)
            if signature in seen:
                continue
            seen.add(signature)
            if row.get("pitch_id") not in set(private.pitch_id):
                raise ValueError("unknown call pitch ID")
            if row.get("stage") != "initial" or row.get("status") == "error":
                continue
            if row.get("status") != "ok":
                raise ValueError("invalid call status")
            key = (row["pitch_id"], row["role"], row.get("repeat", 0))
            if row["role"] not in (*ROLES, "generic"):
                raise ValueError("unknown role")
            p = row.get("response", {}).get("p_deal")
            choice = row.get("response", {}).get("decision")
            if (not isinstance(p, Real) or isinstance(p, bool) or not math.isfinite(p)
                    or not 0 <= p <= 1 or row["response"].get("pitch_id") != row["pitch_id"]
                    or choice not in ("deal", "no_deal")):
                raise ValueError("invalid successful prediction")
            value = (p, 1.0 if choice == "deal" else 0.0)
            if key in successes and successes[key] != value:
                raise ValueError("conflicting successful retries")
            successes[key] = value

        rebuilt = {}
        for pitch in evaluation.index:
            persona = [successes.get((pitch, r, 0)) for r in ROLES]
            plain = [successes.get((pitch, "generic", k)) for k in range(PLAIN_REPEATS)]
            names = [f"persona_{r}" for r in ROLES] + [f"plain_{k + 1}" for k in range(PLAIN_REPEATS)]
            values = {}
            for name, answer in zip(names, persona + plain):
                values[name] = None if answer is None else answer[0]
                values[f"{name}_dec"] = None if answer is None else answer[1]
            for name, five in (("persona", persona), ("plain", plain)):
                done = None not in five
                values[f"{name}_mean"] = sum(a[0] for a in five) / 5 if done else None
                values[f"{name}_vote"] = sum(a[1] for a in five) / 5 if done else None
            rebuilt[pitch] = values
        predictors = list(next(iter(rebuilt.values())).keys()) if rebuilt else []

        def check(label, observed, expected):
            missing = pd.isna(observed)
            valid = missing if expected is None else (not missing and math.isclose(
                float(observed), float(expected), abs_tol=1e-12, rel_tol=1e-10))
            if not valid:
                report["discrepancies"].append(label)

        saved = pd.read_csv(directory / "predictions.csv", dtype={"pitch_id": str, "company_group": str})
        if saved.pitch_id.duplicated().any() or set(saved.pitch_id) != set(evaluation.index):
            raise ValueError("prediction pitch IDs differ from evaluation")
        saved = saved.set_index("pitch_id")
        for pitch, values in rebuilt.items():
            check(f"label:{pitch}", saved.loc[pitch, "got_deal"], evaluation.loc[pitch, "got_deal"])
            for predictor, value in values.items():
                check(f"prediction:{pitch}:{predictor}", saved.loc[pitch, predictor], value)

        def correct(pitch, predictor):
            return (rebuilt[pitch][predictor] >= .5) == evaluation.loc[pitch, "got_deal"]

        metrics = pd.read_csv(directory / "metrics.csv")
        for predictor in predictors:
            selected = metrics.loc[metrics.predictor == predictor]
            if len(selected) != 1:
                raise ValueError(f"missing/duplicate metric: {predictor}")
            ids = [p for p in evaluation.index if rebuilt[p][predictor] is not None]
            hits = sum(correct(p, predictor) for p in ids)
            for key, expected in dict(n=len(ids), n_total=len(evaluation), n_missing=len(evaluation) - len(ids),
                                      accuracy=hits / len(ids) if ids else None).items():
                check(f"metric:{predictor}:{key}", selected.iloc[0][key], expected)

        pairs = pd.read_csv(directory / "paired_comparisons.csv")
        comparisons = [("persona_vote", "plain_vote"), ("persona_mean", "plain_mean")]
        for a, b in comparisons:
            selected = pairs.loc[(pairs.candidate == a) & (pairs.reference == b)]
            if len(selected) != 1:
                raise ValueError("missing/duplicate paired comparison")
            ids = [p for p in evaluation.index if rebuilt[p][a] is not None and rebuilt[p][b] is not None]
            wins = sum(correct(p, a) and not correct(p, b) for p in ids)
            losses = sum(correct(p, b) and not correct(p, a) for p in ids)
            for key, expected in dict(n=len(ids), n_missing=len(evaluation) - len(ids),
                                      n_clusters=len({evaluation.loc[p, "company_group"] for p in ids}),
                                      accuracy_difference=(wins - losses) / len(ids) if ids else None,
                                      candidate_only_correct=wins, reference_only_correct=losses).items():
                check(f"pair:{a}:{b}:{key}", selected.iloc[0][key], expected)
        primary = pairs.loc[(pairs.candidate == "persona_vote") & (pairs.reference == "plain_vote")]
        if len(primary) != 1 or not bool(primary.iloc[0]["primary"]) or int(pairs["primary"].sum()) != 1:
            report["discrepancies"].append("primary comparison is not persona_vote vs plain_vote")
        report.update(status="fail" if report["discrepancies"] else "pass", reason="reconstructed",
                      n_evaluation=len(evaluation), n_predictors_checked=len(predictors),
                      n_paired_checks=len(comparisons))
    except (ValueError, KeyError, TypeError, OSError) as error:
        report.update(status="fail", reason=str(error))
    return finish()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--run-id")
    args = parser.parse_args(argv)
    result = audit(args.root, args.run_id)
    print(f"Audit {result['status']}: {result['reason']}")
    return 1 if result["status"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
