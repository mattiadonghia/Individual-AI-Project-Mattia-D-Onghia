# Shark Tank Replay: protocol (v2)

`plan.md` is the authority; this file states how the code implements it. The v1
protocol (debate, chair, human benchmark) is archived in `docs/archive-v1/`.
Configuration is not evidence of execution: no live call has been made yet.
Every number must come from a `results/` file written by a numbered script.

## Settings
`config/protocol.json`: model `claude-sonnet-5-5`, effort medium, seed 20261112,
threshold 0.5, 5000 company-cluster bootstrap replicates, at most 2 attempts per
call, timeout 180 s, subscription only, no automatic fallback. `human_size` stays
in the file only so `src/03_prepare.py` reproduces the same partitions.

## Prompts and isolation
- System prompt = `common_prompt` + the profile prompt + the stage instruction
  (`config/agents.json`, `STAGE_INSTRUCTIONS` in `src/my_analysis/experiment.py`).
  The user message is the payload `{"card": ...}` (memory probe: plus `company_name`).
- Each call is a new `claude --print` process with `--tools ""`, empty MCP config,
  no slash commands, no session persistence, no settings, hooks or memory, in an
  empty temporary folder containing a hidden canary file. A call fails if the
  canary appears in the output, a tool is used, or the model differs from the one
  requested (init event and usage metadata).
- Card allowlist: pitch_id, industry, description, ask_amount, equity_pct,
  valuation (= ask / equity share). Empty descriptions are valid.

## Calls per pitch
| Panel | Profile | Repeats | Stage |
|---|---|---|---|
| persona | visionary, value, consumer, skeptic, impact | 0 | initial |
| plain | generic | 0, 1, 2, 3, 4 | initial |

All ten calls are independent; the payload is only the card. Every phase
processes pitches sorted by opaque pitch_id (seeded random order). Call id is
`pitch:stage:role:repeat`. Retries are bounded; failures are kept, never
replaced, and never counted as "no deal".

## Phases (`src/05_run_experiment.py`)
1. `preflight [--confirm-no-extra-usage]`: login status; the flag records the
   user's own confirmation that extra usage is disabled.
2. `canary`: one call on an invented card; writes `results/canary.json`.
3. `pilot --run-id pilot-v3`: 10 pitches, 100 calls. Writes
   `data/derived/pilot_review.csv`, one row per pitch with an empty `verdict`.
4. The user reads `results/scribe/pilot-v3/scribe_summary.md` and writes
   `approved` or `fix_needed` in each verdict. Code never fills it. Any changed
   answer clears its verdict.
5. `freeze --pilot-run pilot-v3`: requires a complete pilot under the current
   protocol hash and all verdicts `approved`. Hashes config, cards, sample and code.
6. `evaluation --run-id RUN`: 200 pitches, 2000 calls; refuses to run if anything
   hashed changed after freeze.
7. `lock-predictions --run-id RUN [--n-pitches N]`: writes `predictions_lock.json`
   with the locked pitch list (all, or the first N >= 150 in the fixed order if
   usage limits stop the run). Analysis and audit use only those pitches.
8. `memory --run-id RUN-memory`: preselected pitches that are in the lock. Blind
   recognition on each; named outcome recall only where founder names are
   recorded and none appears in the company name (checked locally).

`--max-calls` caps each invocation; a paused run resumes from stored calls.

## Scribe (`src/06_scribe.py`)
Reads only `calls.jsonl` of one run. Writes `results/scribe/RUN/scribe_log.csv`
(every attempt: panel, profile, repeat, status, p_deal, reason, evidence,
missing, error, requested and used model) and `scribe_summary.md` (per pitch:
card and both panels). No model call, no labels, no rewriting.

## Analysis (`src/07_analyze.py`) and audit (`src/08_audit.py`)
- Each answer: p_deal plus a forced decision (deal / no_deal). Panel choice:
  deal if at least 3 of 5 decisions are deal (persona_vote, plain_vote). Mean
  p_deal per panel (persona_mean, plain_mean) is secondary. Panels with a missing
  call have no forecast. Decisions contradicting the side of p_deal are counted.
- Primary: paired accuracy, persona_vote minus plain_vote, on pitches where both
  exist; percentile bootstrap resampling companies; McNemar exact p descriptive.
- Per predictor: accuracy, balanced accuracy, AUC, Brier, confusion counts,
  fixed 10-bin calibration. Baselines (train rows only): majority class,
  ridge logistic on log ask, equity, industry; season model as a diagnostic.
- Descriptive subgroups: empty description, <= 3 words, name in description, season.
- Memory: recognition (approximate name match) and named-outcome recall, scored
  separately; association with accuracy is not proof that memory caused it.
- `results/analysis/spreadsheet_check.csv`: the ten raw decisions (1 = deal),
  the ten p_deal and Got Deal only, for the user's recomputation.
- The audit rebuilds votes, means, accuracies and paired differences from the
  raw calls without importing the analysis helpers.
- `pilot-v2` (first pilot, before the forced decision) is kept unchanged as
  evidence of the design flaw; it is not used for the freeze.

## Interpretation limits
Agreement with a televised decision, not investment quality. Calls on one pitch
are not independent. An interval including zero is inconclusive, not equivalence.
The CLI exposes no temperature: report the within-pitch spread of each panel.
Residual names (8 descriptions) and pretrained recognition remain limitations.
