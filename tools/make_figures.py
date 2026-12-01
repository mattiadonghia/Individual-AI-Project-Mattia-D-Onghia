"""Draw the README figures from the results files.

Usage: uv run --no-sync --offline python tools/make_figures.py
Reads only results/analysis/*.csv (outputs of src/07_analyze.py); writes results/figures/.
It lives in tools/, not src/, because src/**/*.py is inside the frozen protocol hash
and the protocol froze before these figures were planned. It computes no new
statistic: every value drawn is read from a results file.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "results" / "analysis"
OUT = ROOT / "results" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

# Palette: dataviz reference palette, slots 1-2 validated (validate_palette.js, light mode).
PERSONA, PLAIN, BASE = "#2a78d6", "#eb6834", "#a3a29c"
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.size": 11, "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "text.color": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
})

metrics = pd.read_csv(A / "metrics.csv").set_index("predictor")
paired = pd.read_csv(A / "paired_comparisons.csv")
pred = pd.read_csv(A / "predictions.csv")
PERSONA_COLS = ["persona_visionary", "persona_value", "persona_consumer", "persona_skeptic", "persona_impact"]
PLAIN_COLS = [f"plain_{i}" for i in range(1, 6)]
N = len(pred)


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("wrote", (OUT / name).relative_to(ROOT))


def subtitle(ax, text):
    ax.text(0, 1.02, text, transform=ax.transAxes, color=INK2, fontsize=10, va="bottom")


# 1. Accuracy of every system on the 200 evaluation pitches.
rows = [("Persona panel (majority of 5)", "persona_vote", PERSONA),
        ("Plain panel (majority of 5)", "plain_vote", PLAIN),
        ("Logistic baseline", "baseline_logistic", BASE),
        ("Season baseline", "baseline_season", BASE),
        ('Always say "deal"', "baseline_majority", BASE)]
fig, ax = plt.subplots(figsize=(8, 3.6), layout="constrained")
y = np.arange(len(rows))[::-1]
for yi, (label, key, color) in zip(y, rows):
    acc = metrics.loc[key, "accuracy"]
    ax.barh(yi, acc, height=0.55, color=color)
    ax.text(acc + 0.008, yi, f"{acc:.3f}", va="center", color=INK)
ax.set_yticks(y, [r[0] for r in rows])
ax.set_xlim(0, 0.7)
ax.set_xlabel(f"Accuracy on the {N} evaluation pitches")
ax.grid(axis="y", visible=False)
ax.set_title("Both model panels score below the rule \"always say deal\"", pad=22)
subtitle(ax, "Source: results/analysis/metrics.csv")
save(fig, "fig1_accuracy.png")

# 2. Distribution of single-call p_deal (5 persona + 5 plain calls per pitch).
bins = np.arange(0, 1.0001, 0.05) - 0.025
p_persona = pred[PERSONA_COLS].to_numpy().ravel()
p_plain = pred[PLAIN_COLS].to_numpy().ravel()
fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
h1, _ = np.histogram(p_persona, bins)
h2, _ = np.histogram(p_plain, bins)
centers = (bins[:-1] + bins[1:]) / 2
ax.bar(centers - 0.0105, h1, width=0.019, color=PERSONA, label=f"Persona calls ({len(p_persona)})")
ax.bar(centers + 0.0105, h2, width=0.019, color=PLAIN, label=f"Plain calls ({len(p_plain)})")
ax.axvline(0.5, color=INK2, linestyle="--", linewidth=1.2)
ax.text(0.51, ax.get_ylim()[1] * 0.92, "decision threshold 0.5", color=INK2, fontsize=10)
ax.set_xlim(-0.03, 1.03)
ax.set_xlabel("p_deal given by a single call")
ax.set_ylabel("Number of calls")
ax.legend(frameon=False, loc="upper left")
ax.set_title(f"No single call gave p_deal above {max(p_persona.max(), p_plain.max()):.2f}", pad=22)
subtitle(ax, "Source: results/analysis/predictions.csv (one value per call)")
save(fig, "fig2_pdeal_distribution.png")

# 3. Deals and no-deals found, out of the real ones.
real_deal = int(metrics.loc["persona_vote", ["true_deal", "false_no_deal"]].sum())
real_nodeal = int(metrics.loc["persona_vote", ["true_no_deal", "false_deal"]].sum())
fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), layout="constrained", sharey=True)
for ax, col, total, title in [(axes[0], "true_deal", real_deal, f"Real deals caught (of {real_deal})"),
                              (axes[1], "true_no_deal", real_nodeal, f"Real no-deals caught (of {real_nodeal})")]:
    for yi, (label, key, color) in zip(y, rows):
        v = int(metrics.loc[key, col])
        ax.barh(yi, v, height=0.55, color=color)
        ax.text(v + total * 0.015, yi, str(v), va="center")
    ax.set_xlim(0, total * 1.15)
    ax.set_title(title, fontsize=11)
    ax.grid(axis="y", visible=False)
axes[0].set_yticks(y, [r[0] for r in rows])
fig.suptitle("The panels almost never say \"deal\"", x=0.01, ha="left", fontweight="bold", fontsize=13)
save(fig, "fig3_deals_caught.png")

# 4. Paired accuracy differences with bootstrap 95% CI.
labels = {"persona_vote|plain_vote": "Persona vote − plain vote (primary)",
          "persona_mean|plain_mean": "Persona mean − plain mean",
          "persona_vote|baseline_majority": 'Persona vote − "always deal"',
          "plain_vote|baseline_majority": 'Plain vote − "always deal"',
          "persona_mean|baseline_logistic": "Persona mean − logistic",
          "plain_mean|baseline_logistic": "Plain mean − logistic"}
fig, ax = plt.subplots(figsize=(8, 3.8), layout="constrained")
yy = np.arange(len(paired))[::-1]
for yi, (_, r) in zip(yy, paired.iterrows()):
    color = PERSONA if r.primary else INK2
    ax.plot([r.ci_low, r.ci_high], [yi, yi], color=color, linewidth=2, solid_capstyle="round")
    ax.plot(r.accuracy_difference, yi, "o", color=color, markersize=8, markeredgecolor=SURFACE, markeredgewidth=2)
    ax.text(r.ci_high + 0.012, yi, f"{r.accuracy_difference:+.3f}", va="center", fontsize=10)
ax.axvline(0, color=INK, linewidth=1)
ax.set_yticks(yy, [labels[f"{r.candidate}|{r.reference}"] for _, r in paired.iterrows()])
ax.set_xlim(-0.4, 0.12)
ax.set_xlabel(f"Accuracy difference, 95% CI (paired bootstrap, {int(paired.n_boot.iloc[0])} replicates)")
ax.grid(axis="y", visible=False)
ax.set_title("Personas vs plain: the interval includes zero", pad=22)
subtitle(ax, "Source: results/analysis/paired_comparisons.csv")
save(fig, "fig4_paired_differences.png")

# 5. Persona mean vs plain mean p_deal, per pitch.
fig, ax = plt.subplots(figsize=(6, 5.6), layout="constrained")
for got, color, marker, lab in [(0, BASE, "o", "No deal on the show"), (1, INK, "^", "Deal on the show")]:
    d = pred[pred.got_deal == got]
    ax.scatter(d.plain_mean, d.persona_mean, s=34, color=color, marker=marker,
               edgecolor=SURFACE, linewidth=0.8, label=f"{lab} ({len(d)})", alpha=0.75)
lo = min(pred.plain_mean.min(), pred.persona_mean.min()) - 0.02
hi = max(pred.plain_mean.max(), pred.persona_mean.max()) + 0.02
ax.plot([lo, hi], [lo, hi], color=INK2, linewidth=1, linestyle=":")
ax.set_xlim(lo, hi)
ax.set_ylim(lo, hi)
ax.set_xlabel("Plain panel: mean p_deal")
ax.set_ylabel("Persona panel: mean p_deal")
ax.legend(frameon=False, loc="upper left")
ax.set_title("The two panels give almost the same forecast", pad=22)
subtitle(ax, "One point per pitch; dotted line = equal forecasts")
save(fig, "fig5_panels_agree.png")

# 6. Animation: the 2000 calls fall into the p_deal histogram, in a fixed shuffled order.
calls = np.concatenate([p_persona, p_plain])
order = np.random.default_rng(20261112).permutation(len(calls))
calls = calls[order]
frames = 60
fig, ax = plt.subplots(figsize=(7, 3.8), layout="constrained")
full, _ = np.histogram(calls, bins)
ax.set_xlim(-0.03, 1.03)
ax.set_ylim(0, full.max() * 1.15)
ax.axvline(0.5, color=INK2, linestyle="--", linewidth=1.2)
ax.axvspan(0.5 + 0.025, 1.03, color=GRID, alpha=0.6, linewidth=0)
ax.text(0.76, full.max() * 1.0, "p_deal > 0.5\n(a \"deal\" forecast)", ha="center", color=INK2, fontsize=10)
ax.set_xlabel("p_deal given by a single call")
ax.set_ylabel("Number of calls")
bars = ax.bar(centers, np.zeros_like(full), width=0.04, color=PERSONA)
title = ax.set_title("", pad=10)


def draw(i):
    k = int(len(calls) * min(1, (i + 1) / (frames - 15)))
    h, _ = np.histogram(calls[:k], bins)
    for b, v in zip(bars, h):
        b.set_height(v)
    above = int((calls[:k] > 0.5).sum())
    title.set_text(f"{k} of {len(calls)} judge calls: {above} above 0.5")
    return [*bars, title]


anim = FuncAnimation(fig, draw, frames=frames, blit=False)
anim.save(OUT / "anim_pdeal.gif", writer=PillowWriter(fps=12), dpi=110)
plt.close(fig)
print("wrote", (OUT / "anim_pdeal.gif").relative_to(ROOT))
