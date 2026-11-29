"""Check that every result number quoted in README.md matches the results/ files.

Usage: uv run python tools/check_readme_numbers.py
Writes nothing; prints one line per check and exits 1 on any mismatch.
AGENTS.md: "Do not hand-type numbers into text; read them from the output files."
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
readme = ROOT.joinpath("README.md").read_text().replace("−", "-")
R = ROOT / "results"
metrics = pd.read_csv(R / "analysis/metrics.csv").set_index("predictor")
paired = pd.read_csv(R / "analysis/paired_comparisons.csv")
status = json.loads((R / "analysis/analysis_status.json").read_text())
audit = json.loads((R / "audit.json").read_text())
prep = json.loads((R / "preparation_checks.json").read_text())
memory = pd.read_csv(R / "analysis/memory_probes.csv")
run2 = pd.read_csv(R / "run2/metrics.csv")
run2_head = (R / "run2/headline.md").read_text()


def pair(candidate, reference):
    return paired[(paired.candidate == candidate) & (paired.reference == reference)].iloc[0]


p = pair("persona_vote", "plain_vote")
s = pair("persona_mean", "plain_mean")
pm = pair("persona_vote", "baseline_majority")
qm = pair("plain_vote", "baseline_majority")
single = metrics.loc[[i for i in metrics.index if i.startswith(("persona_", "plain_")) and
                      not i.endswith(("_vote", "_mean"))]]
f3 = lambda x: f"{x:.3f}"
sub = pd.read_csv(R / "analysis/subgroups.csv", dtype=str)
short_n = sub[(sub.subgroup == "short_description_le3_words") & (sub.value.str.lower() == "true")].n.iloc[0]
checks = {
    "dataset rows": (str(prep["n_rows"]), "1274 pitches"),
    "train": (str(prep["split_counts"]["train"]), "train: 1064"),
    "evaluation": (str(prep["split_counts"]["evaluation"]), "evaluation: 200"),
    "empty descriptions": (str(prep["empty_descriptions"]), "69 became empty"),
    "names left": (str(prep["remaining_name_matches"]), "In 8 the"),
    "persona acc": (f3(metrics.loc["persona_vote", "accuracy"]), "| Persona panel (majority of 5) | 0.390"),
    "plain acc": (f3(metrics.loc["plain_vote", "accuracy"]), "| Plain panel (majority of 5) | 0.400"),
    "difference": (f3(p.accuracy_difference), "**-0.010**"),
    "ci": (f"{p.ci_low:.3f} to {p.ci_high:.3f}", "95% CI -0.045 to 0.025"),
    "discordant": (f"{p.candidate_only_correct + p.reference_only_correct}", "only 12 of 200"),
    "persona only": (str(p.candidate_only_correct), "persona panel is right\n  on 5"),
    "mcnemar": (f3(p.mcnemar_exact_p), "p = 0.774"),
    "secondary": (f"{s.accuracy_difference:.3f}, with a CI from {s.ci_low:.3f} to\n  {s.ci_high:.3f}", None),
    "sd persona": (f3(status["mean_within_pitch_sd"]["persona"]), "0.021 for the"),
    "sd plain": (f3(status["mean_within_pitch_sd"]["plain"]), "0.017 for the plain"),
    "deal rate": (f3(metrics.loc["baseline_majority", "accuracy"]), "deal rate is 0.605"),
    "logistic": (f3(metrics.loc["baseline_logistic", "accuracy"]), "| Logistic baseline | 0.570"),
    "auc persona": (f3(metrics.loc["persona_vote", "auc"]), "| 0.480 | 0.465 |"),
    "auc plain": (f3(metrics.loc["plain_vote", "auc"]), "| 0.482 | 0.479 |"),
    "persona deals": (f"{metrics.loc['persona_vote', 'true_deal']} / {metrics.loc['persona_vote', 'false_deal']}", "| 6 / 7 |"),
    "plain deals": (f"{metrics.loc['plain_vote', 'true_deal']} / {metrics.loc['plain_vote', 'false_deal']}", "| 11 / 10 |"),
    "vs majority persona": (f"{pm.accuracy_difference:.3f} for the personas\n  (CI {pm.ci_low:.3f} to {pm.ci_high:.3f})", None),
    "vs majority plain": (f"{qm.accuracy_difference:.3f} for the plain panel (CI {qm.ci_low:.3f} to {qm.ci_high:.3f})", None),
    "real deals": (str(metrics.loc["persona_vote", ["true_deal", "false_no_deal"]].sum()), "of the 121 real"),
    "p half": (str(status["decision_consistency"]["p_exactly_half"]), "happened 267 times"),
    "contradictions": (str(status["decision_consistency"]["decision_contradicts_probability"]), None if status["decision_consistency"]["decision_contradicts_probability"] == 0 else "x"),
    "max p 0.50": (str("maximum single-call p_deal: persona 0.50, plain 0.50" in run2_head), None),
    "single auc < 0.5": (str(bool((single.loc[[i for i in single.index if not i.endswith("_dec")], "auc"] < 0.5).all())), None),
    "single acc range": (f"{single.accuracy.min():.3f} to {single.accuracy.max():.3f}", None),
    "blind named": (str(int(memory.blind_company_given.sum())), None),
    "named run": (str(int(memory.named_probe_run.sum())), "28 pitches"),
    "named outcomes": (str(int(memory.named_outcome.notna().sum())), "on 2 it gave"),
    "named right": (str(int(memory.named_outcome_correct.fillna(False).astype(bool).sum())), "(1 right, 1 wrong)"),
    "no named probe": (str(int((~memory.named_probe_run).sum())), "22 of the 50"),
    "short descriptions": (short_n, "112 of the 200"),
    "audit": (audit["status"], "**pass**"),
    "audit discrepancies": (str(len(audit["discrepancies"])), "0 discrepancies"),
    "run2 logistic": (f3(run2.set_index("system").loc["baseline_logistic", "accuracy"]), "accuracy 0.610 in run 2"),
}
ea = ROOT.joinpath("docs/error-analysis.md").read_text().replace("−", "-")
plain4 = metrics.loc["plain_4_dec", "auc"]
ea_checks = {
    "EA deals found": (f"{metrics.loc['persona_vote', 'true_deal']} of the {metrics.loc['persona_vote', ['true_deal', 'false_no_deal']].sum()} real deals", None),
    "EA p half": (f"{status['decision_consistency']['p_exactly_half']} of 2000", None),
    "EA short": (f"{short_n} of the 200", None),
    "EA sd": (f"{f3(status['mean_within_pitch_sd']['persona'])} for the personas and {f3(status['mean_within_pitch_sd']['plain'])}", None),
    "EA discordant": (f"only {p.candidate_only_correct + p.reference_only_correct} of 200", None),
    "EA plain4 auc": (f3(plain4), None),
    "EA named": (f"On {int(memory.named_outcome.notna().sum())} of the {int(memory.named_probe_run.sum())} named", None),
    "EA blind p_deal": (str("reasons that slip into p_deal/decision language: 11" in run2_head), None),
    "EA run2 logistic": (f"{f3(metrics.loc['baseline_logistic', 'accuracy'])} in run 1 and {f3(run2.set_index('system').loc['baseline_logistic', 'accuracy'])} in run 2", None),
}
fail = 0
for name, (value, _) in ea_checks.items():
    ok = value == "True" if name == "EA blind p_deal" else value in ea.replace("\n", " ")
    fail += not ok
    print(("OK  " if ok else "FAIL") + f" {name}: {value!r}")
for name, (value, snippet) in checks.items():
    if name == "single auc < 0.5":
        ok = value == "True"
    elif name == "contradictions":
        ok = value == "0" and "No\n  decision contradicted" in readme
    elif name == "max p 0.50":
        ok = value == "True" and "above 0.50" in readme
    elif name == "blind named":
        ok = value == "0"
    elif snippet is None:
        ok = value.replace("−", "-") in readme
    else:
        ok = snippet in readme and value in snippet
    fail += not ok
    print(("OK  " if ok else "FAIL") + f" {name}: {value!r}")
print("all match" if not fail else f"{fail} mismatch(es)")
sys.exit(1 if fail else 0)
