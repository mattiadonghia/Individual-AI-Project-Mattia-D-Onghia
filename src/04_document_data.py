"""Document every source column without exporting any individual values.

Run: uv run python src/04_document_data.py
Sole producer of results/data_dictionary.json and data/README.md.
Definitions are curated; roles come from taxonomy.json; all counts and inferred
storage types come from pandas. Markdown and console counts use the saved JSON.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PRODUCER = "src/04_document_data.py"

# Source semantics, not observations or examples from individual records.
DEFINITIONS = {
    "Season Number": ("Season containing the pitch.", "season identifier"),
    "Episode Number": ("Episode identifier as supplied; numbering is not reinterpreted.", "episode identifier"),
    "Pitch Number": ("Source pitch sequence identifier; not the blinded pitch_id.", "pitch identifier"),
    "Original Air Date": ("Original broadcast date recorded by the source; not parsed or corrected here.", "calendar date as supplied"),
    "Startup Name": ("Company name used locally for normalized company grouping; hidden from prediction agents.", "text"),
    "Industry": ("Source industry category supplied on the blinded card.", "category"),
    "Business Description": ("Source business description; the separate preparation pipeline removes only the approved prefix.", "text"),
    "Pitchers Gender": ("Source-reported gender descriptor; personal data excluded from prediction inputs.", "source category"),
    "Pitchers City": ("Source-reported pitcher city; personal data excluded from prediction inputs.", "place name"),
    "Pitchers State": ("Source-reported pitcher state; personal data excluded from prediction inputs.", "place name or code"),
    "Pitchers Average Age": ("Source age descriptor for the pitchers; not assumed to be a measured numeric average.", "source age descriptor; unit unverified"),
    "Entrepreneur Names": ("Names of entrepreneurs; personal data excluded from prediction inputs.", "text"),
    "Company Website": ("Company website and direct identity clue; excluded from prediction inputs.", "URL/text"),
    "Multiple Entrepreneurs": ("Source indicator that multiple entrepreneurs appeared; hidden context.", "indicator; source coding retained"),
    "US Viewership": ("Source-reported US broadcast audience; hidden context. Scale needs source-documentation confirmation.", "audience; assumed millions of viewers, unverified"),
    "Original Ask Amount": ("Capital requested in the original pitch; mapped to ask_amount.", "USD (protocol convention)"),
    "Original Offered Equity": ("Ownership share offered in the original pitch; mapped to equity_pct.", "percentage points"),
    "Valuation Requested": ("Requested valuation as recorded, preserved even if inconsistent; blind valuation is separately recomputed from ask and equity.", "USD (protocol convention)"),
    "Got Deal": ("Historical recorded deal/no-deal target, not a personal investment recommendation or proof of a completed investment.", "binary indicator: 1 deal, 0 no deal"),
    "Total Deal Amount": ("Total agreed deal amount recorded by the source; hidden outcome.", "USD (protocol convention)"),
    "Total Deal Equity": ("Total ownership share in the recorded deal; hidden outcome.", "percentage points"),
    "Deal Valuation": ("Deal valuation recorded by the source; loan, royalty and zero-equity arrangements can make an equity-only formula inappropriate.", "USD (protocol convention)"),
    "Number of sharks in deal": ("Number of investors participating in the recorded deal.", "investors"),
    "Investment Amount Per Shark": ("Source summary of investment amount per participating investor; do not assume equal contributions without verification.", "USD per investor (protocol convention)"),
    "Equity Per Shark": ("Source summary of equity per participating investor; individual allocations may differ.", "percentage points per investor"),
    "Royalty Deal": ("Source indication of a royalty arrangement; not a royalty rate. Missing is not silently recoded as no.", "indicator; source coding retained"),
    "Loan": ("Loan component recorded by the source; missing is not silently recoded as zero.", "USD assumed; confirm source definition"),
    "Guest Investment Amount": ("Investment amount attributed to a guest investor in the recorded deal.", "USD (protocol convention)"),
    "Guest Investment Equity": ("Equity attributed to a guest investor in the recorded deal.", "percentage points"),
    "Guest Name": ("Guest investor identity recorded with the outcome; excluded from prediction inputs.", "text"),
}


def source_path(root):
    raw = root / "data/raw/Shark Tank US.csv"
    original = root / "Shark Tank US.csv"
    if raw.exists() and original.exists() and raw.read_bytes() != original.read_bytes():
        raise ValueError("Root source and raw copy differ; refusing to choose silently")
    for path in (raw, original):
        if path.is_file():
            return path
    raise FileNotFoundError("Expected the source CSV in the project root or data/raw")


def build_dictionary(root):
    root = Path(root)
    source = source_path(root)
    taxonomy_path = root / "data/derived/taxonomy.json"
    source_bytes = source.read_bytes()
    taxonomy_bytes = taxonomy_path.read_bytes()
    taxonomy = json.loads(taxonomy_bytes)
    frame = pd.read_csv(source)
    if source.read_bytes() != source_bytes:
        raise ValueError("Source changed during documentation; no output written")

    definitions = dict(DEFINITIONS)
    for investor in taxonomy["sharks"]:
        definitions[f"{investor} Investment Amount"] = (
            "Amount attributed to the investor named in this column in the recorded deal.",
            "USD (protocol convention)",
        )
        definitions[f"{investor} Investment Equity"] = (
            "Ownership share attributed to the investor named in this column in the recorded deal.",
            "percentage points",
        )
        definitions[f"{investor} Present"] = (
            "Source indicator that the investor named in this column was present; missing is unknown, not absence.",
            "indicator; source coding retained",
        )

    assignments = [(column, role) for role, spec in taxonomy["roles"].items()
                   for column in spec["columns"]]
    assigned_counts = Counter(column for column, _ in assignments)
    if set(assigned_counts) != set(frame.columns) or any(n != 1 for n in assigned_counts.values()):
        raise ValueError("Taxonomy must assign every CSV column to exactly one role")
    if set(definitions) != set(frame.columns):
        raise ValueError("Source schema and curated definitions differ; review column definitions")
    roles = dict(assignments)
    columns = []
    for column in frame.columns:
        series = frame[column]
        missing_count = int(series.isna().sum())
        meaning, units = definitions[column]
        columns.append({
            "name": column, "meaning": meaning, "units": units,
            "dtype": str(series.dtype), "missing_count": missing_count,
            "nonmissing_count": int(series.notna().sum()),
            "distinct_nonmissing_count": int(series.nunique(dropna=True)),
            "role": roles[column],
        })
    return {
        "producer": PRODUCER,
        "source": source.relative_to(root).as_posix(),
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "taxonomy": taxonomy_path.relative_to(root).as_posix(),
        "taxonomy_sha256": hashlib.sha256(taxonomy_bytes).hexdigest(),
        "taxonomy_version": taxonomy["taxonomy_version"],
        "pandas_version": pd.__version__,
        "n_rows": int(frame.shape[0]), "n_columns": int(frame.shape[1]),
        "column_counts_by_role": dict(sorted(Counter(roles.values()).items())),
        "column_counts_by_dtype": dict(sorted(Counter(c["dtype"] for c in columns).items())),
        "missing_definition": (
            "pandas.read_csv defaults, followed by Series.isna(); empty cells and default NA tokens "
            "count as missing. Whitespace-only text is not additionally recoded. No imputation."
        ),
        "interpretation": (
            "Types are pandas storage inferences, not semantic validation. Definitions and units "
            "are curated assumptions where noted; the CSV alone cannot establish units. Missing "
            "outcome fields can be structurally inapplicable and are never assumed to mean zero. "
            "Only schema metadata and aggregate counts are exported; no row values or examples."
        ),
        "columns": columns,
    }


def render_readme(saved):
    """Render empirical values only from the already-persisted dictionary."""
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ")

    lines = [
        "# Source data dictionary", "",
        "Generated by `src/04_document_data.py`; do not edit this file by hand. "
        "Regenerate with `uv run python src/04_document_data.py`.", "",
        "Machine-readable source of every count below: "
        "[`results/data_dictionary.json`](../results/data_dictionary.json).", "",
        f"Source: `{saved['source']}`. Rows: **{saved['n_rows']}**. Columns: **{saved['n_columns']}**.",
        f"Source SHA-256: `{saved['source_sha256']}`.", "",
        f"Roles come from `{saved['taxonomy']}` (version `{saved['taxonomy_version']}`). "
        "A taxonomy role does not authorize sending the full source row or taxonomy to a model. "
        "The exact prediction allowlist and separate recall procedure are in "
        "[`docs/protocol.md`](../docs/protocol.md).", "",
        saved["missing_definition"], "", saved["interpretation"], "",
        "The source file is read without modification. This dictionary describes its original "
        "columns; it does not replace them with cleaned values. In particular, the requested "
        "valuation stays as recorded here. Prediction cards derive their valuation separately "
        "as `ask_amount / (equity_pct / 100)`.", "",
        "## Column dictionary", "",
        "| Column | Meaning | Units / coding | pandas dtype | Missing | Nonmissing | Distinct nonmissing | Role |",
        "|---|---|---|---|---:|---:|---:|---|",
    ]
    for column in saved["columns"]:
        lines.append("| " + " | ".join(cell(column[key]) for key in (
            "name", "meaning", "units", "dtype", "missing_count", "nonmissing_count",
            "distinct_nonmissing_count", "role")) + " |")
    lines += ["", "## Column counts by role", "", "| Role | Columns |", "|---|---:|"]
    lines += [f"| {cell(role)} | {count} |" for role, count in saved["column_counts_by_role"].items()]
    lines += ["", "## Column counts by inferred datatype", "", "| pandas dtype | Columns |", "|---|---:|"]
    lines += [f"| {cell(dtype)} | {count} |" for dtype, count in saved["column_counts_by_dtype"].items()]
    return "\n".join(lines) + "\n"


def main(root=ROOT):
    root = Path(root)
    result_path = root / "results/data_dictionary.json"
    readme_path = root / "data/README.md"
    dictionary = build_dictionary(root)
    result_path.parent.mkdir(parents=True, exist_ok=True)
    readme_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(dictionary, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    saved = json.loads(result_path.read_text(encoding="utf-8"))
    readme_path.write_text(render_readme(saved), encoding="utf-8")
    print(f"Wrote results/data_dictionary.json and data/README.md: "
          f"{saved['n_rows']} rows, {saved['n_columns']} columns; no row values exported.")


if __name__ == "__main__":
    main()
