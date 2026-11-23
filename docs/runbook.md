# Shark Tank Replay: runbook (v2)

Commands run from the project root. Read `plan.md` and `docs/protocol.md` first.
Nothing here has been run live yet; tick a box only after doing it yourself.
The v1 runbook is archived in `docs/archive-v1/runbook.md`.

## 0. Offline checks (no model call)
```sh
uv run python -m unittest discover -s tests
uv run python src/05_run_experiment.py pilot --run-id pilot-v3 --dry-run
uv run python src/05_run_experiment.py evaluation --run-id eval-v2 --dry-run
```
The dry runs write `results/dry_run_*.json` with the planned call counts.

## 1. Access gates
- [ ] In your Claude account settings, make sure extra usage is disabled.
- [ ] Record your confirmation and check login:
```sh
uv run python src/05_run_experiment.py preflight --confirm-no-extra-usage
```
- [ ] Canary on an invented card (one live call):
```sh
uv run python src/05_run_experiment.py canary
uv run python src/05_run_experiment.py preflight
```
`results/canary.json` must say `pass`. If it fails: stop, do not change model.

## 2. Pilot
```sh
uv run python src/05_run_experiment.py pilot --run-id pilot-v3 --max-calls 100
uv run python src/06_scribe.py --run-id pilot-v3
```
- [ ] Read `results/scribe/pilot-v3/scribe_summary.md`: do reasons use only the
  card, avoid invented facts, and avoid naming a company?
- [ ] In `data/derived/pilot_review.csv` write `approved` or `fix_needed` per pitch
  (notes for any problem). If prompts change, rerun the pilot with a new run id.

## 3. Freeze and evaluation
```sh
uv run python src/05_run_experiment.py freeze --pilot-run pilot-v3
uv run python src/05_run_experiment.py evaluation --run-id eval-v2 --max-calls 200
uv run python src/05_run_experiment.py status --run-id eval-v2
```
Repeat the evaluation command until complete (it resumes; usage limits may need
pauses between invocations). Never raise the cap to finish faster. If time runs
out, lock the first N >= 150 pitches of the fixed order with `--n-pitches N`
(decided by how far the run got, never by results).
```sh
uv run python src/05_run_experiment.py lock-predictions --run-id eval-v2
uv run python src/06_scribe.py --run-id eval-v2
```

## 4. Memory probes (after the lock)
```sh
uv run python src/05_run_experiment.py memory --run-id eval-v2-memory --max-calls 100
# named probe only for companies whose name contains no recorded founder name
uv run python src/06_scribe.py --run-id eval-v2-memory
```

## 5. Analysis, audit, your recomputation
```sh
uv run python src/07_analyze.py --run-id eval-v2
uv run python src/08_audit.py --run-id eval-v2
```
- [ ] Open `results/analysis/spreadsheet_check.csv` in a spreadsheet. For each
  pitch: sum the five persona `_dec` columns and the five plain `_dec` columns
  (1 = deal); the panel says deal if the sum is at least 3; correct if it equals
  got_deal. Skip rows with a blank. Compare both
  accuracies and their difference with the primary row of
  `results/analysis/paired_comparisons.csv`. Record the result and any discrepancy.
- [ ] Run the analysis twice on the same frozen outputs (step by step with
  approval, then autonomously in a fresh session); list choices made without asking.
- [ ] Read reported numbers only from `results/`, naming the script that made them.
