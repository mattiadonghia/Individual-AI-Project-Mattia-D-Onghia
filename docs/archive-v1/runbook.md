# Shark Tank Replay: operator runbook

## Scope and current status

Read `plan.md`, `config/protocol.json`, and `docs/protocol.md` before running
anything. The approved settings supersede historical open choices in the draft
plan; do not edit `plan.md` without permission. This runbook describes planned
operations, not completed model runs. Authentication may be blocked; no live
predictions or completed human review are claimed by the documentation work.

Commands below run from `/Users/mattiadonghia/Desktop/my_analysis`. Use `uv run`
for code and `uv add` for an authorized dependency change. Preserve raw files and
every original response. Never print raw rows, personal data or credential/key
contents. Do not paste the full taxonomy into model contexts.

The main agent owns preparation and the experiment CLI. The integrating owner
must check concrete arguments against each script's `--help`, particularly
review-record input and result-directory options. Listed subcommand names are
the agreed interface; optional flags are not guesses about an unfinished CLI.
The prompt fields were `evidence_fields`/`missing_fields`; on 2026-11-12, before
any live call, they were aligned to the approved `evidence`/`missing` response
contract (see `mistakes.md`).

## Local preparation and data documentation

If taxonomy/prefix outputs are absent or stale, their owners can regenerate them
locally with the scripts below. Do not regenerate them in a documentation-only
task: they have separate output ownership, and the taxonomy contains outcomes.

```sh
uv run python src/01_taxonomy.py
uv run python src/02_strip_prefix.py
uv run python src/03_prepare.py
uv run python src/04_document_data.py
```

Preparation preserves the original source and creates/uses a byte-identical raw
copy. It makes blinded cards, local private mappings, fixed company-grouped
partitions, `data/derived/human_cards.csv`, and
`data/derived/human_predictions.csv`. Check `results/preparation_checks.json`
and the saved sample distribution. Retain short and empty descriptions. Never
rerun preparation to change sample membership once calls or freeze records exist.

`src/04_document_data.py` can run independently when the CSV and taxonomy already
exist. It reads the raw copy preferentially, falls back to the root source and
refuses different simultaneous copies. Its only generated artifacts are:

| Artifact | Owner and content |
|---|---|
| `results/data_dictionary.json` | Sole producer: `src/04_document_data.py`; source/taxonomy hashes, computed counts, datatypes, definitions and roles. |
| `data/README.md` | Rendered by the same script from the saved JSON; full source-column dictionary without personal examples. |

Every source column must have exactly one taxonomy role and a curated definition.
The dictionary uses pandas' default missing-value parsing; missing does not mean
zero. Some unit interpretations are marked unverified because the CSV cannot
establish them. Do not use datatypes as proof of semantic validity. Read empirical
numbers from the saved JSON rather than hand-entering them in narrative text.

For a local check using the already installed environment without dependency
downloads or sync:

```sh
uv run --no-sync --offline --no-cache python -B src/04_document_data.py
```

This command makes no model call. Compare source hashes before and after, check
dictionary column coverage against the CSV header and taxonomy, and confirm the
README reproduces the persisted JSON. Keep verification output aggregate-only.

## Access gate and safe previews

The teacher exception is confirmed in configuration. The exact model remains
`claude-sonnet-5-5`, with no fallback; teacher approval does not establish that
the account can access that model. The user must verify subscription access and
disable extra usage in account settings. The runner cannot promise to enforce
provider billing controls. Do not inspect key files or switch to an API-key route
to bypass a subscription/authentication failure.

Inspect the available interface and run preflight before any live phase:

```sh
uv run python src/05_run_experiment.py --help
uv run python src/05_run_experiment.py preflight
```

If blocked, record the actual status and continue only offline preparation,
documentation and checks. A successful preflight or dry run is not a prediction.
Do not mark model identity or isolation verified without actual returned metadata
and serialized context records from an authorized live call.

For model phases use `--run-id ID`, `--max-calls LIMIT`, and `--dry-run` while
previewing. Replace `ID` with a stable run identifier and `LIMIT` with the
operator's approved per-invocation call cap; neither token is meant literally.
Use `--help` to verify how retries consume the cap and how partial phases resume.
Do not increase the cap automatically to work around a limit.

```sh
uv run python src/05_run_experiment.py pilot --run-id ID --max-calls LIMIT --dry-run
uv run python src/05_run_experiment.py status --run-id ID
```

A dry run must not send prompts or fabricate live responses. Before removing
`--dry-run`, check the intended card allowlist, phase, model, sample, call cap,
output location and recording behavior. Omit that flag only for an authorized
live invocation after the relevant human gates below. This documentation task
does not authorize or execute live calls.

## Human benchmark, pilot and freeze

1. Inspect preparation checks without exposing the human participant to labels
   or model predictions. Confirm the fixed evaluation, secondary and human
   memberships and the exclusion of pilot companies from evaluation.
2. Give the participant only `data/derived/human_cards.csv`. They enter their
   historical-deal probabilities into `data/derived/human_predictions.csv`,
   preserving the exact header `pitch_id,p_deal`. Record recognition/exposure
   separately; do not reveal outcomes to resolve uncertainty.
3. Validate and lock those human predictions before the participant sees pilot
   or other model outputs. The intended command is:

   ```sh
   uv run python src/05_run_experiment.py lock-human
   ```

4. Preview the pilot with the dry-run command above. When live execution is
   authorized and access is verified, invoke the same command without
   `--dry-run`. Retain all failed attempts and accepted responses. The pilot
   includes the originally inspected first three source rows and their company
   groups; it is not held-out performance evidence.
5. The user reads every pilot motivation: all independent investors, generic,
   both chair calls and both debate turns. Complete the manual checklist below.
   A JSON-valid answer alone is not a reviewed answer. Record prompt corrections
   and the exact reviewed pilot version; review revised outputs after changes.
6. Freeze only when the reviewed pilot and human lock both exist:

   ```sh
   uv run python src/05_run_experiment.py freeze --pilot-run ID
   ```

   This creates `data/derived/frozen_protocol.json`. Check the implementation's
   required manual-review artifact/schema using help and the runner's validator;
   do not create a guessed flag or a synthetic review to satisfy the gate. The
   main owner must align the review fields below with this concrete interface.

Do not change the sample, model, prompts or analysis choices after freezing to
respond to an observed result. If a necessary change arises, preserve the old
artifacts and make the deviation and new protocol version explicit.

## Evaluation, prediction lock and secondary work

Use a stable evaluation run identifier, and inspect status on resumption. Do not
replace a failed attempt or create a fresh run just to obtain a preferable answer.

```sh
uv run python src/05_run_experiment.py evaluation --run-id ID --max-calls LIMIT --dry-run
uv run python src/05_run_experiment.py status --run-id ID
```

After the preview and authorization, omit `--dry-run` to execute bounded work.
The main sequence has ten planned logical calls per pitch; retries and later
diagnostics are additional attempts. Incomplete coverage must remain visible.
When the required main predictions are accepted, lock them before label joins,
recall probes or secondary calls:

```sh
uv run python src/05_run_experiment.py lock-predictions --run-id ID
uv run python src/05_run_experiment.py secondary --run-id ID --max-calls LIMIT --dry-run
uv run python src/05_run_experiment.py sycophancy --run-id ID --max-calls LIMIT --dry-run
```

Secondary work uses the preselected review subset and isolated contexts. It must
not mutate main predictions. Keep blind recognition and named-company recall
distinct, and never pass recalled information back into the main pipeline.
Review every motivation in the required secondary set; do not limit the review
to striking failures or automatically mark unseen rows as checked.

## Analysis, independent verification and workflow comparison

Run analysis only on the locked outputs and their frozen manifest:

```sh
uv run python src/06_analyze.py --run-id ID
uv run python src/07_audit.py --run-id ID
uv run python src/08_secondary.py --run-id ID
```

The primary analysis is paired accuracy of `chair_post` minus the mean of the
original five investors, using the fixed probability threshold and company
cluster bootstrap in the protocol. Brier, AUC and calibration are secondary.
Check missingness and denominators before interpreting performance. Never count
retries, personas or repeated calls as independent pitches. Read all reported
values from the owning script's saved output, not console recollection or a
manually typed result.

The automated audit checks calculation and protocol consistency. It does not
replace independent human verification of factual motivations. Arrange a fresh
reviewer/session, inspect original response records and context restrictions,
and manually recompute the headline from pitch-level accepted forecasts and
source labels in a spreadsheet. Keep the independent calculation and any
discrepancy record; do not overwrite a disagreeing result to make it match.

For the guided versus autonomous comparison:

1. Identify and hash the identical frozen prediction outputs, sample and analysis
   specification used by both workflows. No additional prediction generation is
   needed for this comparison.
2. Ask the analysis owner to confirm supported separate output destinations.
   Check `src/06_analyze.py --help`; do not assume a `--workflow` or output-path
   flag exists. Until supported destinations are confirmed, arrange this step
   manually with the owner before execution so one workflow cannot overwrite
   the other. The proposed workflow distinction is a human procedure, not a
   claim that a specific CLI option has been implemented.
3. In the guided workflow, review each analytic choice before proceeding. In the
   autonomous workflow, let the agent work from the same frozen specification
   and preserve its decision/deviation record for subsequent review.
4. Compare coverage, computations, interpretations, unsupported claims, choices
   made without asking and mistakes. Preserve separate result directories and
   explain differences without changing the locked predictions.

## Manual checklist and factual-review record

These are user actions; a passing test or auditor script does not tick them off.

- [ ] Confirm subscription access, the exact approved model and disabled extra
  usage; do not disclose credentials.
- [ ] Confirm raw preservation, exact input fields, no personal/outcome leakage,
  retained empty descriptions and company-disjoint partitions.
- [ ] Finish and lock human probabilities before seeing model outputs or labels;
  disclose any prior exposure or recognition.
- [ ] Read every pilot motivation, including hypotheses, missing information,
  debate arguments and both chair reasons; record fixes and the reviewed version.
- [ ] Confirm deterministic distinct bull/bear selection and that the actual
  `chair_post` payload excludes `chair_pre` and generic outputs.
- [ ] Confirm freeze provenance and lock main predictions before secondary work.
- [ ] Review every motivation for the preselected secondary pitches. Check
  repetition/order controls and keep recall findings separate from proof of memory.
- [ ] Verify the headline independently, inspect disagreement with the automated
  audit, and retain unresolved questions instead of declaring blanket success.
- [ ] Read report quantities from saved results, verify each result's producer,
  and complete the reflection and authorized mistake/deviation log.

The factual-review record should capture the fields below. These are semantic
requirements to align with the runner's final manual-review schema, not a
promise that these exact column names or an import flag already exist. Do not
include personal values or unblinded raw rows in the review artifact.

| Proposed field | Purpose |
|---|---|
| `run_id`, `protocol_hash`, `prompt_hash` | Identify exactly which frozen or pilot version was reviewed. |
| `pitch_id`, `call_id`, `stage`, `role`, `repeat`, `attempt` | Link to the original response and distinguish repeats/retries. |
| `reviewer`, `reviewed_at` | Human reviewer identifier and review time; never generated as if the human had acted. |
| `claim` | Safe excerpt or description of the factual claim being checked. |
| `source_card_fields` | Allowed card fields that actually support it, if any. |
| `classification` | Supported by card, explicitly conditional hypothesis, unsupported factual claim, or unresolved. |
| `evidence_valid`, `missing_handling` | Whether cited fields exist and unknown information was treated honestly. |
| `identity_or_outcome_leak`, `chair_visibility_issue` | Flag contamination or a breached stage boundary. |
| `review_note`, `required_action`, `resolved` | Explanation, correction needed and actual resolution status. |

Record that a response was read even when it contains no factual claim. Multiple
claims may need separate entries; completion requires coverage of every required
response. Assess factual support using the actual supplied card, not a later
discovered fact that was unavailable to the model. External plausibility cannot
retroactively turn an unsupported model assertion into card evidence.

## Planned schedule through 3 December 2026

These dates are targets, not assertions that work happened. Access and review
gates take priority over the calendar; a block must not be disguised as a run.

| Target date | Deliverable / gate |
|---|---|
| 12 November 2026 | Finish local preparation, dictionary and integration checks; resolve access status. |
| By 16 November 2026 | Human benchmark locked; pilot run and every motivation reviewed; prompts corrected and freeze recorded. |
| By 20 November 2026 | Bounded evaluation complete where access permits, with explicit coverage and locked predictions. |
| By 26 November 2026 | Secondary work and full required review; guided/autonomous comparison and independent verification. |
| By 2 December 2026 | Resolve discrepancies, regenerate final artifacts and check analysis/reflection/verification traceability. |
| 3 December 2026 | Submission deadline; disclose any blocked or unfinished phases. |

Never state that a run, human review or billing check is finished because its
configuration or documentation exists. Record observed status and remaining work.
