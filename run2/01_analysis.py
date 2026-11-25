"""Run 2: autonomous analysis of the frozen eval-v2 outputs (no model calls).

Reads only frozen inputs (call records, prediction lock, memory probes, private.csv).
Writes every output to results/run2/. Choices are documented in docs/run2-choices.md.
Run: uv run --no-sync --offline python -B run2/01_analysis.py
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/run2"
RUN = ROOT / "data/derived/runs/eval-v2"
MEM = ROOT / "data/derived/runs/eval-v2-memory"
PRODUCER = "run2/01_analysis.py"
EXPECTED_PROTOCOL = "700ae298d688684c0e824808f37587e05bc3fcf304ff8e02203aba958d01ae5e"

CFG = json.loads((ROOT / "config/protocol.json").read_text())
SEED = CFG["seed"]
B = CFG["bootstrap_repetitions"]
LEVEL = CFG["confidence_level"]
THRESH = CFG["classification_threshold"]
PERSONAS = CFG["persona_profiles"]
N_PLAIN = CFG["plain_repeats"]
MODEL = CFG["model"]


# ---------------------------------------------------------------- helpers
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_jsonl(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def protocol_hash():
    """Recomputed here (same definition as the frozen protocol) to confirm nothing changed."""
    def d(b):
        return hashlib.sha256(b).hexdigest()
    paths = [ROOT / "config/protocol.json", ROOT / "config/agents.json",
             ROOT / "data/derived/blind.jsonl", ROOT / "data/derived/private.csv"]
    paths += sorted((ROOT / "src").rglob("*.py"))
    value = {str(p.relative_to(ROOT)): d(p.read_bytes()) for p in paths}
    return d(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode())


def auc(y, s):
    """Mann-Whitney AUC; ties count one half. NaN if one class is absent."""
    y, s = np.asarray(y), np.asarray(s, float)
    pos, neg = s[y == 1], s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    ranks = pd.Series(s).rank(method="average").to_numpy()
    return float((ranks[y == 1].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def metrics(y, choice, score):
    y, c = np.asarray(y), np.asarray(choice)
    tp, tn = int(((c == 1) & (y == 1)).sum()), int(((c == 0) & (y == 0)).sum())
    fp, fn = int(((c == 1) & (y == 0)).sum()), int(((c == 0) & (y == 1)).sum())
    sens = tp / (tp + fn) if tp + fn else float("nan")
    spec = tn / (tn + fp) if tn + fp else float("nan")
    out = {"n": len(y), "accuracy": (tp + tn) / len(y), "balanced_accuracy": (sens + spec) / 2,
           "sensitivity": sens, "specificity": spec, "predicted_deal_rate": float(c.mean()),
           "tp": tp, "tn": tn, "fp": fp, "fn": fn}
    if score is not None:
        s = np.asarray(score, float)
        out["auc"] = auc(y, s)
        out["brier"] = float(np.mean((s - y) ** 2))
    else:
        out["auc"], out["brier"] = float("nan"), float("nan")
    return out


def cluster_bootstrap(groups, stat, seed=SEED, reps=B):
    """Resample company groups with replacement; stat(index_array) -> dict of floats."""
    rng = np.random.default_rng(seed)
    codes, uniq = pd.factorize(pd.Series(groups))
    members = [np.flatnonzero(codes == k) for k in range(len(uniq))]
    draws = []
    for _ in range(reps):
        pick = rng.integers(0, len(uniq), len(uniq))
        draws.append(stat(np.concatenate([members[k] for k in pick])))
    return pd.DataFrame(draws)


def ci(series):
    a = (1 - LEVEL) / 2
    v = series.dropna().to_numpy()
    return float(np.quantile(v, a)), float(np.quantile(v, 1 - a)), int(len(v))


# ---------------------------------------------------------------- logistic baseline
def fit_logit(X, y, lam, iters=100):
    """L2-penalized logistic regression by Newton steps; intercept (column 0) unpenalized.
    Objective: sum log-loss + lam/2 * ||w[1:]||^2  (lam = 1/C as in sklearn)."""
    w = np.zeros(X.shape[1])
    P = np.eye(X.shape[1]) * lam
    P[0, 0] = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ w)))
        g = X.T @ (p - y) + P @ w
        H = X.T @ (X * (p * (1 - p))[:, None]) + P
        step = np.linalg.solve(H, g)
        w -= step
        if np.max(np.abs(step)) < 1e-10:
            break
    return w


def design(frame, ref):
    """Features: log(ask), equity_pct, industry one-hot; standardized with train moments."""
    la = np.log(frame["ask_amount"].astype(float))
    eq = frame["equity_pct"].astype(float)
    cols = {"log_ask": (la - ref["la_mu"]) / ref["la_sd"], "equity_pct": (eq - ref["eq_mu"]) / ref["eq_sd"]}
    for ind in ref["industries"]:
        cols[f"industry={ind}"] = (frame["industry"] == ind).astype(float)
    X = pd.DataFrame(cols)
    return np.column_stack([np.ones(len(frame)), X.to_numpy()]), ["intercept"] + list(X.columns)


def moments(frame):
    la = np.log(frame["ask_amount"].astype(float))
    return {"la_mu": la.mean(), "la_sd": la.std(ddof=0), "eq_mu": frame["equity_pct"].mean(),
            "eq_sd": frame["equity_pct"].std(ddof=0), "industries": sorted(frame["industry"].unique())}


def grouped_folds(groups, k, seed):
    rng = np.random.default_rng(seed)
    uniq = np.array(sorted(set(groups)))
    fold_of = dict(zip(uniq, rng.permutation(len(uniq)) % k))
    return np.array([fold_of[g] for g in groups])


# ---------------------------------------------------------------- main
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    flow = []
    manifest = {"producer": PRODUCER, "model_calls_made": 0, "inputs": {}}
    for p in [RUN / "calls.jsonl", RUN / "predictions_lock.json", RUN / "requests.jsonl",
              MEM / "calls.jsonl", MEM / "requests.jsonl", ROOT / "data/derived/private.csv",
              ROOT / "config/protocol.json"]:
        manifest["inputs"][str(p.relative_to(ROOT))] = sha(p)
    ph = protocol_hash()
    manifest["protocol_hash_recomputed"] = ph
    manifest["protocol_hash_matches_frozen"] = ph == EXPECTED_PROTOCOL

    private = pd.read_csv(ROOT / "data/derived/private.csv", keep_default_na=False)
    lock = json.loads((RUN / "predictions_lock.json").read_text())
    locked = lock["pitch_ids"]
    manifest["lock"] = {k: lock[k] for k in ["locked_at", "protocol_hash", "n_pitches", "n_planned", "answered_calls"]}
    manifest["lock"]["missing_calls"] = len(lock["missing_calls"])

    # ---- call records
    calls = read_jsonl(RUN / "calls.jsonl")
    requests = read_jsonl(RUN / "requests.jsonl")
    flow.append(("call records in eval-v2/calls.jsonl", len(calls), "all stored attempts"))
    flow.append(("request records in eval-v2/requests.jsonl", len(requests), "all attempts started (incl. failed)"))
    rows, problems = [], []
    for r in calls:
        resp = r.get("response") or {}
        init_model, used_models = None, []
        for line in (r.get("transport") or {}).get("stdout", "").splitlines():
            try:
                j = json.loads(line)
            except json.JSONDecodeError:
                continue
            if j.get("type") == "system" and j.get("subtype") == "init":
                init_model = j.get("model")
            if j.get("type") == "result":
                used_models = sorted((j.get("modelUsage") or {}).keys())
        p = resp.get("p_deal")
        ok = (r.get("status") == "ok" and r.get("stage") == "initial" and resp.get("pitch_id") == r["pitch_id"]
              and isinstance(p, (int, float)) and not isinstance(p, bool) and math.isfinite(p) and 0 <= p <= 1
              and resp.get("decision") in ("deal", "no_deal"))
        if not ok:
            problems.append(r["call_id"])
        rows.append({"call_id": r["call_id"], "pitch_id": r["pitch_id"], "role": r["role"], "repeat": r["repeat"],
                     "attempt": r["attempt"], "status": r.get("status"), "valid": ok,
                     "requested_model": r.get("model"), "init_model": init_model, "used_models": ",".join(used_models),
                     "protocol_hash": r.get("protocol_hash"),
                     "p_deal": float(p) if ok else np.nan,
                     "decision": (1 if resp.get("decision") == "deal" else 0) if ok else np.nan})
    c = pd.DataFrame(rows)
    manifest["call_checks"] = {
        "status_counts": c["status"].value_counts().to_dict(),
        "attempt_counts": {str(k): int(v) for k, v in c["attempt"].value_counts().items()},
        "invalid_responses": problems,
        "requested_model_all_expected": bool((c["requested_model"] == MODEL).all()),
        "init_model_all_expected": bool((c["init_model"] == MODEL).all()),
        "model_usage_only_expected": bool((c["used_models"] == MODEL).all()),
        "protocol_hash_all_frozen": bool((c["protocol_hash"] == EXPECTED_PROTOCOL).all()),
        "failed_attempts_in_requests_not_in_calls": len({q["call_id"] + f":{q['attempt']}" for q in requests}
                                                        - {f"{a}:{b}" for a, b in zip(c.call_id, c.attempt)}),
    }
    # keep the last valid attempt per (pitch, role, repeat)
    c = c[c["valid"]].sort_values("attempt").drop_duplicates(["pitch_id", "role", "repeat"], keep="last")
    flow.append(("valid answers, last attempt per slot", len(c), "status ok, schema-valid p_deal and decision"))
    c = c[c["pitch_id"].isin(locked)]
    flow.append(("valid answers on locked pitches", len(c), "restricted to predictions_lock.json pitch_ids"))
    c["panel"] = np.where(c["role"] == "generic", "plain", "persona")
    c["profile"] = np.where(c["role"] == "generic", "plain_r" + c["repeat"].astype(str), c["role"])
    c["contradiction"] = ((c["decision"] == 1) & (c["p_deal"] < .5)) | ((c["decision"] == 0) & (c["p_deal"] > .5))
    c["at_half"] = c["p_deal"] == .5

    lab = private.set_index("pitch_id")
    c = c.join(lab[["got_deal", "company_group", "season", "split"]], on="pitch_id")
    assert (c["split"] == "evaluation").all()

    # ---- panel aggregation
    agg = {}
    for panel, n_exp in [("persona", len(PERSONAS)), ("plain", N_PLAIN)]:
        g = c[c["panel"] == panel].groupby("pitch_id")
        agg[panel] = pd.DataFrame({f"{panel}_n": g.size(), f"{panel}_deal_votes": g["decision"].sum(),
                                   f"{panel}_mean_p": g["p_deal"].mean(), f"{panel}_sd_p": g["p_deal"].std(ddof=0),
                                   f"{panel}_range_p": g["p_deal"].max() - g["p_deal"].min()})
    pp = pd.DataFrame(index=pd.Index(locked, name="pitch_id")).join(agg["persona"]).join(agg["plain"])
    complete = (pp["persona_n"] == len(PERSONAS)) & (pp["plain_n"] == N_PLAIN)
    flow.append(("locked pitches", len(pp), "predictions_lock.json"))
    flow.append(("pitches with both panels complete (common denominator)", int(complete.sum()),
                 f"dropped {int((~complete).sum())} with any missing answer; never counted as no deal"))
    pp = pp[complete].copy()
    for panel in ["persona", "plain"]:
        pp[f"{panel}_vote"] = (pp[f"{panel}_deal_votes"] >= 3).astype(int)
        pp[f"{panel}_meanp_choice"] = (pp[f"{panel}_mean_p"] >= THRESH).astype(int)
    pp = pp.join(lab[["got_deal", "company_group", "season", "industry", "ask_amount", "equity_pct",
                      "empty_description", "word_count", "name_match", "secondary"]])
    y = pp["got_deal"].to_numpy()

    # ---- baselines (train only)
    train = private[private["split"] == "train"].reset_index(drop=True)
    flow.append(("train rows for baselines", len(train), "split == train; no evaluation or pilot rows"))
    base_rate = float(train["got_deal"].mean())
    maj = int(base_rate >= .5)
    ref = moments(train)
    Xtr, names = design(train, ref)
    ytr = train["got_deal"].to_numpy().astype(float)
    folds = grouped_folds(train["company_group"].to_numpy(), 5, SEED)
    grid = [0.01, 0.1, 1.0, 10.0, 100.0]
    cv = []
    for C in grid:
        ll = []
        for k in range(5):
            tr, te = folds != k, folds == k
            refk = moments(train[tr])
            Xa, _ = design(train[tr], refk)
            Xb, _ = design(train[te], refk)
            w = fit_logit(Xa, ytr[tr], 1 / C)
            p = np.clip(1 / (1 + np.exp(-(Xb @ w))), 1e-12, 1 - 1e-12)
            ll.append(-np.mean(ytr[te] * np.log(p) + (1 - ytr[te]) * np.log(1 - p)))
        cv.append({"C": C, "cv_logloss": float(np.mean(ll))})
    cv = pd.DataFrame(cv)
    best_C = float(cv.loc[cv["cv_logloss"].idxmin(), "C"])
    w = fit_logit(Xtr, ytr, 1 / best_C)
    Xev, _ = design(pp, ref)
    pp["logit_p"] = 1 / (1 + np.exp(-(Xev @ w)))
    pp["logit_choice"] = (pp["logit_p"] >= THRESH).astype(int)
    pp["majority_choice"] = maj
    pp["majority_p"] = base_rate
    (OUT / "baseline_model.json").write_text(json.dumps({
        "producer": PRODUCER, "train_n": len(train), "train_deal_rate": base_rate, "majority_class": maj,
        "features": names, "standardization": {k: (float(v) if not isinstance(v, list) else v) for k, v in ref.items()},
        "penalty": "L2 on all non-intercept coefficients; lam = 1/C", "C_grid": grid,
        "cv": cv.to_dict("records"), "cv_folds": "5 company-grouped folds on train, seed %d" % SEED,
        "chosen_C": best_C, "coefficients": dict(zip(names, map(float, w))),
        "evaluation_predicted_deal_rate": float(pp["logit_choice"].mean())}, indent=2) + "\n")

    # ---- metrics with cluster bootstrap CIs
    systems = {
        "persona_vote": ("persona_vote", "persona_mean_p"),
        "plain_vote": ("plain_vote", "plain_mean_p"),
        "persona_meanp>=0.5": ("persona_meanp_choice", "persona_mean_p"),
        "plain_meanp>=0.5": ("plain_meanp_choice", "plain_mean_p"),
        "baseline_majority": ("majority_choice", "majority_p"),
        "baseline_logistic": ("logit_choice", "logit_p"),
    }
    arrays = {k: (pp[a].to_numpy(), pp[b].to_numpy()) for k, (a, b) in systems.items()}
    groups = pp["company_group"].to_numpy()

    def stat(idx):
        out = {}
        yy = y[idx]
        for k, (ch, sc) in arrays.items():
            m = metrics(yy, ch[idx], sc[idx])
            for key in ["accuracy", "balanced_accuracy", "sensitivity", "specificity", "auc", "brier"]:
                out[f"{k}|{key}"] = m[key]
        return out

    boot = cluster_bootstrap(groups, stat)
    mrows = []
    for k, (ch, sc) in arrays.items():
        m = metrics(y, ch, sc)
        row = {"system": k, "choice_rule": systems[k][0], "score": systems[k][1], **m}
        for key in ["accuracy", "balanced_accuracy", "sensitivity", "specificity", "auc", "brier"]:
            lo, hi, nv = ci(boot[f"{k}|{key}"])
            row[f"{key}_ci_low"], row[f"{key}_ci_high"] = lo, hi
        mrows.append(row)
    mt = pd.DataFrame(mrows)
    mt.loc[mt["system"] == "baseline_majority", ["auc", "auc_ci_low", "auc_ci_high"]] = np.nan  # constant score
    mt["observed_deal_rate"] = y.mean()
    mt.insert(0, "producer", PRODUCER)
    mt.to_csv(OUT / "metrics.csv", index=False)

    # ---- paired comparisons
    pairs = [("persona_vote", "plain_vote", "PRIMARY"), ("persona_meanp>=0.5", "plain_meanp>=0.5", "secondary"),
             ("persona_vote", "baseline_majority", "vs baseline"), ("plain_vote", "baseline_majority", "vs baseline"),
             ("persona_vote", "baseline_logistic", "vs baseline"), ("plain_vote", "baseline_logistic", "vs baseline")]
    prow = []
    for a, b, role in pairs:
        for key in ["accuracy", "balanced_accuracy", "auc", "brier"]:
            ma = mt.set_index("system").loc[a, key]
            mb = mt.set_index("system").loc[b, key]
            if (np.isnan(ma) or np.isnan(mb)):
                continue
            diff = boot[f"{a}|{key}"] - boot[f"{b}|{key}"]
            lo, hi, nv = ci(diff)
            r = {"comparison": f"{a} minus {b}", "role": role if key == "accuracy" else "descriptive",
                 "metric": key, "a": ma, "b": mb, "difference": ma - mb, "ci_low": lo, "ci_high": hi,
                 "bootstrap_valid_reps": nv, "bootstrap_share_above_zero": float((diff > 0).mean())}
            if key == "accuracy":
                ca, cb = arrays[a][0] == y, arrays[b][0] == y
                n10, n01 = int((ca & ~cb).sum()), int((~ca & cb).sum())
                r.update({"a_right_b_wrong": n10, "a_wrong_b_right": n01,
                          "mcnemar_exact_p": float(binomtest(n10, n10 + n01, .5).pvalue) if n10 + n01 else 1.0})
            prow.append(r)
    pc = pd.DataFrame(prow)
    pc["n_pitches"], pc["n_company_clusters"] = len(pp), pp["company_group"].nunique()
    pc["bootstrap"] = f"company-cluster percentile, {B} reps, seed {SEED}"
    pc["interpretation"] = np.where(pc["ci_high"] < 0, "interval below zero",
                                    np.where(pc["ci_low"] > 0, "interval above zero", "interval includes zero (inconclusive)"))
    pc.loc[pc["metric"] == "brier", "interpretation"] += " [lower Brier is better]"
    pc.insert(0, "producer", PRODUCER)
    pc.to_csv(OUT / "paired_comparisons.csv", index=False)

    # ---- confusion tables
    conf = []
    for k in systems:
        m = mt.set_index("system").loc[k]
        for pred in (1, 0):
            for real in (1, 0):
                key = {(1, 1): "tp", (1, 0): "fp", (0, 1): "fn", (0, 0): "tn"}[(pred, real)]
                conf.append({"producer": PRODUCER, "system": k, "predicted": "deal" if pred else "no_deal",
                             "got_deal": "deal" if real else "no_deal", "n": int(m[key])})
    pd.DataFrame(conf).to_csv(OUT / "confusion.csv", index=False)

    # ---- calibration (fixed 10 bins of width 0.1; last bin closed)
    cal = []
    edges = np.linspace(0, 1, 11)
    for k in ["persona_mean_p", "plain_mean_p", "logit_p"]:
        s = pp[k].to_numpy()
        b = np.clip(np.digitize(s, edges[1:-1], right=False), 0, 9)
        ece = 0.0
        for i in range(10):
            sel = b == i
            n = int(sel.sum())
            row = {"producer": PRODUCER, "score": k, "bin": f"[{edges[i]:.1f},{edges[i+1]:.1f}{']' if i == 9 else ')'}",
                   "n": n, "mean_score": float(s[sel].mean()) if n else np.nan,
                   "observed_deal_rate": float(y[sel].mean()) if n else np.nan}
            if n:
                ece += n / len(s) * abs(row["mean_score"] - row["observed_deal_rate"])
            cal.append(row)
        cal.append({"producer": PRODUCER, "score": k, "bin": "ECE (n-weighted |mean-observed|)", "n": len(s),
                    "mean_score": float(s.mean()), "observed_deal_rate": float(y.mean()), "ece": ece})
    pd.DataFrame(cal).to_csv(OUT / "calibration.csv", index=False)

    # ---- single calls (descriptive)
    sc = []
    cc = c[c["pitch_id"].isin(pp.index)]
    for prof, g in list(cc.groupby("profile")) + [("plain_all_repeats_pooled", cc[cc.panel == "plain"]),
                                                   ("persona_all_pooled", cc[cc.panel == "persona"])]:
        m = metrics(g["got_deal"].to_numpy(), g["decision"].to_numpy().astype(int), g["p_deal"].to_numpy())
        sc.append({"producer": PRODUCER, "profile": prof, "panel": g["panel"].iloc[0], **m,
                   "mean_p_deal": g["p_deal"].mean(), "sd_p_deal": g["p_deal"].std(ddof=0),
                   "min_p_deal": g["p_deal"].min(), "max_p_deal": g["p_deal"].max(),
                   "decision_contradicts_p_side": int(g["contradiction"].sum()), "p_exactly_0.5": int(g["at_half"].sum())})
    pd.DataFrame(sc).to_csv(OUT / "single_calls.csv", index=False)

    # ---- within-panel spread and consensus
    spread = []
    for panel in ["persona", "plain"]:
        votes = pp[f"{panel}_deal_votes"]
        spread.append({"producer": PRODUCER, "panel": panel, "n_pitches": len(pp),
                       "mean_within_pitch_sd_p": pp[f"{panel}_sd_p"].mean(),
                       "median_within_pitch_range_p": pp[f"{panel}_range_p"].median(),
                       "pitches_all_p_identical": int((pp[f"{panel}_range_p"] == 0).sum()),
                       "pitches_unanimous_decision": int(votes.isin([0, 5]).sum()),
                       **{f"pitches_with_{v}_deal_votes": int((votes == v).sum()) for v in range(6)},
                       "share_of_calls_decision_contradicts_p_side": float(cc[cc.panel == panel]["contradiction"].mean()),
                       "share_of_calls_p_exactly_0.5": float(cc[cc.panel == panel]["at_half"].mean()),
                       "panel_vote_differs_from_meanp_choice": int((pp[f"{panel}_vote"] != pp[f"{panel}_meanp_choice"]).sum()),
                       "corr_mean_p_persona_plain": float(np.corrcoef(pp["persona_mean_p"], pp["plain_mean_p"])[0, 1])})
    pd.DataFrame(spread).to_csv(OUT / "panel_spread.csv", index=False)

    # ---- disagreement
    dis = pp[pp["persona_vote"] != pp["plain_vote"]]
    drows = [{"producer": PRODUCER, "item": "pitches where majority choices differ", "n": len(dis)},
             {"producer": PRODUCER, "item": "persona right, plain wrong", "n": int((dis["persona_vote"] == dis["got_deal"]).sum())},
             {"producer": PRODUCER, "item": "plain right, persona wrong", "n": int((dis["plain_vote"] == dis["got_deal"]).sum())},
             {"producer": PRODUCER, "item": "of which persona said deal", "n": int(dis["persona_vote"].sum())},
             {"producer": PRODUCER, "item": "of which real outcome deal", "n": int(dis["got_deal"].sum())},
             {"producer": PRODUCER, "item": "both panels agree", "n": int((pp["persona_vote"] == pp["plain_vote"]).sum())},
             {"producer": PRODUCER, "item": "both agree and right", "n": int(((pp["persona_vote"] == pp["plain_vote"]) & (pp["plain_vote"] == pp["got_deal"])).sum())}]
    pd.DataFrame(drows).to_csv(OUT / "disagreement.csv", index=False)

    # ---- descriptive subgroups
    pp["description_length"] = np.select([pp["word_count"] == 0, pp["word_count"] <= 2], ["empty (0 words)", "short (1-2 words)"],
                                         "3+ words")
    pp["residual_name_in_description"] = np.where(pp["name_match"].astype(str).str.lower() == "true", "yes", "no")
    pp["season_s"] = pp["season"].astype(int).map(lambda s: f"{s:02d}")
    pp["memory_subset"] = np.where(pp["secondary"].astype(str).str.lower() == "true", "in memory subset", "not in subset")
    sub = []
    for var in ["description_length", "residual_name_in_description", "season_s", "memory_subset"]:
        for lvl, g in pp.groupby(var):
            yy = g["got_deal"].to_numpy()
            r = {"producer": PRODUCER, "split_variable": var.replace("season_s", "season"), "level": lvl, "n": len(g),
                 "observed_deal_rate": yy.mean(),
                 "persona_vote_accuracy": float((g["persona_vote"] == yy).mean()),
                 "plain_vote_accuracy": float((g["plain_vote"] == yy).mean()),
                 "difference": float((g["persona_vote"] == yy).mean() - (g["plain_vote"] == yy).mean()),
                 "logistic_accuracy": float((g["logit_choice"] == yy).mean()),
                 "persona_vote_deal_rate": g["persona_vote"].mean(), "plain_vote_deal_rate": g["plain_vote"].mean(),
                 "persona_auc": auc(yy, g["persona_mean_p"]), "plain_auc": auc(yy, g["plain_mean_p"])}
            sub.append(r)
    pd.DataFrame(sub).to_csv(OUT / "subgroups.csv", index=False)

    # ---- per-pitch table
    keep = ["persona_n", "persona_deal_votes", "persona_vote", "persona_mean_p", "persona_sd_p",
            "plain_n", "plain_deal_votes", "plain_vote", "plain_mean_p", "plain_sd_p",
            "logit_p", "logit_choice", "got_deal", "company_group", "season", "description_length"]
    pp[keep].reset_index().assign(producer=PRODUCER).to_csv(OUT / "panel_pitch.csv", index=False)

    # ---- memory probes
    mem = read_jsonl(MEM / "calls.jsonl")
    mreq = read_jsonl(MEM / "requests.jsonl")
    mrows = []
    for r in mem:
        resp = r.get("response") or {}
        reason = str(resp.get("reason", ""))
        mrows.append({"pitch_id": r["pitch_id"], "stage": r["stage"], "status": r["status"], "attempt": r["attempt"],
                      "model": r["model"], "protocol_hash_frozen": r.get("protocol_hash") == EXPECTED_PROTOCOL,
                      "company_named": resp.get("company_name") is not None,
                      "known_outcome": resp.get("known_outcome"),
                      "reason_mentions_p_deal_or_forecast": ("p_deal" in reason) or ("decision=" in reason)})
    md = pd.DataFrame(mrows)
    md["in_locked_sample"] = md["pitch_id"].isin(locked)
    md["in_secondary_subset"] = md["pitch_id"].map(lab["secondary"].astype(str).str.lower() == "true")
    md = md.join(pp[["persona_vote", "plain_vote", "got_deal"]], on="pitch_id")
    mem_sum = {
        "producer": PRODUCER,
        "blind_probe_records": len(md), "request_records": len(mreq),
        "stages": md["stage"].value_counts().to_dict(), "status": md["status"].value_counts().to_dict(),
        "all_in_locked_sample": bool(md["in_locked_sample"].all()),
        "all_in_preselected_subset": bool(md["in_secondary_subset"].all()),
        "preselected_subset_in_locked_sample": int((pp["memory_subset"] == "in memory subset").sum()),
        "company_named": int(md["company_named"].sum()),
        "known_outcome_non_null": int(md["known_outcome"].notna().sum()),
        "reasons_that_mention_p_deal_or_decision": int(md["reason_mentions_p_deal_or_forecast"].sum()),
        "named_probe_records": int((md["stage"] == "recall_named").sum()),
        "named_probe_planned_eligible_from_dry_run": json.loads((ROOT / "results/dry_run_memory.json").read_text()).get("named_probe"),
        "recall_vs_accuracy_association": "not estimable: no company recognised in the blind probe",
        "persona_vote_accuracy_on_probe_pitches": float((md["persona_vote"] == md["got_deal"]).mean()),
        "plain_vote_accuracy_on_probe_pitches": float((md["plain_vote"] == md["got_deal"]).mean()),
    }
    (OUT / "memory_summary.json").write_text(json.dumps(mem_sum, indent=2, default=str) + "\n")

    # ---- flow and manifest
    pd.DataFrame(flow, columns=["step", "rows", "reason"]).assign(producer=PRODUCER).to_csv(OUT / "sample_flow.csv", index=False)
    manifest["n_analysed_pitches"] = len(pp)
    manifest["n_company_clusters"] = int(pp["company_group"].nunique())
    manifest["bootstrap"] = {"reps": B, "seed": SEED, "level": LEVEL, "unit": "company_group", "type": "percentile"}
    manifest["outputs"] = sorted(p.name for p in OUT.iterdir())
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str) + "\n")
    print(mt[["system", "accuracy", "accuracy_ci_low", "accuracy_ci_high", "balanced_accuracy", "auc", "brier"]].to_string())
    print(pc[pc.metric == "accuracy"][["comparison", "difference", "ci_low", "ci_high"]].to_string())


if __name__ == "__main__":
    main()
