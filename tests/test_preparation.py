import tempfile
import unittest
from pathlib import Path

import pandas as pd

from my_analysis import preparation


class PreparationTests(unittest.TestCase):
    def test_group_partition_is_exact_reproducible_and_disjoint(self):
        frame = pd.DataFrame({
            "company_group": [f"g{i // 2}" for i in range(80)],
            "season": [i % 4 for i in range(80)],
            "got_deal": [i % 3 != 0 for i in range(80)],
        })
        chosen = preparation.sample_groups(frame, 20, 41)
        self.assertEqual(len(chosen), 20)
        self.assertEqual(chosen, preparation.sample_groups(frame, 20, 41))
        self.assertFalse(set(frame.loc[chosen, "company_group"]) &
                         set(frame.drop(chosen)["company_group"]))

    def test_impossible_group_size_fails_explicitly(self):
        frame = pd.DataFrame({"company_group": ["a", "a"], "season": [1, 1], "got_deal": [0, 1]})
        with self.assertRaises(ValueError):
            preparation.sample_groups(frame, 1, 1)

    def test_card_drops_outcomes_and_keeps_empty_description(self):
        row = {"pitch_id": "p-x", "industry": "Other", "description": "", "ask_amount": 100,
               "equity_pct": 20, "valuation": 999, "got_deal": 1, "startup_name": "SECRET"}
        card = preparation.blind_card(row)
        self.assertEqual(set(card), set(preparation.CARD_FIELDS))
        self.assertEqual(card["description"], "")
        self.assertEqual(card["valuation"], 500)
        self.assertNotIn("SECRET", str(card))

    def test_raw_import_never_overwrites_existing_different_file(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "data/raw").mkdir(parents=True)
            (root / "Shark Tank US.csv").write_bytes(b"new")
            target = root / "data/raw/Shark Tank US.csv"
            target.write_bytes(b"old")
            with self.assertRaises(ValueError):
                preparation.import_raw(root)
            self.assertEqual(target.read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()
