"""Run 2: side-by-side with run 1 (written AFTER run 2 results; run 2 results are not changed).

Reads results/run2/{metrics,paired_comparisons,panel_pitch}.csv and run 1's
results/analysis/{metrics,paired_comparisons}.csv. Writes results/run2/comparison_run1.csv.
Also a diagnostic: AUC of the mean p_deal after rounding to 1e-9, to test whether
floating-point noise in the means breaks exact ties.
Run: uv run --no-sync --offline python -B run2/03_compare_run1.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
R2, R1 = ROOT / "results/run2", ROOT / "results/analysis"
PRODUCER = "run2/03_compare_run1.py"


def auc(y, s):
    y, s = np.asarray(y), np.asarray(s, float)
    r = pd.Series(s).rank(method="average").to_numpy()
    n1, n0 = (y == 1).sum(), (y == 0).sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main():
    m2 = pd.read_csv(R2 / "metrics.csv").set_index("system")
    m1 = pd.read_csv(R1 / "metrics.csv").set_index("predictor")
    p2 = pd.read_csv(R2 / "paired_comparisons.csv")
    p1 = pd.read_csv(R1 / "paired_comparisons.csv")
    pp = pd.read_csv(R2 / "panel_pitch.csv")
    y = pp["got_deal"].to_numpy()
    rows = []

    def add(item, v2, v1, note):
        rows.append({"producer": PRODUCER, "item": item, "run2": v2, "run1": v1,
                     "difference_run2_minus_run1": (v2 - v1) if pd.notna(v2) and pd.notna(v1) else np.nan,
                     "agree_to_1e-9": bool(pd.notna(v2) and pd.notna(v1) and abs(v2 - v1) < 1e-9), "note": note})

    sysmap = {"persona_vote": "persona_vote", "plain_vote": "plain_vote", "persona_meanp>=0.5": "persona_mean",
              "plain_meanp>=0.5": "plain_mean", "baseline_majority": "baseline_majority",
              "baseline_logistic": "baseline_logistic"}
    for s2, s1 in sysmap.items():
        for k in ["accuracy", "balanced_accuracy", "auc", "brier"]:
            add(f"{s2} {k}", m2.loc[s2, k], m1.loc[s1, k], "")
        add(f"{s2} predicted deals", m2.loc[s2, "tp"] + m2.loc[s2, "fp"], m1.loc[s1, "true_deal"] + m1.loc[s1, "false_deal"], "")
    # run 1's AUC/Brier score for vote rows, recomputed in run 2's data
    for panel in ["persona", "plain"]:
        add(f"{panel}_vote AUC with deal-vote count as score", auc(y, pp[f"{panel}_deal_votes"]), m1.loc[f"{panel}_vote", "auc"],
            "run 2 table uses mean p_deal as the vote rows' score")
        add(f"{panel}_vote Brier on the 0/1 vote", float(np.mean((pp[f"{panel}_vote"] - y) ** 2)), m1.loc[f"{panel}_vote", "brier"],
            "run 2 table uses mean p_deal as the vote rows' score")
        add(f"{panel}_vote Brier on deal-vote share (votes/5)", float(np.mean((pp[f"{panel}_deal_votes"] / 5 - y) ** 2)),
            m1.loc[f"{panel}_vote", "brier"], "hypothesis for run 1's vote-row Brier")
        add(f"{panel} mean p_deal AUC, means rounded to 1e-9", auc(y, pp[f"{panel}_mean_p"].round(9)), m1.loc[f"{panel}_mean", "auc"],
            "diagnostic: floating-point noise in averaged p_deal can split exact ties")
    # paired comparisons
    key2 = {("persona_vote", "plain_vote"): "persona_vote minus plain_vote",
            ("persona_mean", "plain_mean"): "persona_meanp>=0.5 minus plain_meanp>=0.5",
            ("persona_vote", "baseline_majority"): "persona_vote minus baseline_majority",
            ("plain_vote", "baseline_majority"): "plain_vote minus baseline_majority",
            ("persona_mean", "baseline_logistic"): None, ("plain_mean", "baseline_logistic"): None}
    acc2 = p2[p2.metric == "accuracy"].set_index("comparison")
    for _, r in p1.iterrows():
        k = key2.get((r.candidate, r.reference))
        label = f"{r.candidate} minus {r.reference}"
        if k is None:
            note = "run 2 compares the vote (not the mean rule) with its own logistic baseline"
            alt = f"{r.candidate.replace('_mean', '_vote')} minus baseline_logistic"
            for col, c1 in [("difference", "accuracy_difference"), ("ci_low", "ci_low"), ("ci_high", "ci_high")]:
                add(f"{label} {col} (run2: {alt})", acc2.loc[alt, col], r[c1], note)
            continue
        for col, c1 in [("difference", "accuracy_difference"), ("ci_low", "ci_low"), ("ci_high", "ci_high"),
                        ("mcnemar_exact_p", "mcnemar_exact_p")]:
            add(f"{label} {col}", acc2.loc[k, col], r[c1], "")
    out = pd.DataFrame(rows)
    out.to_csv(R2 / "comparison_run1.csv", index=False)
    print(out.drop(columns="producer").to_string())


if __name__ == "__main__":
    main()
