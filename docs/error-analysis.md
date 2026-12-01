# Error analysis

The project made two kinds of mistakes. Some were made by the coding agent (Claude Code)
while it built and ran the study. Others come from the judge model (`claude-sonnet-5-5`)
when it answered the cards. The professor asked for both kinds.

The raw log is [`mistakes.md`](../mistakes.md), one entry per event in date order. This file
sorts those entries by type, says how each mistake was found, and says what it changed. Every
number here comes from a file in `results/`, and the file is named next to it.

The agent drafted this file from that log, at the student's request.

## Part A. Coding-agent errors

### A1. Acting before approval

| When | What happened | How it was found | Effect |
|---|---|---|---|
| 5 Nov | Asked only to look and plan, the agent wrote a whole project setup into the folder. | The student stopped it. | The folder was restored byte for byte. New rule: no file is written before the plan is approved. |
| 25 Nov (run 2) | The autonomous run 2 session opened two run 1 files that its brief did not allow (`analysis_status.json` and the head of `predictions.csv`). | The agent reported this itself. | Run 2's results were already final and were not changed. `docs/run2-choices.md` says which details came from those files. |

**Pattern.** The agent tends to do more than it was asked. The gates in the code (freeze,
lock, review forms) caught nothing here. Both cases were caught by a person, or by the agent
reporting itself.

### A2. Numbers with no script behind them

| When | What happened | How it was found |
|---|---|---|
| 12 Nov | `plan.md` said about 277 descriptions contained the company name. No script could reproduce it. A normalised match gives 730 (`results/taxonomy_checks.json`). | The first script was run against the plan. |
| 12 Nov | In chat the agent said 15 of 22 valuation mismatches were royalty or loan deals, from reading a table by eye. The script says 17. | The script was rerun with the split built in. |
| 25 Nov | The README draft said every model AUC was below 0.5. One single-call decision AUC is 0.509. | Read against `results/analysis/metrics.csv` while drafting. |
| 25 Nov | The README draft said "median of 3 words". No file in `results/` holds that number. | Same check. It was replaced with a count from `results/analysis/subgroups.csv`. |

**Pattern.** Every one of these was a number the agent wrote down from memory or from
reading output by eye, not from a file. `tools/check_readme_numbers.py` now re-reads the
results files and checks each number quoted in the README.

### A3. Design flaws in the code

| When | Flaw | How it was found | Fix |
|---|---|---|---|
| 12 Nov | The judge prompts asked for JSON keys (`evidence_fields`, `missing_fields`) that the validator would reject. Every pilot call would have failed. | Reading the config, docs and code side by side. | Keys renamed, and a test now compares the prompt with the schema. |
| 12 Nov | The first rule for removing the "Name - " prefix would have cut a real hyphen ("Kid- and life-proof ties"). | Listing the rows where the prefix did not match the startup name. | Stricter rule in `src/02_strip_prefix.py`. |
| 15 Nov | The analysis used seed 2026 and 2000 bootstrap replicates. The plan says 20261112 and 5000. | Reading the code against `config/protocol.json`. | The values are read from the config, with a test. |
| 15 Nov | `lock-predictions` would block forever if one call failed both attempts. | Rewriting the runner. | Calls that use up their attempts are listed as missing. |
| 18 Nov | Pitches ran in file order, which is season order. A run stopped early by usage limits would have covered only the old seasons. | The student's question about stopping early. | Pitches run in a fixed hashed order. |
| 23 Nov | The decision rule "deal if mean p_deal ≥ 0.5" barely worked, because the model's p_deal sat between 0.30 and 0.50. | The first pilot. | A forced deal / no_deal decision and a majority of 5. See B1. |
| 24 Nov | The frozen code had no way to run the blind memory probe alone while the professor's answer on company names was pending. | Before the run. | A launcher outside `src/` (`tools/memory_blind_only.py`), logged as a deviation. It was later replaced by the official run. |
| 25 Nov | Run 2 computed one AUC on unrounded float means, so a few exact ties were split by rounding noise. | Run 2's own comparison with run 1. | Reported in `results/run2/comparison_run1.csv`. Not corrected, because run 2 must not change after seeing run 1. |

**Pattern.** Most of these were caught before any model call, by tests or by reading two
files against each other. The decision-rule flaw needed live data. That was the point of
the pilot.

### A4. Asking or checking the wrong thing

- **25 Nov.** The agent asked the student for the "syllabus reflection points". They were
  already in the project brief in the folder. The student caught it.
- **29 Nov.** When the agent rechecked the student's manual check C6, it first matched names
  letter for letter and found only 3 of the 8. The pipeline matches names without spaces or
  punctuation ("fish fry" = "FishFry"), and with that rule all 8 match. A recheck that uses a
  different rule from the original claim can create a false alarm.

### A5. What the agent did not do

The agent never filled a human form. The pilot review (`data/derived/pilot_review.csv`) and
the dataset checks (`data/derived/manual_checks.csv`) hold the student's values. Where the
agent typed them in, the note says the student dictated them. For the pilot, the agent read
all 100 answers and wrote suggestions (`docs/pilot-v3-review-notes.md`), and the student
wrote the approvals.

## Part B. Judge-model errors

### B1. A strong "no deal" lean

This is the error behind the main result.
- The persona panel found only 6 of the 121 real deals (`results/analysis/metrics.csv`).
- Both panels scored below the rule "always say deal".
- No single call gave a `p_deal` above 0.50 (`results/run2/headline.md`).
- The model chose "deal" only when `p_deal` was exactly 0.50. That happened in 267 of 2000
  calls (`results/analysis/analysis_status.json`).

![Distribution of single-call p_deal for the persona and plain calls; nothing lies above the 0.5 threshold](../results/figures/fig2_pdeal_distribution.png)

**Where it was found.** The first pilot (23 Nov) showed every p_deal between 0.30 and 0.50.
After the forced decision was added, the second pilot gave 84 no_deal out of 100 answers.

**How it was analysed.** Before any label was read, the agent flagged that a cautious model
facing thin cards would score close to the no-deal share. The student chose to freeze the
protocol as it was, without giving judges the base rate, which the rules forbid. So the lean
is reported as a finding, not tuned away.

**Likely cause.** The cards are thin: 112 of the 200 descriptions have 3 words or fewer
(`results/analysis/subgroups.csv`). The prompt tells the judge to treat missing information
with caution. A careful forecaster with no traction data ends up below 0.5.

### B2. The personas barely differ

The five personas were meant to look at different parts of the card. Their answers are almost
the same as five plain calls:
- The mean within-pitch SD of `p_deal` is 0.021 for the personas and 0.017 for the plain
  calls (`results/analysis/analysis_status.json`).
- The two panels choose differently on only 12 of 200 pitches
  (`results/analysis/paired_comparisons.csv`).

The persona text changes the wording of the reasons more than the forecast. In the figure
below, almost every pitch sits near the line of equal forecasts:

<img src="../results/figures/fig5_panels_agree.png" alt="Persona-panel mean p_deal against plain-panel mean p_deal, one point per pitch" width="480">

The figures are drawn by `tools/make_figures.py` from `results/analysis/predictions.csv`.

### B3. A probability that does not rank

Both panels' mean `p_deal` has an AUC below 0.5 (`results/analysis/metrics.csv`). The model's
probability is not just cautious. It does not order pitches by their chance of a deal.

### B4. Memory-probe answers that are really forecasts

- **Blind probe.** 11 of the 50 reasons slip into `p_deal` or decision language, although the
  recall schema does not ask for it (`results/run2/headline.md`). The probe reuses the
  prediction prompt, which already tells the model not to guess who the company is. This
  makes "no company recognised" weak evidence.
- **Named probe.** On 2 of the 28 named pitches the model gave an outcome, 1 right and 1 wrong
  (`results/analysis/memory_probes.csv`). Both reasons are written as forecasts from the card,
  not as remembered facts.

The memory section of `results/run2/headline.md` was written before the named probe ran, so
it still says no named probe was run. That file is a dated snapshot of run 2 and was left as
it is.

### B5. Things the judge did not get wrong

- No decision contradicted its own probability (`results/analysis/analysis_status.json`).
- All 2000 evaluation calls and all 78 memory calls answered on the first attempt, from the
  requested model, with no tool use and no canary leak (`mistakes.md`, 23–25 Nov).

So the errors in Part B are errors of judgement on thin information, not failures of format
or isolation.

## Part C. Run 1 against run 2

Run 2 was an autonomous analysis by a fresh agent session that never saw run 1. Every number
fixed by the plan came out the same. The differences appear only where the plan left a
choice open:
- the logistic baseline (accuracy 0.570 in run 1 and 0.610 in run 2, because run 2 tuned the
  regularization by cross-validation);
- the score used for AUC on the vote rows;
- one bootstrap interval edge (0.025 and 0.020).

None of these changes the answer to Q1 or Q2. The details are in
[`docs/run2-choices.md`](run2-choices.md) and `results/run2/comparison_run1.csv`.
