"""02_strip_prefix.py

Removes ONLY the leading "Name - " prefix from Business Description. Nothing else is changed
(no encoding fixes, no masking of names that appear elsewhere in the text).

Rule, applied per row:
  1. "sep":        the description contains " - " (space-hyphen-space): cut everything up to and
                   including the LAST " - ".  (One row has two separators: "A - B - Category".)
  2. "sep_nospace": no " - ", but there is a "- " and the text before the first "- " matches the
                   Startup Name (normalised, one is a prefix of the other): cut up to "- ".
                   Needed for e.g. "Teddy Needs A Bath- Storage ..." and not for "Kid- and life-proof ties".
  3. "none":       otherwise the description is left as is (free text without prefix).

Outputs:
  data/derived/descriptions_stripped.csv   row_index, original, stripped, rule
  results/strip_prefix_checks.json         counts and sanity checks, computed on all rows

Run: uv run python src/02_strip_prefix.py
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV = next(p for p in (ROOT / "data/raw/Shark Tank US.csv", ROOT / "Shark Tank US.csv") if p.exists())
OUT_CSV = ROOT / "data/derived/descriptions_stripped.csv"
OUT_CHK = ROOT / "results/strip_prefix_checks.json"


def norm(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


def strip_prefix(desc, name):
    if " - " in desc:
        return desc.rsplit(" - ", 1)[1].strip(), "sep"
    if "- " in desc:
        pre, post = desc.split("- ", 1)
        a, b = norm(pre), norm(name)
        if a and b and (a.startswith(b) or b.startswith(a)):
            return post.strip(), "sep_nospace"
    return desc, "none"


df = pd.read_csv(CSV)
res = [strip_prefix(d, n) for d, n in zip(df["Business Description"], df["Startup Name"])]
out = pd.DataFrame({
    "row_index": df.index,
    "original": df["Business Description"],
    "stripped": [r[0] for r in res],
    "rule": [r[1] for r in res],
})

# Sanity checks
changed = out["rule"] != "none"
is_suffix = [o.endswith(s) for o, s in zip(out["original"], out["stripped"])]
name_in = lambda col: int(sum(norm(n) in norm(d) for n, d in zip(df["Startup Name"], out[col])))
word_count = out["stripped"].str.split().str.len()

checks = {
    "n_rows": len(out),
    "rows_by_rule": out["rule"].value_counts().to_dict(),
    "stripped_is_always_a_suffix_of_original": bool(all(is_suffix)),
    "unchanged_rows_identical": bool((out.loc[~changed, "original"] == out.loc[~changed, "stripped"]).all()),
    "empty_after_strip_rows": out.index[out["stripped"] == ""].tolist(),
    "name_inside_description_before": name_in("original"),
    "name_inside_description_after": name_in("stripped"),
    "rows_still_containing_name_after": out.index[
        [norm(n) in norm(d) and norm(n) != "" for n, d in zip(df["Startup Name"], out["stripped"])]
    ].tolist(),
    "words_before_median": float(out["original"].str.split().str.len().median()),
    "words_after_median": float(word_count.median()),
    "words_after_le3_rows": int((word_count <= 3).sum()),
    "distinct_stripped_values": int(out["stripped"].nunique()),
    "note": "name_inside is the same approximate normalised substring match as in 01_taxonomy.py",
}

OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
OUT_CHK.parent.mkdir(parents=True, exist_ok=True)
out.to_csv(OUT_CSV, index=False)
OUT_CHK.write_text(json.dumps(checks, indent=2, ensure_ascii=False))
print(json.dumps(checks, indent=2, ensure_ascii=False))
