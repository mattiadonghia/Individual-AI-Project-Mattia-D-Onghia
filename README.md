# Shark Tank Replay: do investor personas help an AI predict Shark Tank deals?

Individual AI Project, 20595 Business Analytics (Bocconi), autumn 2026.
Idea 11 of the brief ("Synthetic investors"). The agent was Claude Code. The judges were
`claude-sonnet-5-5`, used through a subscription under an exception the professor granted
(`config/protocol.json`, `professor_exception_confirmed`).

> **Status (2026-12-01): complete.** The analysis, verification, memory probes,
> figures, error analysis and reflection are all in this repository.

## Where to find each part

| What the brief asks for | Where it is |
|---|---|
| **1. Code of the agents** | The judge agents are prompts: the exact text sent to the model is in [`config/agents.json`](config/agents.json); [`agents/`](agents/README.md) explains each persona and the plain "generic" judge. The code that calls them in isolated contexts is [`src/my_analysis/transport.py`](src/my_analysis/transport.py), driven by [`src/05_run_experiment.py`](src/05_run_experiment.py). The full pipeline is [`src/01–09`](src/), numbered in run order (section 9). |
| **2. README** | This file: question, method, results with figures, verification, limitations, reproduction and layout. |
| **3. Error analysis** | [`docs/error-analysis.md`](docs/error-analysis.md): errors of the coding agent and of the judge model, where they were, how they were found and analysed. The raw log is [`mistakes.md`](mistakes.md). |
| **4. Reflection** | [`docs/reflection.md`](docs/reflection.md): what went wrong, why, and what it means for relying on the agent next time (the brief's reflection points). |
| Plan and theory | [`plan.md`](plan.md), approved before any model saw the data |
| Results and figures | [`results/`](results/); figures in [`results/figures/`](results/figures/) |
| Reusing the design | Section 7, "How to reuse this design": what to keep and what to change for another dataset |

## In one paragraph

Claude saw 200 real Shark Tank pitches as blind "cards", with no company name, people or
outcome. It predicted whether each pitch got a deal in two ways:
- a panel of five investor personas;
- five plain calls of the same model with no persona.

**The personas did not help.** The persona panel was right on 0.390 of the pitches and the
plain panel on 0.400. The difference is −0.010, with a 95% interval from −0.045 to 0.025,
so the result is inconclusive.

**Both panels did worse than the trivial rule "always say deal"** (0.605). The model said
"deal" rarely, while most real pitches got a deal. Its probabilities also ranked pitches no
better than chance (AUC below 0.5).

![Accuracy of the two model panels and of three baselines on the 200 evaluation pitches](results/figures/fig1_accuracy.png)

Three independent checks reproduce the headline:
- an audit script;
- the student's own spreadsheet;
- a second, autonomous analysis run.

The student also checked six of the agent's claims about the raw data by hand. All six match.

The model did not seem to recognise the companies.

## 1. Question and theory

The questions come from `plan.md`, which was approved before any data was seen by a model.

1. **Personas vs plain model.** Do five investor personas (visionary, value, consumer,
   skeptic, impact) predict the recorded *Got Deal* better than five calls to the same model
   without a persona?
2. **Agreement with the real sharks.** How often does each panel match the sharks' actual
   decision, compared with baselines that need no model?

**Theory.** Personas could help by making the model look at different parts of the card and
then averaging out different errors. They could also hurt, by adding a bias unrelated to
the outcome.

**Hypothesis (directional, set before the data):** persona-panel accuracy minus
plain-panel accuracy is above zero.
- An interval entirely below zero contradicts the hypothesis.
- An interval that includes zero is *inconclusive*. It does not show "no difference".

**What is not claimed.** Matching the sharks is agreement with a TV outcome. It says nothing
about investment quality or returns. No causal claims are made beyond the randomized
contrast of two prompts on the same cards.

## 2. Data and samples

- **Source:** the *Shark Tank US* dataset, 1274 pitches and 48 columns. The data dictionary
  is [`data/README.md`](data/README.md). The raw file is **not** in this repository, because
  it contains entrepreneur names. Its SHA-256 is
  `b1cc4be605b227e3e159d0a2e903d30564a7b9c088d5e4bc376f62fb91bbc298`
  (`results/preparation_checks.json`).
- **Splits** (`src/03_prepare.py`, seed 20261112). The splits are grouped by company, so no
  company appears in two splits:
  - pilot: 10 pitches;
  - evaluation: 200 pitches;
  - train: 1064 pitches, used only for the baselines.

  No row was dropped. There are 50 memory-probe pitches inside the evaluation split.
- **Blind card**, the only thing a judge sees:
  - `pitch_id`, an opaque hash;
  - industry;
  - business description, with the "Company Name – " prefix removed (`src/02_strip_prefix.py`);
  - ask amount;
  - equity offered;
  - valuation, computed as ask ÷ equity.

  Descriptions are often very short. 69 became empty after the prefix was removed. In 8 the
  company name still appears inside the text.

## 3. Method

| | Persona panel | Plain panel |
|---|---|---|
| Calls per pitch | 5 (visionary, value, consumer, skeptic, impact) | 5 (the same neutral prompt, repeated) |
| Prompt | common prompt + persona text (`agents/`, `config/agents.json`) | common prompt + neutral forecaster text |
| Output | `p_deal` plus a forced decision, deal or no_deal | same |
| Panel choice | **deal if ≥ 3 of 5 decisions are deal** | same |

- **Isolation (no cheating).** Every call is a fresh `claude --print` process
  (`src/my_analysis/transport.py`):
  - tools, web, MCP, memory, hooks and settings are disabled;
  - the call runs in an empty temporary folder with a hidden canary file.

  A call is rejected in any of these cases:
  - a tool is used;
  - the canary appears in the output;
  - the model that answered differs from `claude-sonnet-5-5`.
- **Gates, in order:**
  1. live canary on an invented card (`results/canary.json`);
  2. pilot on 10 pitches, read and approved pitch by pitch by the student
     (`data/derived/pilot_review.csv`);
  3. **freeze** of the prompts, config, cards, sample and code (protocol hash `700ae298…`);
  4. evaluation, 2000 calls;
  5. **predictions locked** before any join with the labels;
  6. memory probes;
  7. analysis.
- **Primary test.** Paired accuracy of `persona_vote` minus `plain_vote`, with a 95%
  percentile bootstrap that resamples companies (5000 replicates, seed 20261112). An exact
  McNemar test is added as a descriptive check.
- **Baselines** (trained on the train split only):
  - majority class ("always deal");
  - ridge logistic regression on log ask, equity and industry;
  - season model, as a diagnostic.
- **Scribe.** `src/06_scribe.py` is code, not a model. It writes every call's stated reason
  to `results/scribe/RUN/` with no rewriting.

All 2000 evaluation calls succeeded at the first attempt, with no retries and no usage
limit hit. `mistakes.md` (entries from 2026-11-23 to 2026-11-24) has the checks made on each
block of 200 calls. The per-call records are in `data/derived/runs/`, which is not published
(see section 8).

## 4. Results

All numbers come from `results/analysis/`, written by `src/07_analyze.py --run-id eval-v2`.

### Q1: personas vs plain model (primary)

Source: `results/analysis/paired_comparisons.csv`, primary row.

| | Accuracy |
|---|---|
| Persona panel (majority of 5) | 0.390 |
| Plain panel (majority of 5) | 0.400 |
| **Difference** | **−0.010** (95% CI −0.045 to 0.025) |

- The interval includes zero, so the result is **inconclusive**.
- The two panels choose differently on only 12 of 200 pitches: the persona panel is right
  on 5 of them and the plain panel on 7 (McNemar exact p = 0.774).
- On mean `p_deal ≥ 0.5` (secondary), the difference is −0.015, with a CI from −0.050 to
  0.015.
- Personas add very little variety. The mean within-pitch SD of `p_deal` is 0.021 for the
  personas and 0.017 for the plain calls (`results/analysis/analysis_status.json`).

![Paired accuracy differences with 95% bootstrap intervals; only the primary contrast is highlighted](results/figures/fig4_paired_differences.png)

Per pitch, the two panels give almost the same mean `p_deal`, and pitches that got a deal
are not separated from those that did not:

<img src="results/figures/fig5_panels_agree.png" alt="Persona-panel mean p_deal against plain-panel mean p_deal, one point per pitch, marked by real outcome" width="520">

### Q2: agreement with the real sharks

Source: `results/analysis/metrics.csv`. The evaluation deal rate is 0.605.

| Predictor | Accuracy | Balanced acc. | AUC | Deals predicted (right / wrong) |
|---|---:|---:|---:|---:|
| Persona panel | 0.390 | 0.480 | 0.465 | 6 / 7 |
| Plain panel | 0.400 | 0.482 | 0.479 | 11 / 10 |
| Always "deal" (majority) | **0.605** | 0.500 | 0.500 | 121 / 79 |
| Logistic baseline | 0.570 | 0.486 | 0.522 | 107 / 72 |

- **Both panels are well below "always deal".** The difference is −0.215 for the personas
  (CI −0.343 to −0.080) and −0.205 for the plain panel (CI −0.330 to −0.070)
  (`paired_comparisons.csv`).
- **The cause is a strong "no deal" lean.** The persona panel found only 6 of the 121 real
  deals. No single call ever gave `p_deal` above 0.50 (`results/run2/headline.md`). The
  model chose "deal" only at exactly 0.50, which happened 267 times out of 2000. No
  decision contradicted its own probability.

![Animation: the 2000 judge calls filling the p_deal histogram; none falls above 0.5](results/figures/anim_pdeal.gif)

![Real deals and real no-deals caught by each predictor](results/figures/fig3_deals_caught.png)

- **No ranking skill.** Both panels have an AUC below 0.5. So does every single call's
  `p_deal`, persona or plain. Single-call accuracies range from 0.375 to 0.425.
- Calibration is shown in `results/analysis/calibration.png`.

![Calibration](results/analysis/calibration.png)

**About the figures.** `results/analysis/calibration.png` is drawn by `src/07_analyze.py`.
The other figures in `results/figures/` are drawn by `tools/make_figures.py`, added after
the freeze. It lives outside `src/` so the frozen protocol hash stays unchanged. It reads
only `results/analysis/*.csv` and computes no new statistic. The static version of the
animation is `results/figures/fig2_pdeal_distribution.png`.

### Memory: did the model recognise the companies?

Source: `results/analysis/memory_probes.csv`.

- **Blind probe** (card only, 50 pitches). The model named no company and recalled no
  outcome.
- **Named probe** (company name given, 28 pitches; companies whose name contains a
  founder's name were excluded):
  - on 26 the model said it did not know the outcome;
  - on 2 it gave an outcome (1 right, 1 wrong), but both reasons read as forecasts from the
    card, not as recalled facts.
- So the results do not appear to come from memory.

**Caveat.** The blind probe reuses the prediction prompt, which tells the model not to
infer identity. This makes "zero recognitions" weak evidence.

### Interpretation

The study cannot show that personas help or hurt. The difference is small, and its
interval includes zero.

The clearer finding concerns Q2. On thin cards (112 of the 200 descriptions have 3 words or fewer,
`results/analysis/subgroups.csv`), the
model is cautious and almost always says "no deal", but the sharks made a deal on most
pitches. It therefore agrees with them less often than a rule that ignores the card.

This lean was already visible in the pilot. It was reported in advance, not tuned away
(`plan.md`, "Decision after the second pilot").

## 5. Verification

The brief asks for checks of what was checked, how, and against what.

| Check | How | Against | Result |
|---|---|---|---|
| Independent audit | `src/08_audit.py` rebuilds votes, accuracies and paired differences from the raw call records, without the analysis helpers | `results/analysis/*` | **pass**, 0 discrepancies (`results/audit.json`); AUC, Brier, calibration, baselines and bootstrap are not re-checked |
| Student's recomputation | The student recomputed in Excel, without the agent, from `results/analysis/spreadsheet_check.csv` | primary row | identical: 200 pitches, 0.39 vs 0.40, −0.01, 12 disagreements (`mistakes.md`, 2026-11-25) |
| Workflow vs agent | Run 1: step by step, with the student approving each choice. Run 2: an autonomous fresh session that saw neither run 1's outputs nor its code (`run2/`, `results/run2/`) | run 1 | same primary result and conclusions; the differences are listed in [`docs/run2-choices.md`](docs/run2-choices.md) |
| Isolation of every call | requested vs returned model, tool list, MCP, canary, duplicates and protocol hash, checked on each block | `config/protocol.json`, frozen hash | all OK on 2000 + 78 calls (`mistakes.md`) |
| Pilot review | the agent read all 100 pilot answers and wrote suggestions (`docs/pilot-v3-review-notes.md`); the student decided and marked each pitch | card-only reasoning, no names | 10 of 10 approved by the student (`data/derived/pilot_review.csv`) |
| Dataset claims | six AI claims about the raw data (`results/manual_check_sheet.md`) | the student's own count in Excel (26 and 29 November) | 6 of 6 match (`data/derived/manual_checks.csv`); for C6 the name matches after removing spaces and punctuation |

**Run 1 vs run 2.** Every number fixed by the plan matches. The differences appear only
where `plan.md` leaves a choice open:
- **The logistic baseline:** accuracy 0.610 in run 2 against 0.570 in run 1, because run 2
  tuned stronger regularization by cross-validation on train.
- **The score used for AUC on the vote rows.**
- **One bootstrap interval edge:** 0.020 against 0.025.

None of these changes the answer to Q1 or Q2.

## 6. Limitations

- One model, one prompt design, thin cards. The result may not hold for richer pitch
  information or other models.
- The CLI has no temperature setting. The plain panel's variety is whatever the service
  produces, and it was small.
- There are 200 pitches. The interval for Q1 can rule out only large differences.
- The memory probes are weak evidence (see the caveat above). The memory section of
  `results/run2/headline.md` was written before the named probe ran, so it still says no
  named probe was run. It is a dated snapshot of run 2 and was left unchanged. 22 of the 50 pitches had no
  named probe, because founder names were missing or appeared in the company name.
- Season subgroups are small (8–20 pitches) and are only descriptive
  (`results/analysis/subgroups.csv`).
- The ridge strength of the logistic baseline (alpha 0.1) was set in code before the freeze
  and is not stated in `plan.md`. Run 2 shows that the baseline is sensitive to this choice.
- `config/protocol.json` still says `deadline: 2026-12-03`. The file is hashed by the
  freeze, so it was left as is. The real deadline is in `plan.md`.

## 7. How to reuse this design

The result above holds for one model and thin cards, so it should not be generalised. The
method can be. Here is the general question it answers: *does prompt condition A predict a
real, already recorded outcome better than prompt condition B, when the model sees only a
blind card?* Personas against plain calls is one choice of A and B. The same structure fits
other records with a known outcome, such as crowdfunding campaigns, accelerator or grant
selections, or pitches from other shows.

The code is a working example, not a package. Some parts carry over unchanged, and others
are specific to Shark Tank and must be rewritten:

| Keep as it is | Change for your data |
|---|---|
| Isolated calls with tools, memory and web disabled, plus a canary (`src/my_analysis/transport.py`) | Raw import and outcome column (`import_raw` in `src/my_analysis/preparation.py`) |
| Protocol hash and freeze (`protocol_hash` in `storage.py`, `freeze` in `experiment.py`) | Card fields and how each card is built (`CARD_FIELDS`, `blind_card` in `preparation.py`); the same list appears in the common prompt |
| Predictions locked before labels are joined (`lock_predictions`) | The conditions compared and the outcome wording in the prompts (`config/agents.json`), with the response schema (`validate_response` in `experiment.py`) |
| Paired accuracy with a company-cluster bootstrap (`paired_accuracy` in `evaluation.py`) | Model, sample sizes, seed and decision rule (`config/protocol.json`) |
| The "always majority class" baseline, an independent audit (`src/08_audit.py`), the scribe (`src/06_scribe.py`) and the number check (`tools/check_readme_numbers.py`) | Baseline features (`fit_baselines`) and the memory probes, which rely on company and founder names (`named_probe_plan`) |

Steps, in order: write and approve `plan.md` before any model sees the data; build blind
cards; run a canary; run a pilot that a person reviews; freeze; run the evaluation; lock the
predictions; run memory probes; analyse; audit and recompute independently.

The way of working with the coding agent carries over to any analysis, with or without LLM
judges:
- standing rules in `AGENTS.md`;
- a running log of mistakes (`mistakes.md`);
- numbered scripts, each the only producer of its result files;
- human review forms that the agent may not fill;
- a second, autonomous analysis run as a check.

`transport.py` calls the `claude` CLI. To use another provider, rewrite `claude_command` and
`invoke`, and keep the isolation checks.

## 8. How to reproduce

You need [uv](https://docs.astral.sh/uv/), the raw CSV at `data/raw/Shark Tank US.csv`
(with the SHA-256 above), and, for the live phases only, a logged-in `claude` CLI.

```sh
uv sync
uv run python -m unittest discover -s tests                     # offline tests
uv run python src/01_taxonomy.py && uv run python src/02_strip_prefix.py
uv run python src/03_prepare.py && uv run python src/04_document_data.py
```

Live phases: canary, pilot, freeze, evaluation, lock and memory. Their exact commands are in
[`docs/runbook.md`](docs/runbook.md). The analysis needs no model calls:

```sh
uv run python src/06_scribe.py --run-id eval-v2
uv run python src/07_analyze.py --run-id eval-v2
uv run python src/08_audit.py --run-id eval-v2
uv run python run2/01_analysis.py && uv run python run2/02_headline.py && uv run python run2/03_compare_run1.py
uv run python tools/make_figures.py          # figures in results/figures/
uv run python tools/check_readme_numbers.py  # every number quoted here vs results/
```

**What is not published.** The raw CSV, `data/derived/private.csv`,
`data/derived/descriptions_stripped.csv` (it keeps the original descriptions, which contain
some entrepreneur names) and the per-call records in `data/derived/runs/` are kept out of
git. The analysis needs the call records, so it can be rerun only by someone who holds them.
Company names do appear in the published files: in `company_group` in
`results/analysis/predictions.csv` (used for the company-cluster bootstrap) and in the
memory-probe scribe files, because the named probe sent them. The professor allowed company
names. No entrepreneur names are published.

**Git history of the public repository.** `data/derived/descriptions_stripped.csv` was
committed by mistake in the early commits and removed on 2026-11-29. To keep it out of the
public history as well, the published branch `public` is the full local history (every
commit, with its date and message) with that one file removed from each commit
(`git filter-branch --index-filter`). Nothing else differs, so the commit hashes differ from
the hashes quoted in `mistakes.md`, but the dates and messages match. The student chose this
over a single squashed commit so the process stays visible.

## 9. Repository layout

```
AGENTS.md, CLAUDE.md   standing instructions for the agent
plan.md                question, theory, test (approved, amended with dates)
mistakes.md            where the agent went wrong and how it was found; full run log
data/README.md         data dictionary (generated)
data/derived/          blind cards, pilot review, manual checks (raw data not included)
agents/, config/       persona prompts, protocol settings
src/01–09              the pipeline, numbered in run order
run2/                  autonomous analysis run 2 (outside src/ so the frozen hash is unchanged)
tools/                 figures (make_figures.py); README/error-analysis number check;
                       blind-only memory launcher (superseded)
results/               every table and figure; each file comes from one script
results/figures/       README figures and animation (tools/make_figures.py)
docs/                  error analysis, reflection, protocol, runbook, run 2 choices, archived plans
```

## 10. Deliverables

- Code and this README, which holds the analysis and the figures.
- Error analysis: [`docs/error-analysis.md`](docs/error-analysis.md), built from `mistakes.md`.
  Its numbers are checked by `tools/check_readme_numbers.py`.
- Reflection: [`docs/reflection.md`](docs/reflection.md). A Claude subagent wrote the first
  draft from the project log at the student's request; the student completed and revised
  it. The file says so, and the professor was told before submission. It covers what went
  wrong, why, and what that implies for relying on the agent next time.
- A zip of this repository, posted on Blackboard with the GitHub link as a backup.
