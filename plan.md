# Shark Tank Replay — approved plan (v2, simplified)

Approved by the user on 2026-11-15; amended with the user's approval on 2026-11-18
(random processing order and early-stop rule; named memory probe restricted;
schedule); amended again on 2026-11-23 after the first pilot (forced decision,
majority vote as primary, see "Aggregation"); delivery moved to 6 December with the user's approval on 2026-11-25. Delivery: **2026-12-06** (course deadline 11:59 p.m.; target submission 4 December). Claude and Claude Code use confirmed by the user.
Status (updated 2026-11-29 with the user's approval): all model calls done (2000 evaluation + 78 memory, 23–25 November); analysis, audit and checks complete. Current facts come from results/.
Previous versions (not findings): docs/plan-approved-2026-11-12.md (v1, debate + chair)
and docs/plan-original-2026-11-05.md (first draft).

## Questions
1. **Personas vs plain model.** Do five investor personas predict the recorded
   Got Deal better than five calls to the same model without a persona?
2. **Agreement with the real sharks.** How often does each panel match the sharks'
   actual decision (Got Deal), compared with baselines that need no model?

## Theory and what would prove it wrong
Personas could help by making the model attend to different parts of the card
(growth, terms, customer, risk, impact) and so average out different errors. They
could also hurt: a persona adds a bias unrelated to the outcome, and averaging five
biased views need not cancel it. Five plain calls of the same model may barely
differ, so their average may add little information.
Primary hypothesis (directional): accuracy of the persona panel's majority choice
minus that of the plain panel is positive. Estimate with a 95% company-cluster bootstrap interval (5000 replicates).
An interval entirely below zero contradicts the hypothesis; one including zero is
inconclusive, not "no difference". Matching the sharks is agreement with a TV outcome,
not investment quality or future returns. No causal claims beyond the randomized
contrast of prompt conditions on the same cards.

## Design
- **Persona panel:** visionary, value, consumer, skeptic, impact (config/agents.json,
  agents/). One call each per pitch.
- **Plain panel:** the `generic` profile (neutral forecaster, no persona), five
  independent calls per pitch, identical prompt. Both panels receive the same
  common prompt and card; the only difference is the persona text. This keeps the
  number of calls equal, so a gain cannot come from averaging more answers.
- **Aggregation (fixed 2026-11-23, before any evaluation call or label):** each call
  returns p_deal and a forced decision, "deal" or "no_deal" (the outcome it judges
  more likely). Panel choice = deal if at least 3 of 5 decisions are deal (no ties).
  Mean p_deal per panel is kept for AUC, Brier and calibration. Reason: in the first
  pilot every p_deal was between 0.30 and 0.50, so "mean >= 0.5" made almost every
  panel say "no deal" and the contrast hinged on values exactly at 0.50. The share
  of answers whose decision contradicts the side of p_deal is reported.
- **Decision after the second pilot (user, 2026-11-23):** pilot-v3 still leaned to
  "no deal" (84 of 100 decisions; both panels agreed on all 10 pitches). The design
  is frozen as is: no base rate is given to judges and prompts are not tuned further.
  The lean is reported as a finding; AUC on mean p_deal shows whether a panel ranks
  pitches better even when its choices rarely change. Pilot labels were never read.
- **Model:** claude-sonnet-5-5, effort medium, via subscription; no fallback, no
  extra usage. Professor's exception recorded in config/protocol.json; keep written proof.
  The CLI exposes no temperature setting: variation between the five plain calls is
  whatever the service produces; report it (spread of p_deal), do not tune it.
- **No cheating:** every call is a fresh session with tools, web search, MCP, memory
  and hooks disabled (src/my_analysis/transport.py). Judges see only the blind card:
  pitch_id, industry, description, ask_amount, equity_pct, valuation. Never names,
  labels, outcomes, this plan or results.
- **Calls:** 10 per pitch (5 persona + 5 plain). Pilot 10 pitches = 100 calls;
  evaluation 200 pitches = 2000 calls; memory probes up to 50 blind + named probes
  only where allowed (planned counts: results/dry_run_memory.json).
  Retries are extra and logged. Stop on limits; never raise caps to finish faster.

## Scribe (code, not a model)
A script, run after each phase, reads the stored response records and writes:
- `results/scribe/RUN/scribe_log.csv`: one row per call: pitch_id, panel, profile, repeat,
  attempt, p_deal, reason, evidence, missing, requested and returned model, timestamps.
- `results/scribe/RUN/scribe_summary.md`: per pitch, the five persona and five plain judgments
  with their stated reasons, generated from the CSV with no model call.
"Reasoning" means the model's stated `reason` field; internal reasoning is not
observable and is not claimed. The scribe never edits or rewrites a response.
Implemented as src/06_scribe.py; outputs go to results/scribe/RUN/.

## Data and samples
Keep the dataset, short and empty descriptions, prefix-only removal and current
numbering. Raw data never edited. Seed 20261112. Use the partitions already made
by src/03_prepare.py (company-grouped, no company in two splits): pilot 10,
evaluation 200, train 1064 (baselines only). The preselected secondary subset of 50
(inside evaluation, chosen before any prediction) is reused for memory probes.
The 30-pitch human benchmark is dropped; its files stay on disk unused.
**Processing order and early stop (fixed 2026-11-18, before any prediction):**
every phase processes pitches sorted by opaque pitch_id, a seeded hash, so the
order is random with respect to season, company and outcome. If usage limits
prevent finishing, the evaluation may be locked at the first N pitches of that
order, N >= 150 (user's acceptable range 150–300); the analysis and audit then
use exactly those N. N is chosen by availability, never by looking at results.

## Analysis (evaluation set, 200 pitches)
- Primary: paired accuracy difference of the majority choices (persona_vote minus
  plain_vote); bootstrap over companies. Secondary: the same on mean p_deal >= 0.5.
- Agreement with sharks, for each panel: accuracy, balanced accuracy, AUC, Brier,
  fixed-bin calibration; confusion table (deals predicted vs real).
- Baselines, learned on train only, no test-set tuning: majority class; regularized
  logistic regression on log ask, equity and industry.
- Single calls: each persona and each plain repeat alone vs Got Deal (descriptive;
  calls on one pitch are not independent observations).
- Disagreement: pitches where the panels differ; which one was right.
- Descriptive splits: empty/short description, residual name in description, season.
- Missing or failed responses are reported, never counted as "no deal"; all
  comparisons use the common denominator of pitches with both panels complete.

## Memory probes (after predictions are locked)
On the 50 preselected pitches that are in the locked sample, in separate fresh
sessions: (a) blind card, "do you recognize this company?"; (b) company name, "do
you remember the outcome?". Probe (b) runs only where the dataset records founder
names and none of them appears in the company name (local code check; the names
never reach a model). Pitches without recorded founder names are skipped too:
fewer named probes, stated as a limitation.
Recognition is scored separately from accuracy. An association between recall and
accuracy is reported, not read as proof that memory caused it.

## Verification
- **User, without the agent:** from results/analysis/spreadsheet_check.csv (ten
  decisions as 1 = deal, ten p_deal, Got Deal), count the deal votes per panel,
  apply "at least 3 of 5", and recompute both accuracies and their difference in
  a spreadsheet; record the result and any discrepancy.
- **Fresh session audit:** a new session rebuilds the headline from the raw call
  records without the analysis helpers (src/08_audit.py); disagreements are kept.
- **Workflow vs agent:** the analysis is run twice on the same frozen outputs, once
  step by step with approval, once autonomously; list choices made without asking.
- Comparison with Got Deal is the result, not the verification of the agent's work.

## Gates (in order)
1. Live canary with invented data: tools disabled, returned model = requested model.
2. User confirms subscription access and extra usage disabled.
3. Pilot (10 pitches). User reads the scribe summary of the pilot and approves or
   requests prompt fixes; revised prompts get a new pilot run.
4. Freeze prompt/config/code/data hashes.
5. Evaluation run; lock predictions before any join with labels.
6. Memory probes; then analysis, audit, user recomputation.
A changed protocol after freeze needs a documented amendment and a new run id.

## Dropped from v1 (reason: focus on the two questions and the deadline)
Debate (bull/bear), chair before and after debate, 30-pitch human benchmark,
persona repetition, chair order reversal, sycophancy framing test. Code, config
and docs aligned on 2026-11-15; v1 documents archived in docs/archive-v1/.

## Schedule
Code alignment done 15 November; amendments 18 November; canary, pilot, review,
freeze 18–19; evaluation and memory probes 20–26; analysis, audit, recomputation
27–29; writing 30 November–3 December; target submission 4 December; deadline 6 December 2026. Never fabricate runs, reviews or checks.
