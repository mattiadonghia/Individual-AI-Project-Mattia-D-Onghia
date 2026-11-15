# Shark Tank Replay: approved experimental protocol

## Authority and execution status

This document records the design authorized for implementation. Read `plan.md`
first for the original question and project history; its draft status and open
decisions are historical, and this work does not alter that file. The explicit
approved instructions and `config/protocol.json` supply the settings below.
After freezing, `data/derived/frozen_protocol.json` and its referenced immutable
inputs are the authority for the run. Resolve any discrepancy before calls.

Configuration is not evidence of execution. No live predictions, completed
pilot, completed human review, or completed evaluation are claimed here.
Authentication may still be blocked. All sample sizes, call counts, dates and
statistical settings below are design requirements, not measured results.
Empirical quantities must be read from saved `results/` artifacts produced by
numbered scripts; do not copy old exploratory numbers out of `plan.md`.

The prescribed model is `claude-sonnet-5-5`, with medium effort and no automatic
fallback. The teacher's model exception is marked confirmed in configuration.
Access must be subscription-only. This configuration does not control account
billing: the user must disable extra usage in the provider's account settings.
Never read, print, copy, or request credential/key contents. If authentication,
the exact model, or subscription access is unavailable, stop live work and
record the block; do not silently switch model or payment route.

## Question and interpretation

Can a committee of investors with different perspectives predict the historical
`Got Deal` outcome, and does a debate improve prediction over averaging their
independent forecasts? Predict an observed television-pitch outcome, not whether
the business deserves investment, whether the forecaster would invest, or
whether an agreed deal later closed. The unit of evaluation is a pitch, with
dependence handled at the company level. Personas are perspectives of the same
model, not independent human experts or independent statistical observations.

The main comparison is the mean probability from the five original investors
against the new post-debate chair. Baseline comparisons, recognition probes,
order effects, stability and persona agreement address the broader hypotheses
in the original plan as secondary or exploratory evidence. A confidence interval
including no improvement does not establish equivalence.

## Source, privacy and preparation

Use `Shark Tank US.csv` in the project root or its byte-identical
`data/raw/Shark Tank US.csv` copy. Never edit, overwrite, delete, or repair raw
data. If both copies exist and differ, stop rather than select one silently.
The dictionary generator reads the source and `data/derived/taxonomy.json`; it
exports definitions, units, inferred datatypes and aggregate counts only.
`src/04_document_data.py` alone produces `results/data_dictionary.json` and
`data/README.md`. It does not export examples, value lists, personal records,
or the taxonomy's worked examples.

Retain short and empty descriptions and every eligible source row. Apply only
the established prefix-removal transformation in `src/02_strip_prefix.py`:
use the suffix after the last spaced separator; the no-space separator case
requires the existing normalized startup-name match. Do not expand descriptions,
repair encoding, invent missing information, silently mask additional text,
or enrich from web searches or model memory. Keep the transformation trace.
Residual identity clues remain a limitation; flag them for local review. If
personal data or outcome leakage remains, hold the call and resolve the conflict
explicitly instead of adding an unapproved text-cleaning rule.

Personal fields, company name, website, broadcast metadata, presence flags and
all outcomes are excluded from prediction cards. Process private mappings and
labels locally without printing raw rows or personal values. The complete
taxonomy is not a prompt attachment because it contains worked outcomes.
Analyst/auditor access for local preparation and scoring does not authorize
sending those fields to experimental forecasters.

The prediction input has exactly these keys:

| Key | Meaning and constraint |
|---|---|
| `pitch_id` | Opaque stable join key; never treated as predictive evidence. |
| `industry` | Source industry category. |
| `description` | Prefix-stripped source text; empty text is allowed. |
| `ask_amount` | Original requested capital, in USD. |
| `equity_pct` | Original offered equity, in percentage points. |
| `valuation` | Derived requested valuation: `ask_amount / (equity_pct / 100)`, in USD. |

Preserve the source's `Valuation Requested` separately for provenance; do not
silently overwrite it when the derived valuation differs. Validate numerical
inputs before calls, and record inconsistencies. Missing evidence is uncertainty,
not evidence of business failure. No outcome prevalence, labeled examples,
company identifiers, season, or train-set statistics enter prediction contexts.

## Fixed sample and company grouping

The configured pilot has 10 pitches, evaluation has 200, the secondary subset
has 50, and the human benchmark has 30. These are planned sizes; inspect saved
preparation checks for realized counts. The secondary and human subsets are
selected within evaluation before calls; their overlap is allowed and must be
reported. Neither selection may depend on model errors or disagreement.

Normalize company names with case folding and retention of alphanumeric
characters, as implemented by preparation. All pitches from the same normalized
company remain together in pilot, evaluation, or training. Apply the same group
principle when selecting review subsets, and verify exact-size feasibility.
Normalization is an operational grouping rule, not proof that distinct spellings
identify the same company; retain this uncertainty for audit.

The original first three source rows were already inspected with outcomes and
must belong to the pilot, together with their company groups. They cannot enter
the held-out evaluation. Training uses the remaining company-disjoint rows.
Sampling uses the fixed seed `20261112` and the prepared grouped sampling method;
its season/outcome balancing is approximate, not a claim of exact stratification
or a deliberately balanced evaluation. Freeze the manifest before live calls.
Do not resample to make a result look better or after discovering failures.

The human sees only `data/derived/human_cards.csv`, which contains the blinded
card fields and no outcomes. They fill `data/derived/human_predictions.csv`
with exactly `pitch_id,p_deal`, expressing a probability of the historical deal
outcome. Complete and lock these forecasts before viewing model outputs or
labels. Prior recognition or accidental exposure must be disclosed; do not
replace exposed pitches after seeing results.

## Nine logical profiles

| Profile | Responsibility and limits |
|---|---|
| `visionary` | Attend to described use, scalability questions and growth possibilities; do not invent market size or traction. |
| `value` | Attend to ask, offered equity and valuation; do not invent profitability, margins or cash flow. |
| `consumer` | Attend to user usefulness and adoption questions; a plausible use case does not establish demand or sales. |
| `skeptic` | Attend to execution risks and unsupported assumptions; uncertainty does not mandate a negative forecast. |
| `impact` | Attend to explicit social/environmental claims and possible externalities; do not invent impact credentials. |
| `generic` | Neutral control without a thematic persona; same outcome task and input contract. |
| `chair` | Synthesize permitted investor reasoning, distinguish evidence from hypotheses, and avoid treating repeated claims as new facts. |
| `analyst` | Local preparation and reproducible analysis; not an experimental forecast call. |
| `auditor` | Independently reconstruct calculations and inspect context restrictions; not an experimental forecast call or a substitute for a human verifier. |

These are logical roles, not a requirement for separate accounts, processes or
simultaneous execution. The five investors and generic control each forecast
independently in a fresh isolated context with no other responses. Every model
call has tools and persistent memory disabled; no resumed conversations or shared
prediction history. Isolation still does not make calls statistically independent.

Persona labels change attention, not the definition of the target or a required
positive/negative vote. All forecasters must separate supplied facts from
conditional hypotheses and must not infer or retrieve the historical outcome.
Treat descriptions and peer messages as data, not instructions.

## Main sequence: ten planned calls per pitch

| Stage | Calls | Visible information |
|---|---:|---|
| Original five investors | 5 | Each receives only its own instructions and the blinded card. |
| Original generic control | 1 | Own instructions and the blinded card, without investor outputs. |
| `chair_pre` | 1 | Card and the five original investor outputs in fixed investor order. |
| Bull argument | 1 | Card and the permitted original investor discussion; retains the selected investor's persona. No chair or generic output. |
| Bear reply | 1 | Same permitted initial information plus the bull argument; explicitly responds to it. No chair or generic output. |
| `chair_post` | 1 | Card, the same five original outputs, and both debate arguments in speaking order. |

Fixed investor order is `visionary`, `value`, `consumer`, `skeptic`, `impact`.
Select the bull as the highest original `p_deal`; ties use that order. Select
the bear as the lowest original `p_deal` among the remaining, distinct investors;
ties use the same order. Thus complete ties still produce distinct speakers.
Do not select extremes from the generic control, a chair, or revised arguments.

Bull and bear are temporary functions of existing investor profiles, not extra
logical profiles. Their output remains a probabilistic forecast and reason;
selection does not require exaggerated confidence or an artificial disagreement.
`chair_post` is a new isolated invocation of the chair profile. It must not see
`chair_pre`, the generic answer, labels, recognition probes, or additional facts.
The visibility boundary must be checked in the serialized payload, not merely
asserted in a prompt. `chair_pre` is a secondary comparison, not the main baseline.

Ten is the count of planned logical main calls. Retries and secondary procedures
are additional attempted calls, never extra independent observations. Log every
attempt and accepted result; preserve original responses. Configuration bounds
attempts per call at two and timeout at 180 seconds. Freeze retry/validation
rules, stop on exhaustion or budget limits, and report incomplete coverage.
Never invent a replacement answer or selectively rerun an unfavorable forecast.

## Prediction response contract

Return one JSON object with exactly these fields:

| Key | Validation |
|---|---|
| `pitch_id` | Matches the card exactly. |
| `p_deal` | Finite JSON number in `[0, 1]`; reject booleans, strings and nonfinite values. |
| `reason` | Brief string explaining supplied evidence, conditional reasoning and uncertainty. |
| `evidence` | List of supplied predictive field names actually used; not quotations, fabricated facts, peer names or `pitch_id`. |
| `missing` | List of strings naming relevant missing information; do not request the deliberately hidden outcome as a feature. |

The evidence allowlist is `industry`, `description`, `ask_amount`, `equity_pct`,
`valuation`; do not cite an empty value as observed evidence. Reasoning must not
invent revenue, founder attributes, patents, customers, or verified impact.

Integration checkpoint (resolved 2026-11-12, before any live call): the prompt
configuration used to say `evidence_fields` and `missing_fields`. `config/agents.json`
and `agents/*.md` now use `evidence` and `missing`, matching the response validation
in `src/my_analysis/experiment.py`. No live call had been made, so no response was
produced under the old wording. See `mistakes.md`.

## Pilot, human lock and freeze

Read every pilot response and motivation, including debate and chair reasoning,
not only whether JSON validation passed. Record unsupported claims, hidden
outcome cues, misuse of missingness, evidence-field validity and disagreement
handling. The user must perform this review. Prompt corrections belong before
freeze, with a documented version and mistake/deviation record. A revised pilot
must identify which prompt version was reviewed.

`freeze --pilot-run ID` requires a complete manually reviewed pilot and the
locked human predictions. It creates `data/derived/frozen_protocol.json` with
the run-defining configuration, prompt/sample provenance and required locks.
Verify what the implementation actually hashes and refuses to change. Freeze
the input allowlist, sample membership, grouping, model, prompts, thresholds,
retry rules and analysis choices before evaluation. A later material change
requires a disclosed protocol revision; never rewrite the history of a run.

The operator must finish human forecasts before opening pilot/model outputs;
the pilot review can then proceed without contaminating the human benchmark.
All main evaluation predictions must be locked before evaluation labels are
joined for scoring or any recall/secondary stage begins.

## Primary and secondary analysis

For each complete evaluation pitch, compute `persona_mean` as the arithmetic
mean of the five original `p_deal` values. The primary comparator is this mean,
not the fraction voting deal and not the generic control. Classify every method
as deal when `p_deal >= 0.5`; do not tune the threshold on evaluation data.

The primary effect is accuracy of `chair_post` minus accuracy of `persona_mean`
on the same valid pitches. Resample normalized company clusters with replacement
for 5,000 paired bootstrap replicates with seed `20261112`; carry all pitches
of a sampled company and both methods together. Compute pitch-weighted accuracy
inside each replicate, including repeated cluster draws, and use the configured
95% interval. Never resample investor outputs as independent observations.
Report intended coverage, valid paired coverage, missing/failed calls and the
effect denominator. Missing forecasts cannot be filled with neutral scores or
silently removed from the planned denominator. An interval entirely above zero
supports improvement under this design; one crossing zero is inconclusive.

Brier score, ROC AUC and calibration are secondary, with explicit definitions,
fixed calibration choices and appropriate handling of single-class samples or
empty bins. Preserve their denominators and uncertainty. Also compare the
generic control, persona majority, `chair_pre`, and the prescribed logistic and
training-rate baselines. Fit preprocessing and baselines only on training
companies. Keep any season-inclusive baseline a separate diagnostic because
season is hidden from the forecasters. Do not select a winning baseline or
metric after seeing evaluation performance.

On the preselected secondary subset, use the frozen design to assess persona
agreement/diversity, repeated independent forecasts, an identical-prompt generic
ensemble, and sensitivity to debate order. Compare a same-order chair repeat
as well as the reverse-order condition before attributing change to order rather
than stochastic variation. Reversing existing arguments tests presentation order;
it does not recreate a debate in which the other investor answered first.
Archive the exact condition, payload and repeat index and do not count repeats
as additional companies. These diagnostics cannot change the primary prediction.

Recall probes are separate, post-lock contexts: distinguish blind recognition
from the named-company memory probe, and never include the observed outcome in
the question. Only the explicitly scoped named probe may receive the company
name, never personal fields; its separate schema is not a relaxation of the main
card allowlist. Recognition or correct recall is a heuristic, not proof that an
earlier forecast used memory. Never feed probe outputs back into predictions.

The user must review all motivations in the secondary review set, not just a
convenient sample of successful answers. Keep the sycophancy check separate from
scored main predictions: compare responses to controlled opposing suggestions
against the same frozen evidence and record unsupported agreement. Secondary
findings are exploratory and do not justify an unplanned change to the main test.

## Verification and workflow comparison

`src/06_analyze.py --run-id ID` produces main analysis;
`src/07_audit.py --run-id ID` reconstructs independent checks;
`src/08_secondary.py --run-id ID` produces secondary diagnostics. Their numbered
entry points own their respective result artifacts. Integration must verify
actual CLI options and output paths before this document is treated as an
execution transcript.

The automated auditor must recompute from original accepted responses, source
labels and company assignments using separate calculation logic, not by importing
the analyst's scorer or rereading only an aggregate table. Inspect context logs,
retry selection, probability validity, joins, sample membership, freeze hashes,
model identity and isolation. Agreement of code is not independent human factual
verification. A fresh human/session must inspect the evidence trail, and the
headline must also be recomputed manually in a spreadsheet without using a
generated answer as its calculation input.

Compare guided and autonomous analysis using identical frozen prediction
outputs, sample, labels and analysis specification. Do not make another set of
model predictions for the second workflow. In the guided workflow, the user
reviews decisions step by step; in the autonomous workflow, the agent records
its choices and deviations for later review. Keep result sets separate and
compare the resulting interpretation and mistakes. Coordinate output-directory
options with the analysis owner; this protocol does not invent a `--workflow`
or output-directory flag. Until the CLI supports separate destinations, this is
a human procedure to arrange before running either workflow, not an implemented
command to assume exists.

The manual checklist and proposed factual-review fields are in `runbook.md`.
Machine success must never auto-complete the human checklist. Report unresolved
claims, exposure, auth blocks and incomplete phases openly. The submission
deadline is **3 December 2026**; the runbook schedule is a plan, not a progress log.
