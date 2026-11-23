"""Analysis (plan v2); sole writer of results/analysis/*.

Usage (from the project root):
  uv run python src/07_analyze.py              # writes empty 'pending' outputs
  uv run python src/07_analyze.py --run-id RUN
Options: --root PATH, --seed INTEGER, --bootstrap INTEGER (defaults from
config/protocol.json: seed and bootstrap_repetitions).

Primary: paired accuracy of persona_vote minus plain_vote (majority of five
forced deal/no_deal decisions), company-cluster bootstrap. Mean p_deal per
panel (persona_mean, plain_mean) is secondary: AUC, Brier, calibration. Also: agreement of each panel with
the recorded Got Deal, baselines trained on train rows only, descriptive
subgroups, and memory probes from run RUN-memory when present.
Labels are joined only after data/derived/runs/RUN/predictions_lock.json exists,
and only for the pitches it lists (all 200, or an early-stop prefix >= 150).
No run-id means pending, never "latest". This script never invokes a model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd

from my_analysis.evaluation import (
    BASELINES, COMPARISONS, DECISION_COLUMNS, PERSONA_COLUMNS, PERSONAS, PLAIN, PLAIN_REPEATS,
    PREDICTORS, PRIMARY, CallBook, decision_consistency,
    calibration_table, fit_baselines, load_private, model_predictions, normalized_company,
    paired_accuracy, predictions_lock, probability_metrics, read_jsonl, selected_run,
)

METRIC_COLUMNS = ["predictor", "n_total", "n", "n_missing", "failed_attempts", "failed_pitches",
                  "accuracy", "balanced_accuracy", "auc", "brier",
                  "true_deal", "false_deal", "true_no_deal", "false_no_deal"]
PAIR_COLUMNS = ["candidate", "reference", "primary", "n_total", "n", "n_missing",
                "candidate_missing", "reference_missing", "both_missing", "n_clusters",
                "accuracy_difference", "ci_low", "ci_high", "candidate_only_correct",
                "reference_only_correct", "mcnemar_exact_p", "seed", "n_boot"]
CALIBRATION_COLUMNS = ["predictor", "bin", "lower", "upper", "upper_inclusive", "n",
                       "mean_probability", "observed_rate"]
IDENTITY_COLUMNS = ["pitch_id", "company_group", "got_deal", "season"]
PREDICTION_COLUMNS = [*IDENTITY_COLUMNS, *PREDICTORS, *BASELINES, "persona_sd", "plain_sd",
                      "both_complete", "panels_disagree"]
SPREADSHEET_COLUMNS = ["pitch_id", "got_deal", *DECISION_COLUMNS, *PERSONA_COLUMNS, *PLAIN]
SUBGROUP_COLUMNS = ["subgroup", "value", "n", "persona_vote_accuracy", "plain_vote_accuracy",
                    "baseline_majority_accuracy"]
MEMORY_COLUMNS = ["pitch_id", "named_probe_run", "blind_company_given", "blind_company_matches", "blind_outcome",
                  "named_outcome", "named_outcome_correct", "persona_vote_correct", "plain_vote_correct"]
TABLES = {"metrics": METRIC_COLUMNS, "paired_comparisons": PAIR_COLUMNS,
          "calibration": CALIBRATION_COLUMNS, "predictions": PREDICTION_COLUMNS,
          "spreadsheet_check": SPREADSHEET_COLUMNS, "subgroups": SUBGROUP_COLUMNS,
          "memory_probes": MEMORY_COLUMNS}
FIGURE_PREDICTORS = ("persona_mean", "plain_mean", "baseline_logistic")


def write_status(directory, status):
    (directory / "analysis_status.json").write_text(json.dumps(status, indent=2, allow_nan=False) + "\n")


def calibration_figure(path, rows=None, message="Analysis pending"):
    # Keep Matplotlib's cache out of the repository and the user's home directory.
    with tempfile.TemporaryDirectory(prefix="analysis-plot-") as cache:
        old = os.environ.get("MPLCONFIGDIR")
        os.environ["MPLCONFIGDIR"] = cache
        try:
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_agg import FigureCanvasAgg
            figure = Figure(figsize=(7, 5), layout="constrained")
            FigureCanvasAgg(figure)
            axis = figure.subplots()
            if rows:
                axis.plot([0, 1], [0, 1], "--", color="gray", label="Perfect calibration")
                frame = pd.DataFrame(rows)
                for predictor, group in frame[frame.n > 0].groupby("predictor"):
                    if predictor in FIGURE_PREDICTORS:
                        axis.plot(group.mean_probability, group.observed_rate, marker="o", label=predictor)
                axis.set(xlim=(0, 1), ylim=(0, 1), xlabel="Mean forecast p_deal",
                         ylabel="Observed deal rate", title="Evaluation calibration: fixed bins")
                axis.legend(fontsize="small")
            else:
                axis.text(.5, .5, message, ha="center", va="center", transform=axis.transAxes)
                axis.set_axis_off()
            figure.savefig(path, dpi=140)
        finally:
            if old is None:
                os.environ.pop("MPLCONFIGDIR", None)
            else:
                os.environ["MPLCONFIGDIR"] = old


def slots(predictor):
    """(stage, role, repeat) call slots behind a predictor, for failure counts."""
    if predictor.startswith("baseline_"):
        return []
    predictor = predictor.removesuffix("_dec")
    if predictor in ("persona_mean", "persona_vote"):
        return [("initial", r, 0) for r in PERSONAS]
    if predictor in ("plain_mean", "plain_vote"):
        return [("initial", "generic", k) for k in range(PLAIN_REPEATS)]
    if predictor.startswith("plain_"):
        return [("initial", "generic", int(predictor.removeprefix("plain_")) - 1)]
    return [("initial", predictor.removeprefix("persona_"), 0)]


def failure_summary(book, frame, predictor):
    ids = set(frame.pitch_id)
    attempts = sum(book.failure_count(ids, *slot) for slot in slots(predictor))
    failed = sum(any(book.failure_count([pitch], *slot) for slot in slots(predictor))
                 for pitch in frame.loc[frame[predictor].isna(), "pitch_id"])
    return attempts, failed


def accuracy(frame, column):
    part = frame.loc[frame[column].notna()]
    return float(((part[column] >= .5) == part.got_deal).mean()) if len(part) else None


def subgroups(frame, private):
    extra = private.set_index("pitch_id")[["empty_description", "word_count", "name_match"]]
    data = frame.loc[frame.both_complete.astype(bool)].join(extra, on="pitch_id")
    groups = {"empty_description": data.empty_description.astype(str).str.lower(),
              "short_description_le3_words": (data.word_count <= 3).astype(str).str.lower(),
              "name_in_description": data.name_match.astype(str).str.lower(),
              "season": data.season.astype(str)}
    rows = []
    for name, values in groups.items():
        for value, part in data.groupby(values, sort=True):
            rows.append(dict(subgroup=name, value=value, n=len(part),
                             persona_vote_accuracy=accuracy(part, "persona_vote"),
                             plain_vote_accuracy=accuracy(part, "plain_vote"),
                             baseline_majority_accuracy=accuracy(part, "baseline_majority")))
    return pd.DataFrame(rows, columns=SUBGROUP_COLUMNS)


NAME_STOPWORDS = {"the", "and", "inc", "llc", "co", "company", "corp", "ltd"}


def name_key(value):
    """Approximate company key: '&' read as 'and', common suffixes dropped. Not a recognition test."""
    if value is None or pd.isna(value):
        return ""
    text = str(value).replace("&", " and ")
    return "".join(t for t in (normalized_company(w) for w in text.split()) if t and t not in NAME_STOPWORDS)


def memory_table(root, run_id, frame, private):
    """Recognition is scored on its own; it is never fed back into predictions."""
    path = Path(root) / "data/derived/runs" / f"{run_id}-memory" / "calls.jsonl"
    if not path.is_file():
        return pd.DataFrame(columns=MEMORY_COLUMNS), "not_run"
    book = CallBook(read_jsonl(path))
    truth = private.set_index("pitch_id")
    decided = frame.set_index("pitch_id")
    rows = []
    evaluated = set(frame.pitch_id)
    for pitch in private.loc[private.secondary.astype(str).str.lower().eq("true"), "pitch_id"]:
        if pitch not in evaluated:
            continue
        blind, named = book.record(pitch, "recall_blind"), book.record(pitch, "recall_named")
        name = blind["response"]["company_name"] if blind else None
        real = name_key(truth.loc[pitch, "startup_name"])
        given = name_key(name)
        named_outcome = named["response"]["known_outcome"] if named else None
        rows.append(dict(
            pitch_id=pitch, named_probe_run=named is not None,
            blind_company_given=None if blind is None else bool(given),
            blind_company_matches=None if blind is None else bool(given and real and (given in real or real in given)),
            blind_outcome=blind["response"]["known_outcome"] if blind else None,
            named_outcome=named_outcome,
            named_outcome_correct=None if named_outcome is None else bool(named_outcome == truth.loc[pitch, "got_deal"]),
            persona_vote_correct=None if pd.isna(decided.loc[pitch, "persona_vote"]) else
            bool((decided.loc[pitch, "persona_vote"] >= .5) == decided.loc[pitch, "got_deal"]),
            plain_vote_correct=None if pd.isna(decided.loc[pitch, "plain_vote"]) else
            bool((decided.loc[pitch, "plain_vote"] >= .5) == decided.loc[pitch, "got_deal"])))
    return pd.DataFrame(rows, columns=MEMORY_COLUMNS), "analyzed"


def protocol_defaults(root, seed, n_boot):
    if seed is not None and n_boot is not None:
        return seed, n_boot
    config = json.loads((Path(root) / "config/protocol.json").read_text())
    return (config["seed"] if seed is None else seed,
            config["bootstrap_repetitions"] if n_boot is None else n_boot)


def analyze(root, run_id=None, *, seed=None, n_boot=None):
    root = Path(root)
    seed, n_boot = protocol_defaults(root, seed, n_boot)
    directory = root / "results/analysis"
    directory.mkdir(parents=True, exist_ok=True)
    status = dict(status="pending", reason="no_run_selected", run_id=run_id,
                  primary=f"{PRIMARY[0]} minus {PRIMARY[1]}: paired accuracy difference",
                  threshold="p_deal >= 0.5", seed=seed, bootstrap=n_boot,
                  uncertainty="percentile company-cluster bootstrap; fewer than two clusters has no CI",
                  mcnemar_note="descriptive pitch-level exact test; does not account for company clustering",
                  label_gate="data/derived/runs/RUN/predictions_lock.json")
    # Clear only this script's owned outputs, so stale results cannot survive a failed or pending run.
    for name, columns in TABLES.items():
        pd.DataFrame(columns=columns).to_csv(directory / f"{name}.csv", index=False)
    write_status(directory, status)
    calibration_figure(directory / "calibration.png")
    try:
        calls_path = selected_run(root, run_id)
        if calls_path is None:
            return status
        private_path = root / "data/derived/private.csv"
        if not private_path.is_file() or not calls_path.is_file():
            status["reason"] = "inputs_pending"
            write_status(directory, status)
            return status
        lock = predictions_lock(root, run_id)
        if lock is None:
            status["reason"] = "predictions_not_locked"
            write_status(directory, status)
            return status
        records = read_jsonl(calls_path)
        private = load_private(private_path)
        book = CallBook(records)
        if {r["pitch_id"] for r in records} - set(private.pitch_id):
            raise ValueError("calls contain unknown pitch IDs")
        locked = set(lock["pitch_ids"])
        if locked - set(private.loc[private["split"] == "evaluation", "pitch_id"]):
            raise ValueError("lock lists pitches outside the evaluation split")
        # Keep training rows for the baselines; evaluation rows only if locked.
        private = private.loc[(private["split"] != "evaluation") | private.pitch_id.isin(locked)].copy()
        status["locked_pitches"] = len(locked)
        status["planned_pitches"] = lock.get("n_planned")
        evaluation = private.loc[private["split"] == "evaluation"].copy()
        try:
            baselines, baseline_metadata = fit_baselines(private)
        except ValueError as error:
            baselines, baseline_metadata = pd.DataFrame({"pitch_id": evaluation.pitch_id.to_numpy()}), {}
            status["baseline_unavailable"] = str(error)
            for column in BASELINES:
                baselines[column] = np.nan
        frame = evaluation.reindex(columns=IDENTITY_COLUMNS).merge(
            model_predictions(private, book), on="pitch_id", validate="one_to_one").merge(
            baselines, on="pitch_id", validate="one_to_one")
        metrics, pairs, calibration = [], [], []
        for predictor in (*PREDICTORS, *BASELINES):
            complete = frame.loc[frame[predictor].notna()]
            failures, failed_pitches = failure_summary(book, frame, predictor)
            metrics.append(dict(predictor=predictor, n_total=len(frame),
                                n_missing=len(frame) - len(complete), failed_attempts=failures,
                                failed_pitches=failed_pitches,
                                **probability_metrics(complete.got_deal, complete[predictor])))
            calibration.extend(dict(predictor=predictor, **row) for row in
                               calibration_table(complete.got_deal, complete[predictor]))
        for candidate, reference in COMPARISONS:
            ca, cb = frame[candidate].isna(), frame[reference].isna()
            complete = frame.loc[~ca & ~cb]
            pairs.append(dict(candidate=candidate, reference=reference,
                              primary=(candidate, reference) == PRIMARY, n_total=len(frame),
                              n_missing=int((ca | cb).sum()), candidate_missing=int(ca.sum()),
                              reference_missing=int(cb.sum()), both_missing=int((ca & cb).sum()),
                              **paired_accuracy(complete.got_deal, complete[candidate],
                                                complete[reference], complete.company_group,
                                                seed=seed, n_boot=n_boot)))
        spreadsheet = frame.reindex(columns=SPREADSHEET_COLUMNS)
        memory, memory_status = memory_table(root, run_id, frame, private)
        outputs = dict(metrics=pd.DataFrame(metrics), paired_comparisons=pd.DataFrame(pairs),
                       calibration=pd.DataFrame(calibration), predictions=frame,
                       spreadsheet_check=spreadsheet, subgroups=subgroups(frame, private),
                       memory_probes=memory)
        for name, output in outputs.items():
            output.reindex(columns=TABLES[name]).to_csv(directory / f"{name}.csv", index=False)
        calibration_figure(directory / "calibration.png", calibration)
        both = frame.loc[frame.both_complete.astype(bool)]
        status.update(status="complete" if not frame[list(PREDICTORS) + list(BASELINES)].isna().any().any()
                      else "partial", reason="analyzed", n_evaluation=len(frame),
                      n_both_panels_complete=len(both), calls=book.stats,
                      mean_within_pitch_sd={"persona": float(both.persona_sd.mean()) if len(both) else None,
                                            "plain": float(both.plain_sd.mean()) if len(both) else None},
                      decision_consistency=decision_consistency(book),
                      memory_probes=memory_status, baseline_models=baseline_metadata,
                      sources={"private_sha256": hashlib.sha256(private_path.read_bytes()).hexdigest(),
                               "calls_sha256": hashlib.sha256(calls_path.read_bytes()).hexdigest()},
                      notes=["Each paired comparison uses pitches where both predictors exist.",
                             "Missing predictions are not imputed or treated as 'no deal'.",
                             "Calls on one pitch are not independent observations.",
                             "Baselines use training rows only; the season baseline is a separate diagnostic.",
                             "spreadsheet_check.csv holds raw decisions (1 = deal), p_deal and Got Deal only, for the user's recomputation.",
                             "Vote fractions are panel choices, not calibrated probabilities: read AUC/Brier on persona_mean and plain_mean.",
                             "blind_company_matches is an approximate name match; check the raw names in the memory run's scribe log."])
        write_status(directory, status)
        return status
    except Exception as error:
        for name, columns in TABLES.items():
            pd.DataFrame(columns=columns).to_csv(directory / f"{name}.csv", index=False)
        status.update(status="error", reason=str(error))
        write_status(directory, status)
        calibration_figure(directory / "calibration.png", message="Analysis unavailable: see status")
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--run-id")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--bootstrap", type=int)
    args = parser.parse_args(argv)
    try:
        status = analyze(args.root, args.run_id, seed=args.seed, n_boot=args.bootstrap)
    except (ValueError, OSError) as error:
        print(f"Analysis unavailable: {error}")
        return 2
    print(f"Analysis {status['status']}: {status['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
