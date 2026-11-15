"""Read-only source transformation; one immutable source and grouped partitions."""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from .storage import ROOT, digest, read_json, write_json, write_jsonl

CARD_FIELDS = ("pitch_id", "industry", "description", "ask_amount", "equity_pct", "valuation")


def normalise(value):
    return "".join(c for c in str(value).casefold() if c.isalnum())


def import_raw(root):
    source, target = root / "Shark Tank US.csv", root / "data/raw/Shark Tank US.csv"
    if target.exists():
        if source.exists() and source.read_bytes() != target.read_bytes():
            raise ValueError("Root CSV and immutable raw copy differ; refuse to choose silently")
        return target
    if not source.exists():
        raise FileNotFoundError(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(source.read_bytes())
    return target


def sample_groups(frame, size, seed, required=()):
    """Random candidate group samples; choose closest joint season/outcome mix.

    Exact row count, entire company groups, fixed seed. No predictions are used.
    Random candidate search is deliberately bounded and reports impossible sizes.
    """
    if size < 0 or size > len(frame):
        raise ValueError("Invalid sample size")
    groups = {k: g.index.tolist() for k, g in frame.groupby("company_group", sort=True)}
    required = set(required)
    if not required.issubset(groups):
        raise ValueError("Unknown required company")
    mandatory = [i for k in sorted(required) for i in groups[k]]
    if len(mandatory) > size:
        raise ValueError("Required groups exceed sample size")
    rng = np.random.default_rng(seed)
    pool = sorted(set(groups) - required)
    strata = (frame["season"].astype(str) + ":" + frame["got_deal"].astype(int).astype(str))
    keys = sorted(strata.unique())
    codes = {k: i for i, k in enumerate(keys)}
    row_codes = {i: codes[s] for i, s in strata.items()}
    expected = strata.value_counts().reindex(keys, fill_value=0).to_numpy() / len(frame) * size
    best, score = None, float("inf")
    for _ in range(400):
        rows = mandatory.copy()
        for j in rng.permutation(len(pool)):
            candidate = groups[pool[j]]
            if len(rows) + len(candidate) <= size:
                rows.extend(candidate)
            if len(rows) == size:
                break
        if len(rows) != size:
            continue
        counts = np.bincount([row_codes[i] for i in rows], minlength=len(keys))
        loss = float(np.sum((counts - expected) ** 2 / (expected + 1)))
        if loss < score:
            best, score = rows, loss
    if best is None:
        raise ValueError("Cannot reach exact sample size without splitting a company")
    return sorted(best)


def blind_card(row):
    ask, equity = float(row["ask_amount"]), float(row["equity_pct"])
    if not np.isfinite(ask) or ask < 0 or not np.isfinite(equity) or not 0 < equity <= 100:
        raise ValueError("Invalid ask or offered equity")
    return {"pitch_id": str(row["pitch_id"]), "industry": str(row["industry"]),
            "description": str(row["description"]), "ask_amount": ask,
            "equity_pct": equity, "valuation": ask / (equity / 100)}


def prepare(root=ROOT):
    root = Path(root)
    cfg = read_json(root / "config/protocol.json")
    derived = root / "data/derived"
    target = derived / "private.csv"
    if (derived / "frozen_protocol.json").exists() or any((derived / "runs").glob("*/calls.jsonl")):
        raise ValueError("Preparation locked by experiment records; do not regenerate the sample")
    source = import_raw(root)
    raw_hash = digest(source.read_bytes())
    use = ["Startup Name", "Industry", "Business Description", "Original Ask Amount",
           "Original Offered Equity", "Valuation Requested", "Got Deal", "Season Number"]
    raw = pd.read_csv(source, usecols=use, keep_default_na=False)
    clean = pd.read_csv(derived / "descriptions_stripped.csv", keep_default_na=False)
    if clean["row_index"].tolist() != raw.index.tolist() or clean["original"].tolist() != raw["Business Description"].tolist():
        raise ValueError("Stripped descriptions are stale or misaligned; rerun script 02")
    if not raw["Got Deal"].isin([0, 1]).all():
        raise ValueError("Missing or nonbinary outcome")
    frame = pd.DataFrame({
        "pitch_id": ["p-" + hashlib.sha256(f"{cfg['seed']}:{raw_hash}:{i}".encode()).hexdigest()[:16] for i in raw.index],
        "row_index": raw.index, "startup_name": raw["Startup Name"],
        "company_group": raw["Startup Name"].map(normalise), "got_deal": raw["Got Deal"],
        "season": raw["Season Number"], "industry": raw["Industry"],
        "description": clean["stripped"], "ask_amount": raw["Original Ask Amount"],
        "equity_pct": raw["Original Offered Equity"], "source_valuation": raw["Valuation Requested"],
    })
    if (frame["company_group"] == "").any() or frame["pitch_id"].duplicated().any():
        raise ValueError("Empty company group or duplicate opaque identifier")
    cards = [blind_card(row) for row in frame.to_dict("records")]
    frame["valuation"] = [card["valuation"] for card in cards]
    frame["empty_description"] = frame["description"].eq("")
    frame["word_count"] = frame["description"].str.split().str.len()
    frame["name_match"] = [n in normalise(d) for n, d in zip(frame["company_group"], frame["description"])]
    frame["split"] = "train"
    pilot = sample_groups(frame, cfg["pilot_size"], cfg["seed"], frame.head(3)["company_group"])
    evaluation = sample_groups(frame.drop(pilot), cfg["evaluation_size"], cfg["seed"] + 1)
    frame.loc[pilot, "split"] = "pilot"
    frame.loc[evaluation, "split"] = "evaluation"
    frame["secondary"] = False
    frame.loc[sample_groups(frame.loc[evaluation], cfg["secondary_size"], cfg["seed"] + 2), "secondary"] = True
    frame["human"] = False
    frame.loc[sample_groups(frame.loc[evaluation], cfg["human_size"], cfg["seed"] + 3), "human"] = True
    assert frame.groupby("company_group")["split"].nunique().max() == 1
    # Preserve manually entered human predictions if rechecking preparation.
    human = frame.loc[frame["human"], ["pitch_id"]].copy()
    human["p_deal"] = ""
    human_path = derived / "human_predictions.csv"
    if human_path.exists():
        old = pd.read_csv(human_path, keep_default_na=False)
        if old["pitch_id"].tolist() != human["pitch_id"].tolist():
            raise ValueError("Existing human sheet belongs to a different sample")
    if target.exists():
        old = pd.read_csv(target, keep_default_na=False)
        if old["pitch_id"].tolist() != frame["pitch_id"].tolist() or old["split"].tolist() != frame["split"].tolist():
            raise ValueError("Refusing to replace a previously selected sample")
    derived.mkdir(parents=True, exist_ok=True)
    frame.to_csv(target, index=False)
    write_jsonl(derived / "blind.jsonl", cards)
    if not human_path.exists():
        human.to_csv(human_path, index=False)
    human_cards = pd.DataFrame(cards).set_index("pitch_id").loc[human["pitch_id"]].reset_index()
    human_cards.to_csv(derived / "human_cards.csv", index=False)
    checks = {"producer": "src/03_prepare.py", "source_sha256": raw_hash,
              "n_rows": len(frame), "raw_preserved": digest(source.read_bytes()) == raw_hash,
              "no_company_crosses_splits": True, "card_fields": list(CARD_FIELDS),
              "split_counts": frame["split"].value_counts().to_dict(),
              "secondary_count": int(frame["secondary"].sum()), "human_count": int(frame["human"].sum()),
              "empty_descriptions": int(frame["empty_description"].sum()),
              "remaining_name_matches": int(frame["name_match"].sum()),
              "source_valuation_mismatches": int((~np.isclose(frame["source_valuation"], frame["valuation"], rtol=.01)).sum()),
              "stratification": "bounded random grouped candidates minimizing season/outcome imbalance; not exact strata",
              "rows_dropped": 0, "row_id_join_validated": True}
    write_json(root / "results/preparation_checks.json", checks)
    summary = frame.groupby(["split", "season", "got_deal"]).size().rename("n").reset_index()
    summary.to_csv(root / "results/sample_distribution.csv", index=False)
    print("Rows retained; no empty-description filter. Details: results/preparation_checks.json")
    return checks
