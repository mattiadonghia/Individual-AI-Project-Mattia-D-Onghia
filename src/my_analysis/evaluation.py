"""Offline analytics primitives; this module never writes artifacts.

Plan v2.1. Each call returns p_deal and a forced decision (deal / no_deal).
Primary panel choice: persona_vote versus plain_vote, the fraction of the five
decisions that are "deal" (deal if >= .5, i.e. at least 3 of 5; no ties).
persona_mean / plain_mean (mean p_deal) feed AUC, Brier and calibration.
Bootstrap intervals are percentile intervals resampling company groups.
Regularization is fixed in advance, with no evaluation-based model selection.
"""
from __future__ import annotations

import json
from numbers import Real
from pathlib import Path
import unicodedata

import numpy as np
import pandas as pd

PERSONAS = ("visionary", "value", "consumer", "skeptic", "impact")
PLAIN_REPEATS = 5
STAGES = {"initial", "recall_blind", "recall_named"}
PLAIN = tuple(f"plain_{k}" for k in range(1, PLAIN_REPEATS + 1))
PERSONA_COLUMNS = tuple(f"persona_{r}" for r in PERSONAS)
DECISION_COLUMNS = tuple(f"{c}_dec" for c in (*PERSONA_COLUMNS, *PLAIN))
PREDICTORS = (("persona_vote", "plain_vote", "persona_mean", "plain_mean")
              + PERSONA_COLUMNS + PLAIN + DECISION_COLUMNS)
BASELINES = ("baseline_logistic", "baseline_season", "baseline_majority")
PRIMARY = ("persona_vote", "plain_vote")
COMPARISONS = (PRIMARY, ("persona_mean", "plain_mean"),
               ("persona_vote", "baseline_majority"), ("plain_vote", "baseline_majority"),
               ("persona_mean", "baseline_logistic"), ("plain_mean", "baseline_logistic"))


def numeric_vector(values, *, probability=False, binary=False):
    raw = np.asarray(values, dtype=object)
    if raw.ndim != 1:
        raise ValueError("expected a one-dimensional vector")
    for value in raw:
        if not isinstance(value, Real) or (probability and isinstance(value, (bool, np.bool_))):
            raise ValueError("values must be numeric, not strings, booleans or null")
    arr = raw.astype(float)
    if not np.isfinite(arr).all():
        raise ValueError("values must be finite")
    if probability and ((arr < 0) | (arr > 1)).any():
        raise ValueError("probabilities must be in [0, 1]")
    if binary and not np.isin(arr, [0, 1]).all():
        raise ValueError("labels must be binary")
    return arr


def validated_pair(labels, probabilities):
    y = numeric_vector(labels, binary=True)
    p = numeric_vector(probabilities, probability=True)
    if len(y) != len(p):
        raise ValueError("label/probability lengths differ")
    return y, p


def probability_metrics(labels, probabilities):
    y, p = validated_pair(labels, probabilities)
    result = dict(n=len(y), accuracy=None, balanced_accuracy=None, auc=None, brier=None,
                  true_deal=0, false_deal=0, true_no_deal=0, false_no_deal=0)
    if not len(y):
        return result
    positives = int(y.sum())
    negatives = len(y) - positives
    decision = p >= .5
    result.update(accuracy=float(np.mean(decision == y)), brier=float(np.mean((p - y) ** 2)),
                  true_deal=int((decision & (y == 1)).sum()), false_deal=int((decision & (y == 0)).sum()),
                  true_no_deal=int((~decision & (y == 0)).sum()), false_no_deal=int((~decision & (y == 1)).sum()))
    if positives and negatives:
        result["balanced_accuracy"] = float((result["true_deal"] / positives + result["true_no_deal"] / negatives) / 2)
        ranks = pd.Series(p).rank(method="average").to_numpy()
        result["auc"] = float((ranks[y == 1].sum() - positives * (positives + 1) / 2)
                              / (positives * negatives))
    return result


def calibration_table(labels, probabilities, n_bins=10):
    y, p = validated_pair(labels, probabilities)
    if not isinstance(n_bins, int) or n_bins < 1:
        raise ValueError("n_bins must be a positive integer")
    edges = np.linspace(0, 1, n_bins + 1)
    indices = np.minimum(np.searchsorted(edges, p, side="right") - 1, n_bins - 1)
    rows = []
    for i in range(n_bins):
        mask = indices == i
        rows.append(dict(bin=i, lower=float(edges[i]), upper=float(edges[i + 1]),
                         upper_inclusive=i == n_bins - 1, n=int(mask.sum()),
                         mean_probability=float(p[mask].mean()) if mask.any() else None,
                         observed_rate=float(y[mask].mean()) if mask.any() else None))
    return rows


def paired_accuracy(labels, candidate, reference, companies, *, seed=2026, n_boot=2000):
    y, a = validated_pair(labels, candidate)
    _, b = validated_pair(labels, reference)
    group = np.asarray(companies, dtype=object)
    if group.ndim != 1 or len(group) != len(y) or pd.isna(group).any():
        raise ValueError("one nonmissing company group is required per pitch")
    if not isinstance(n_boot, int) or n_boot < 1:
        raise ValueError("n_boot must be positive")
    codes, names = pd.factorize(group, sort=True)
    result = dict(n=len(y), n_clusters=len(names), accuracy_difference=None,
                  ci_low=None, ci_high=None, candidate_only_correct=0,
                  reference_only_correct=0, mcnemar_exact_p=None, seed=seed, n_boot=n_boot)
    if not len(y):
        return result
    correct_a, correct_b = (a >= .5) == y, (b >= .5) == y
    difference = correct_a.astype(float) - correct_b.astype(float)
    wins = int((correct_a & ~correct_b).sum())
    losses = int((correct_b & ~correct_a).sum())
    from statsmodels.stats.contingency_tables import mcnemar
    result.update(accuracy_difference=float(difference.mean()), candidate_only_correct=wins,
                  reference_only_correct=losses,
                  mcnemar_exact_p=float(mcnemar([[0, wins], [losses, 0]], exact=True).pvalue))
    if len(names) >= 2:
        sums = np.bincount(codes, weights=difference)
        sizes = np.bincount(codes)
        rng = np.random.default_rng(seed)
        draws = np.empty(n_boot)
        for i in range(n_boot):
            selected = rng.integers(0, len(names), size=len(names))
            draws[i] = sums[selected].sum() / sizes[selected].sum()
        result["ci_low"], result["ci_high"] = map(float, np.quantile(draws, [.025, .975]))
    return result


def read_jsonl(path):
    with Path(path).open() as handle:
        return [json.loads(line) for line in handle if line.strip()]


class CallBook:
    """Index logical calls, not attempts; retries cannot inflate panel size.

    Exact repeated log rows are counted once. Successful retries must have the
    same response, model, protocol and prompt. A failed attempt followed by a
    success is usable but remains visible in the attempt diagnostics. Unspecified
    repeats default to zero. Singleton retrieval rejects ambiguous repeats.
    """
    def __init__(self, records):
        self.successes = {}
        self.errors = {}
        self.stats = dict(log_rows=0, duplicate_log_rows=0, failed_attempts=0,
                          successful_slots=0, duplicate_successes=0)
        seen = set()
        for record in records:
            self.stats["log_rows"] += 1
            signature = json.dumps(record, sort_keys=True, allow_nan=False)
            if signature in seen:
                self.stats["duplicate_log_rows"] += 1
                continue
            seen.add(signature)
            pitch, stage, role = (record.get(k) for k in ("pitch_id", "stage", "role"))
            repeat = record.get("repeat", 0)
            if not isinstance(pitch, str) or not pitch or stage not in STAGES:
                raise ValueError("invalid pitch_id or stage")
            if not isinstance(role, str) or not role:
                raise ValueError("call role must be nonempty")
            if type(repeat) is not int or repeat < 0:
                raise ValueError("repeat must be a nonnegative integer")
            if stage == "initial" and role not in (*PERSONAS, "generic"):
                raise ValueError("invalid initial role")
            if stage == "initial" and role in PERSONAS and repeat != 0:
                raise ValueError("persona calls have a single repeat 0")
            if stage == "initial" and role == "generic" and repeat not in range(PLAIN_REPEATS):
                raise ValueError(f"plain calls must have repeat 0..{PLAIN_REPEATS - 1}")
            key = (pitch, stage, role, repeat)
            if record.get("status") == "error":
                self.errors[key] = self.errors.get(key, 0) + 1
                self.stats["failed_attempts"] += 1
                continue
            if record.get("status") != "ok":
                raise ValueError("call status must be ok or error")
            response = record.get("response")
            if not isinstance(response, dict):
                raise ValueError("successful response must be an object")
            if stage.startswith("recall_"):
                if response.get("pitch_id", pitch) != pitch:
                    raise ValueError("response pitch_id mismatch")
                name, outcome = response.get("company_name"), response.get("known_outcome")
                if name is not None and not isinstance(name, str):
                    raise ValueError("company_name must be a string or null")
                if outcome is not None and (type(outcome) is not int or outcome not in (0, 1)):
                    raise ValueError("known_outcome must be 0, 1 or null")
            else:
                if response.get("pitch_id") != pitch:
                    raise ValueError("response pitch_id mismatch")
                numeric_vector([response.get("p_deal")], probability=True)
                if response.get("decision") not in ("deal", "no_deal"):
                    raise ValueError("decision must be 'deal' or 'no_deal'")
                for field in ("evidence", "missing"):
                    if not isinstance(response.get(field), list) or not all(
                            isinstance(item, str) for item in response[field]):
                        raise ValueError(f"{field} must be a list of strings")
            if not isinstance(response.get("reason"), str):
                raise ValueError("reason must be a string")
            if key in self.successes:
                previous = self.successes[key]
                if any(record.get(k) != previous.get(k) for k in
                       ("response", "model", "protocol_hash", "prompt_hash")):
                    raise ValueError(f"conflicting successful retries for {key}")
                self.stats["duplicate_successes"] += 1
            else:
                self.successes[key] = record
        self.stats["successful_slots"] = len(self.successes)

    def record(self, pitch, stage, role=None, repeat=None):
        matches = [value for (p, s, r, n), value in self.successes.items()
                   if p == pitch and s == stage and (role is None or role == r)
                   and (repeat is None or repeat == n)]
        if len(matches) > 1:
            raise ValueError(f"conflicting/ambiguous logical calls for {pitch}/{stage}/{role}")
        return matches[0] if matches else None

    def probability(self, pitch, stage, role=None, repeat=None):
        record = self.record(pitch, stage, role, repeat)
        return float(record["response"]["p_deal"]) if record else None

    def decision(self, pitch, stage, role=None, repeat=None):
        """1.0 for deal, 0.0 for no_deal, None when the call has no accepted answer."""
        record = self.record(pitch, stage, role, repeat)
        return float(record["response"]["decision"] == "deal") if record else None

    def failure_count(self, pitches, stage=None, role=None, repeat=None):
        ids = set(pitches)
        return sum(n for (p, s, r, k), n in self.errors.items()
                   if p in ids and (stage is None or stage == s) and (role is None or role == r)
                   and (repeat is None or repeat == k))


def validate_private(frame):
    required = {"pitch_id", "company_group", "got_deal", "split", "industry",
                "ask_amount", "equity_pct", "season"}
    if not required.issubset(frame):
        raise ValueError(f"private.csv missing columns: {sorted(required - set(frame))}")
    if frame.pitch_id.isna().any() or frame.pitch_id.duplicated().any():
        raise ValueError("pitch_id must be nonmissing and unique")
    if frame.company_group.isna().any() or (frame.company_group.astype(str).str.strip() == "").any():
        raise ValueError("company groups must be nonmissing")
    if not frame["split"].isin(["train", "pilot", "evaluation"]).all():
        raise ValueError("unknown split")
    if (frame.groupby("company_group")["split"].nunique() > 1).any():
        raise ValueError("company group crosses data splits")
    numeric_vector(frame.got_deal, binary=True)
    return frame


def load_private(path):
    frame = pd.read_csv(path, dtype={"pitch_id": str, "company_group": str})
    return validate_private(frame)


def boolean_column(frame, name):
    if name not in frame:
        raise ValueError(f"missing boolean column {name}")
    mapping = {"true": True, "false": False, "1": True, "0": False}
    result = frame[name].astype(str).str.lower().map(mapping)
    if result.isna().any():
        raise ValueError(f"invalid boolean in {name}")
    return result.astype(bool)


def panel(probabilities, decisions):
    """Mean p_deal, spread, and fraction of 'deal' decisions; None unless all five answered."""
    if any(v is None for v in probabilities) or any(v is None for v in decisions):
        return None, None, None
    return (float(np.mean(probabilities)), float(np.std(probabilities)),
            float(sum(decisions) / len(decisions)))


def model_predictions(private, book):
    rows = []
    for pitch in private.loc[private["split"] == "evaluation", "pitch_id"]:
        row = {"pitch_id": pitch}
        slots = [("persona_" + r, r, 0) for r in PERSONAS] + [
            (name, "generic", k) for k, name in enumerate(PLAIN)]
        for column, role, repeat in slots:
            row[column] = book.probability(pitch, "initial", role, repeat)
            row[f"{column}_dec"] = book.decision(pitch, "initial", role, repeat)
        for name, columns in (("persona", PERSONA_COLUMNS), ("plain", PLAIN)):
            row[f"{name}_mean"], row[f"{name}_sd"], row[f"{name}_vote"] = panel(
                [row[c] for c in columns], [row[f"{c}_dec"] for c in columns])
        row["both_complete"] = row["persona_vote"] is not None and row["plain_vote"] is not None
        row["panels_disagree"] = bool(row["both_complete"] and
                                      (row["persona_vote"] >= .5) != (row["plain_vote"] >= .5))
        rows.append(row)
    return pd.DataFrame(rows, columns=["pitch_id", *PREDICTORS, "persona_sd", "plain_sd",
                                       "both_complete", "panels_disagree"])


def decision_consistency(book):
    """Accepted answers whose decision contradicts the side of p_deal (p > .5 but no_deal, or p < .5 but deal)."""
    total = contradictions = at_half = 0
    for (pitch, stage, role, repeat), record in book.successes.items():
        if stage != "initial":
            continue
        p, choice = record["response"]["p_deal"], record["response"]["decision"]
        total += 1
        at_half += p == .5
        contradictions += (p > .5 and choice == "no_deal") or (p < .5 and choice == "deal")
    return dict(answers=total, decision_contradicts_probability=contradictions, p_exactly_half=at_half)


def fit_baselines(private, alpha=.1):
    """Fixed ridge logistic GLMs. Encoding and scaling use only training rows.

    Unknown industries map to the reference category (all-zero indicators).
    No validation/evaluation outcome is passed into either statsmodels fit.
    The separate season model is diagnostic, never selected over the primary.
    """
    import statsmodels.api as sm
    validate_private(private)
    train = private.loc[private["split"] == "train"].copy()
    target = private.loc[private["split"] == "evaluation"].copy()
    if train.empty or train.got_deal.nunique() != 2:
        raise ValueError("baseline requires both outcomes in training rows")
    if not np.isfinite(alpha) or alpha <= 0:
        raise ValueError("regularization alpha must be positive")
    categories = sorted(train.industry.fillna("<missing>").astype(str).unique())

    def design(frame, with_season):
        ask = numeric_vector(frame.ask_amount)
        equity = numeric_vector(frame.equity_pct)
        if (ask < 0).any() or ((equity <= 0) | (equity > 100)).any():
            raise ValueError("ask must be nonnegative and equity in (0, 100]")
        values = {"log1p_ask": np.log1p(ask), "equity_pct": equity}
        if with_season:
            values["season"] = numeric_vector(frame.season)
        industry = frame.industry.fillna("<missing>").astype(str)
        for category in categories[1:]:
            values[f"industry={category}"] = (industry == category).astype(float).to_numpy()
        return pd.DataFrame(values, index=frame.index, dtype=float)

    predictions = pd.DataFrame({"pitch_id": target.pitch_id.to_numpy()})
    metadata = {}
    for name, with_season in (("baseline_logistic", False), ("baseline_season", True)):
        x_train, x_target = design(train, with_season), design(target, with_season)
        means = x_train.mean()
        scales = x_train.std(ddof=0).replace(0, 1)
        x_train = sm.add_constant((x_train - means) / scales, has_constant="add")
        x_target = sm.add_constant((x_target - means) / scales, has_constant="add")
        penalty = np.full(len(x_train.columns), alpha)
        penalty[0] = 0
        model = sm.GLM(train.got_deal.astype(float), x_train, family=sm.families.Binomial())
        fitted = model.fit_regularized(alpha=penalty, L1_wt=0, maxiter=1000, cnvrg_tol=1e-10)
        probabilities = np.asarray(fitted.predict(x_target)) if len(target) else np.array([])
        numeric_vector(probabilities, probability=True)
        predictions[name] = probabilities
        metadata[name] = dict(n_train=len(train), alpha=alpha, columns=list(x_train.columns),
                              means=means.to_dict(), scales=scales.to_dict(),
                              coefficients=fitted.params.to_dict(), industries=categories,
                              unknown_industry_policy="reference category")
    predictions["baseline_majority"] = float(train.got_deal.mean())
    metadata["baseline_majority"] = dict(n_train=len(train), p_deal=float(train.got_deal.mean()))
    return predictions, metadata


def normalized_company(value):
    if value is None or pd.isna(value):
        return ""
    return "".join(c for c in unicodedata.normalize("NFKD", str(value)).casefold()
                   if c.isalnum())


def selected_run(root, run_id):
    if run_id is None:
        return None
    if not run_id or Path(run_id).name != run_id or run_id in (".", ".."):
        raise ValueError("run-id must be a single directory name")
    base = (Path(root) / "data/derived/runs").resolve()
    path = (base / run_id / "calls.jsonl").resolve()
    if not path.is_relative_to(base):
        raise ValueError("run path escapes runs directory")
    return path


def predictions_lock(root, run_id):
    """The run's lock record, or None. Labels are joined only for the pitches it lists."""
    path = Path(root) / "data/derived/runs" / run_id / "predictions_lock.json"
    if not path.is_file():
        return None
    value = json.loads(path.read_text())
    if not isinstance(value, dict) or value.get("run_id") != run_id or not value.get("pitch_ids"):
        raise ValueError("predictions_lock.json does not belong to this run or lists no pitches")
    return value
