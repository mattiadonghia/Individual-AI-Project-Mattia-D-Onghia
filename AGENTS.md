# Standing instructions

## Layout
- `plan.md`: the question, the theory, and the test. Read it first; do not change it without asking.
- `data/raw/`: the dataset exactly as given. Never edit, overwrite, or delete anything here.
- `data/derived/`: everything the code makes from the raw data. Safe to regenerate.
- `src/`: the code, numbered in the order it runs (`01_clean.py`, `02_model.py`, ...).
- `results/`: every table and figure. Each file is made by exactly one script in `src/`.
- `mistakes.md`: log of where the agent went wrong and how it was found.

## Rules
- Run code with `uv run`; add dependencies with `uv add`.
- Every number reported must be traceable to a script in `src/` and a file in `results/`.
- Do not hand-type numbers into text; read them from the output files.
- Do not lose scripts: if a result changes, change the script and rerun it.
- When you make a mistake or the user catches one, append it to `mistakes.md`.
- State assumptions and uncertainties instead of hiding them.

## Shark Tank Replay
- Read `data/README.md` and `config/protocol.json` for data meanings and fixed defaults.
- After filters, merges or drops, record row counts and reasons in a result file.
- Fix sampling seeds; log the exact model, prompt, response and every failed attempt.
- Never give judges raw data, taxonomy examples, labels, analysis outputs or workspace memory.
- Only blind card fields reach judges. Use fresh contexts and disabled tools.
- Respect human benchmark, pilot review and freeze gates. Never fill human forms yourself.
- No paid extra usage, model fallback, causal claims or claims of investment quality.
- Keep pilot and evaluation runs separate; each result has one numbered producer.
