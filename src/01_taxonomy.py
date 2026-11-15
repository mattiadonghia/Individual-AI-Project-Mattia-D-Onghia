"""01_taxonomy.py

Builds the column taxonomy for the agents and checks it against the data.
Read-only on the CSV. Nothing is hand-typed except the column roles; examples,
industry values and check results all come from the file.

Outputs:
  data/derived/taxonomy.json       taxonomy handed to the agents (roles + first 3 pitches)
  results/taxonomy_checks.json     checks of the taxonomy and of the arithmetic, on all rows

Run: uv run python src/01_taxonomy.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
# plan.md: the CSV still lives in the project root; it moves to data/raw/ later.
CSV = next(p for p in (ROOT / "data/raw/Shark Tank US.csv", ROOT / "Shark Tank US.csv") if p.exists())
OUT_TAX = ROOT / "data/derived/taxonomy.json"
OUT_CHK = ROOT / "results/taxonomy_checks.json"

SHARKS = ["Barbara Corcoran", "Mark Cuban", "Lori Greiner",
          "Robert Herjavec", "Daymond John", "Kevin O Leary"]

ROLES = {
    "panel_input": {
        "description": "Judge agents may see these fields.",
        "columns": ["Industry", "Business Description", "Original Ask Amount",
                    "Original Offered Equity", "Valuation Requested"],
    },
    "hidden_identifier": {
        "description": "Allow recognising the company. Hidden from judges.",
        "columns": ["Startup Name", "Company Website"],
    },
    "personal_data_drop": {
        "description": "Personal data. Removed before any model reads the file.",
        "columns": ["Entrepreneur Names", "Pitchers City", "Pitchers State",
                    "Pitchers Gender", "Pitchers Average Age"],
    },
    "outcome_never_shown": {
        "description": "The outcome. Target to predict; never shown to judges.",
        "target": "Got Deal",
        "columns": ["Got Deal", "Total Deal Amount", "Total Deal Equity", "Deal Valuation",
                    "Number of sharks in deal", "Investment Amount Per Shark", "Equity Per Shark",
                    "Royalty Deal", "Loan", "Guest Investment Amount", "Guest Investment Equity",
                    "Guest Name"]
                   + [f"{s} Investment {k}" for s in SHARKS for k in ("Amount", "Equity")],
    },
    "context": {
        "description": "For analysis controls and baselines. Not shown to judges.",
        "columns": ["Season Number", "Episode Number", "Pitch Number", "Original Air Date",
                    "US Viewership", "Multiple Entrepreneurs"]
                   + [f"{s} Present" for s in SHARKS],
    },
}

df = pd.read_csv(CSV)
checks = {"csv": CSV.name, "n_rows": len(df), "n_columns": df.shape[1]}

# 1. Every column in exactly one role; no unknown names.
assigned = [c for r in ROLES.values() for c in r["columns"]]
checks["columns_missing_from_csv"] = sorted(set(assigned) - set(df.columns))
checks["columns_without_role"] = sorted(set(df.columns) - set(assigned))
checks["columns_in_more_than_one_role"] = sorted({c for c in assigned if assigned.count(c) > 1})
assert not checks["columns_missing_from_csv"], checks
assert not checks["columns_without_role"], checks
assert not checks["columns_in_more_than_one_role"], checks

# 2. Arithmetic on ALL rows (not just the 3 examples).
ask, eq = df["Original Ask Amount"], df["Original Offered Equity"] / 100
implied_val = ask / eq
bad_val = ~np.isclose(implied_val, df["Valuation Requested"], rtol=0.01)
checks["valuation_requested_mismatch_rows"] = int(bad_val.sum())
checks["valuation_requested_mismatch_index"] = df.index[bad_val].tolist()

deal = df["Got Deal"] == 1
implied_dv = df["Total Deal Amount"] / (df["Total Deal Equity"] / 100)
bad_dv = deal & ~np.isclose(implied_dv, df["Deal Valuation"], rtol=0.01)
# The formula only holds for pure equity deals: royalty / loan / zero-equity deals break it by design.
non_equity = df["Royalty Deal"].notna() | df["Loan"].notna() | (df["Total Deal Equity"] == 0)
checks["deal_valuation_mismatch_rows_all"] = int(bad_dv.sum())
checks["deal_valuation_mismatch_rows_royalty_loan_or_zero_equity"] = int((bad_dv & non_equity).sum())
checks["deal_valuation_mismatch_rows_pure_equity"] = int((bad_dv & ~non_equity).sum())
checks["deal_valuation_mismatch_index_pure_equity"] = df.index[bad_dv & ~non_equity].tolist()
checks["deal_valuation_mismatch_note"] = (
    "pure-equity mismatches are source-data inconsistencies (not fixed here); "
    "Deal Valuation must not be used as a judge input or as the target")

# 3. Outcome consistency: deal=0 rows have empty outcome fields; deal=1 rows have an amount.
out_cols = [c for c in ROLES["outcome_never_shown"]["columns"] if c != "Got Deal"]
checks["no_deal_rows_with_any_outcome_field"] = int(df.loc[~deal, out_cols].notna().any(axis=1).sum())
checks["deal_rows_without_amount"] = int(df.loc[deal, "Total Deal Amount"].isna().sum())

# 4. Name leaking into description (crude: startup name's letters appear in description).
def norm(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())

leak = [norm(n) in norm(d) for n, d in zip(df["Startup Name"], df["Business Description"])]
checks["name_inside_description_rows"] = int(sum(leak))
checks["name_inside_description_note"] = "normalised substring match; approximate, not a recognition test"

# 5. Examples: first 3 rows, straight from the file.
def clean(v):
    return None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)

examples = []
for i, r in df.head(3).iterrows():
    in_deal = [s for s in SHARKS if pd.notna(r[f"{s} Investment Amount"])]
    examples.append({
        "row_index": int(i),
        "industry": r["Industry"], "description": r["Business Description"],
        "ask": clean(r["Original Ask Amount"]), "equity_pct": clean(r["Original Offered Equity"]),
        "valuation": clean(r["Valuation Requested"]),
        "got_deal": clean(r["Got Deal"]), "deal_amount": clean(r["Total Deal Amount"]),
        "deal_equity_pct": clean(r["Total Deal Equity"]), "sharks": in_deal,
    })

taxonomy = {
    "taxonomy_version": "draft-1",
    "source": f"{CSV.name}, generated by src/01_taxonomy.py",
    "roles": ROLES,
    "sharks": SHARKS,
    "derived_checks": {
        "valuation_requested": "Original Ask Amount / (Original Offered Equity / 100)",
        "deal_valuation": "Total Deal Amount / (Total Deal Equity / 100)",
    },
    "industry_values": sorted(df["Industry"].unique().tolist()),
    "examples_first_3_rows": examples,
}

OUT_TAX.parent.mkdir(parents=True, exist_ok=True)
OUT_CHK.parent.mkdir(parents=True, exist_ok=True)
OUT_TAX.write_text(json.dumps(taxonomy, indent=2, ensure_ascii=False, default=str))
OUT_CHK.write_text(json.dumps(checks, indent=2, ensure_ascii=False, default=str))
print(json.dumps(checks, indent=2, default=str))
