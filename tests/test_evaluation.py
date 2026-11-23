"""Offline synthetic tests. Run with uv run --no-sync --offline --no-cache
python -B -m unittest discover -s tests -p test_evaluation.py -v.
"""
from __future__ import annotations

import copy
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def implementation():
    try:
        return importlib.import_module("my_analysis.evaluation")
    except ModuleNotFoundError:
        return None


def call(pitch="e1", stage="initial", role="generic", p=.8, repeat=0, **extra):
    result = dict(call_id=f"{pitch}-{stage}-{role}-{repeat}", pitch_id=pitch,
                  stage=stage, role=role, repeat=repeat, status="ok",
                  response=dict(pitch_id=pitch, p_deal=p, decision="deal" if p >= .5 else "no_deal",
                                reason="Synthetic reason", evidence=["Synthetic evidence"], missing=[]),
                  model="synthetic", protocol_hash="protocol", prompt_hash="prompt")
    result.update(extra)
    return result


def private_fixture():
    rows = []
    for i in range(16):
        rows.append(dict(pitch_id=f"t{i}", row_index=i, company_group=f"train{i}",
                         startup_name=f"Training {i}", got_deal=i % 2, season=1 + i % 3,
                         split="train", secondary=False, human=False,
                         empty_description=False, word_count=6, name_match=False,
                         industry="Food" if i % 3 else "Tech",
                         ask_amount=1000 + i * 300, equity_pct=5 + i % 4,
                         valuation=20000 + i * 1000))
    for i, (y, group) in enumerate([(1, "same"), (0, "same"), (1, "other")], 1):
        rows.append(dict(pitch_id=f"e{i}", row_index=16 + i, company_group=group,
                         startup_name=f"Example & Co {i}", got_deal=y, season=20,
                         split="evaluation", secondary=True, human=True,
                         empty_description=i == 3, word_count=0 if i == 3 else i + 1,
                         name_match=i == 1, industry="Unseen",
                         ask_amount=3000, equity_pct=10, valuation=30000))
    return pd.DataFrame(rows)


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.ev = implementation()
        self.assertIsNotNone(self.ev, "evaluation subsystem has not been implemented")

    def test_metrics_threshold_auc_ties_and_brier(self):
        got = self.ev.probability_metrics([0, 1, 0, 1], [0, .5, .5, 1])
        self.assertEqual(got["n"], 4)
        self.assertEqual(got["accuracy"], .75)
        self.assertEqual(got["auc"], .875)
        self.assertEqual(got["brier"], .125)
        self.assertEqual(got["balanced_accuracy"], .75)
        self.assertEqual((got["true_deal"], got["false_deal"], got["true_no_deal"], got["false_no_deal"]), (2, 1, 1, 0))
        self.assertIsNone(self.ev.probability_metrics([1, 1], [.1, .9])["auc"])
        self.assertEqual(self.ev.probability_metrics([0, 1], [.5, .5])["auc"], .5)

    def test_invalid_probabilities_and_labels_fail(self):
        for value in [-.01, 1.01, float("nan"), float("inf"), "0.5", True, None]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.ev.probability_metrics([1], [value])
        for labels, probs in [([2], [.5]), ([float("nan")], [.2]),
                              ([0, 1], [.2]), ([[0]], [[.2]])]:
            with self.assertRaises(ValueError):
                self.ev.probability_metrics(labels, probs)

    def test_calibration_fixed_bins_include_one_and_empty_bins(self):
        bins = self.ev.calibration_table([0, 1, 1], [0, .5, 1])
        self.assertEqual(len(bins), 10)
        self.assertEqual(sum(row["n"] for row in bins), 3)
        self.assertEqual(bins[0]["n"], 1)
        self.assertEqual(bins[5]["n"], 1)
        self.assertEqual(bins[9]["n"], 1)
        self.assertIsNone(bins[1]["mean_probability"])

    def test_cluster_bootstrap_resamples_companies_not_rows(self):
        args = ([1, 1, 1], [.9, .9, .1], [.1, .1, .9], ["a", "a", "b"])
        result = self.ev.paired_accuracy(*args, seed=19, n_boot=400)
        self.assertEqual(result, self.ev.paired_accuracy(*args, seed=19, n_boot=400))
        self.assertAlmostEqual(result["accuracy_difference"], 1 / 3)
        rng = np.random.default_rng(19)
        expected = []
        for _ in range(400):
            selected = rng.integers(0, 2, size=2)
            expected.append(sum([2, -1][j] for j in selected) /
                            sum([2, 1][j] for j in selected))
        low, high = np.quantile(expected, [.025, .975])
        self.assertEqual(result["ci_low"], low)
        self.assertEqual(result["ci_high"], high)
        self.assertEqual(result["n_clusters"], 2)
        self.assertIsNone(self.ev.paired_accuracy([1], [.9], [.1], ["a"])["ci_low"])

    def test_retries_missing_and_conflicting_successes(self):
        success = call()
        failure = call(status="error", response=None)
        book = self.ev.CallBook([failure, success, success, failure])
        self.assertEqual(book.probability("e1", "initial", "generic"), .8)
        self.assertIsNone(book.probability("e2", "initial", "generic"))
        self.assertEqual(book.stats["failed_attempts"], 1)
        self.assertEqual(book.stats["successful_slots"], 1)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.ev.CallBook([success, call(p=.1)])
        with self.assertRaises(ValueError):
            self.ev.CallBook([call(response=dict(success["response"], pitch_id="wrong"))])
        with self.assertRaises(ValueError):
            self.ev.CallBook([call(p=1.2)])

    def test_panel_requires_all_personas_and_does_not_count_retries(self):
        records = [call(role=r, p=p) for r, p in zip(self.ev.PERSONAS, [.9, .8, .6, .1, .2])]
        table = self.ev.model_predictions(private_fixture(), self.ev.CallBook(records + records))
        e1 = table.set_index("pitch_id").loc["e1"]
        self.assertEqual(e1["persona_vote"], .6)
        self.assertAlmostEqual(e1["persona_mean"], .52)
        self.assertEqual(e1["persona_skeptic_dec"], 0)
        incomplete = self.ev.model_predictions(private_fixture(), self.ev.CallBook(records[:-1]))
        self.assertTrue(pd.isna(incomplete.set_index("pitch_id").loc["e1", "persona_vote"]))

    def test_vote_uses_decisions_not_probabilities(self):
        # Five cautious answers at .4 that all choose "deal": the vote follows the decision.
        records = [call(role=r, p=.4) for r in self.ev.PERSONAS]
        for r in records:
            r["response"]["decision"] = "deal"
        table = self.ev.model_predictions(private_fixture(), self.ev.CallBook(records)).set_index("pitch_id")
        self.assertEqual(table.loc["e1", "persona_vote"], 1)
        self.assertAlmostEqual(table.loc["e1", "persona_mean"], .4)
        consistency = self.ev.decision_consistency(self.ev.CallBook(records))
        self.assertEqual(consistency["decision_contradicts_probability"], 5)
        bad = call()
        bad["response"]["decision"] = "maybe"
        with self.assertRaises(ValueError):
            self.ev.CallBook([bad])

    def test_plain_panel_uses_five_distinct_repeats(self):
        plain = [call(role="generic", p=p, repeat=k) for k, p in enumerate([.6, .6, .4, .6, .3])]
        table = self.ev.model_predictions(private_fixture(), self.ev.CallBook(plain)).set_index("pitch_id")
        self.assertAlmostEqual(table.loc["e1", "plain_mean"], .5)
        self.assertEqual(table.loc["e1", "plain_vote"], .6)
        self.assertEqual(table.loc["e1", "plain_3"], .4)
        self.assertTrue(pd.isna(table.loc["e1", "persona_mean"]))
        self.assertFalse(table.loc["e1", "both_complete"])
        with self.assertRaises(ValueError):
            self.ev.CallBook([call(role="generic", repeat=5)])
        with self.assertRaises(ValueError):
            self.ev.CallBook([call(role="visionary", repeat=1)])

    def test_baselines_fit_and_encode_training_only(self):
        data = private_fixture()
        first, metadata = self.ev.fit_baselines(data)
        changed = data.copy()
        mask = changed["split"] == "evaluation"
        changed.loc[mask, "got_deal"] = 1 - changed.loc[mask, "got_deal"]
        changed.loc[mask, "season"] = 2000
        changed.loc[mask, "industry"] = "Another unseen category"
        second, meta2 = self.ev.fit_baselines(changed)
        np.testing.assert_allclose(first["baseline_logistic"], second["baseline_logistic"])
        self.assertEqual(metadata["baseline_logistic"], meta2["baseline_logistic"])
        self.assertNotIn("Unseen", str(metadata["baseline_logistic"]["columns"]))
        self.assertNotIn("season", str(metadata["baseline_logistic"]["columns"]))
        self.assertIn("season", str(metadata["baseline_season"]["columns"]))
        self.assertEqual(set(first.pitch_id), {"e1", "e2", "e3"})
        self.assertTrue(first.baseline_logistic.between(0, 1).all())

    def test_train_only_selection_rejects_cross_split_company(self):
        frame = private_fixture()
        frame.loc[frame.pitch_id == "e1", "company_group"] = "train0"
        with self.assertRaisesRegex(ValueError, "company"):
            self.ev.fit_baselines(frame)


def script_module(filename):
    path = ROOT / "src" / filename
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location(filename.replace(".", "_"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.derived = self.root / "data/derived"
        self.derived.mkdir(parents=True)
        (self.root / "config").mkdir()
        (self.root / "config/protocol.json").write_text('{"seed": 7, "bootstrap_repetitions": 100}')
        private_fixture().to_csv(self.derived / "private.csv", index=False)
        self.analysis = script_module("07_analyze.py")
        self.assertIsNotNone(self.analysis, "analysis script has not been implemented")

    def populate(self, lock=True):
        ev = implementation()
        records = []
        # e1 (deal): personas mean .54 correct, plain mean .4 wrong.
        # e2 (no deal): both panels correct.
        # e3: one persona only and a failed plain call, so paired n is two.
        for pitch, personas, plain in [("e1", [.8, .9, .7, .2, .1], [.4] * 5),
                                       ("e2", [.1, .2, .3, .7, .6], [.2] * 5)]:
            records += [call(pitch, role=r, p=p) for r, p in zip(ev.PERSONAS, personas)]
            records += [call(pitch, role="generic", p=p, repeat=k) for k, p in enumerate(plain)]
        records += [call("e3", role="visionary"),
                    call("e3", role="generic", status="error", response=None)]
        records += [records[0], copy.deepcopy(records[-1])]
        self.run_dir = self.derived / "runs/synthetic"
        self.run_dir.mkdir(parents=True)
        (self.run_dir / "calls.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
        if lock:
            (self.run_dir / "predictions_lock.json").write_text(
                json.dumps({"run_id": "synthetic", "pitch_ids": ["e1", "e2", "e3"], "n_planned": 3}))
        return records

    def test_pending_without_run_never_autoselects(self):
        self.populate()
        self.analysis.analyze(self.root, None)
        directory = self.root / "results/analysis"
        self.assertEqual(json.loads((directory / "analysis_status.json").read_text())["status"], "pending")
        for name in ("predictions", "metrics", "spreadsheet_check", "paired_comparisons"):
            self.assertTrue(pd.read_csv(directory / f"{name}.csv").empty)

    def test_label_gate_and_stale_output_clearing(self):
        self.populate()
        self.analysis.analyze(self.root, "synthetic")
        output = self.root / "results/analysis/predictions.csv"
        self.assertFalse(pd.read_csv(output).empty)
        (self.run_dir / "predictions_lock.json").unlink()
        self.analysis.analyze(self.root, "synthetic")
        self.assertTrue(pd.read_csv(output).empty)
        status = json.loads((output.parent / "analysis_status.json").read_text())
        self.assertEqual(status["reason"], "predictions_not_locked")
        self.assertEqual((status["seed"], status["bootstrap"]), (7, 100))

    def test_primary_pair_denominators_and_spreadsheet_raw_values(self):
        self.populate()
        self.analysis.analyze(self.root, "synthetic")
        directory = self.root / "results/analysis"
        pairs = pd.read_csv(directory / "paired_comparisons.csv")
        row = pairs.query("candidate == 'persona_vote' and reference == 'plain_vote'").iloc[0]
        self.assertTrue(row["primary"])
        self.assertEqual(int(pairs["primary"].sum()), 1)
        self.assertEqual(row["n"], 2)
        self.assertEqual(row["n_total"], 3)
        self.assertEqual(row["n_missing"], 1)
        self.assertEqual(row["accuracy_difference"], .5)
        self.assertEqual(row["candidate_only_correct"], 1)
        metrics = pd.read_csv(directory / "metrics.csv").set_index("predictor")
        self.assertEqual(metrics.loc["persona_vote", "accuracy"], 1)
        self.assertEqual(metrics.loc["plain_vote", "accuracy"], .5)
        self.assertEqual(metrics.loc["plain_vote", "failed_attempts"], 1)
        self.assertEqual(metrics.loc["plain_vote", "failed_pitches"], 1)
        self.assertEqual(metrics.loc["plain_1_dec", "failed_pitches"], 1)
        sheet = pd.read_csv(directory / "spreadsheet_check.csv").set_index("pitch_id")
        ev = implementation()
        self.assertEqual(list(sheet.columns), ["got_deal", *ev.DECISION_COLUMNS, *ev.PERSONA_COLUMNS, *ev.PLAIN])
        self.assertEqual(sheet.loc["e1", "persona_visionary_dec"], 1)
        self.assertEqual(sheet.loc["e1", "plain_5_dec"], 0)
        self.assertEqual(sheet.loc["e1", "persona_visionary"], .8)
        self.assertEqual(sheet.loc["e1", "plain_5"], .4)
        self.assertTrue(pd.isna(sheet.loc["e3", "plain_1"]))
        self.assertFalse(pd.read_csv(directory / "subgroups.csv").empty)

    def test_early_stop_analyzes_only_locked_pitches(self):
        self.populate()
        (self.run_dir / "predictions_lock.json").write_text(
            json.dumps({"run_id": "synthetic", "pitch_ids": ["e1", "e2"], "n_planned": 3}))
        status = self.analysis.analyze(self.root, "synthetic")
        self.assertEqual(status["n_evaluation"], 2)
        self.assertEqual(status["locked_pitches"], 2)
        predictions = pd.read_csv(self.root / "results/analysis/predictions.csv")
        self.assertEqual(sorted(predictions.pitch_id), ["e1", "e2"])
        audit = script_module("08_audit.py")
        self.assertEqual(audit.audit(self.root, "synthetic")["status"], "pass")

    def test_memory_probes_are_scored_separately(self):
        self.populate()
        memory = self.derived / "runs/synthetic-memory"
        memory.mkdir(parents=True)
        def recall(pitch, stage, name, outcome):
            return dict(call_id=f"{pitch}-{stage}", pitch_id=pitch, stage=stage, role="generic", repeat=0,
                        status="ok", model="synthetic", protocol_hash="protocol", prompt_hash="prompt",
                        response=dict(pitch_id=pitch, company_name=name, known_outcome=outcome, reason="r"))
        rows = [recall("e1", "recall_blind", "Example and Co 1", None), recall("e1", "recall_named", None, 1),
                recall("e2", "recall_blind", None, None), recall("e2", "recall_named", None, 1),
                recall("e3", "recall_blind", None, None)]
        (memory / "calls.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        status = self.analysis.analyze(self.root, "synthetic")
        self.assertEqual(status["memory_probes"], "analyzed")
        table = pd.read_csv(self.root / "results/analysis/memory_probes.csv").set_index("pitch_id")
        self.assertTrue(table.loc["e1", "blind_company_matches"])
        self.assertTrue(table.loc["e1", "named_outcome_correct"])
        self.assertFalse(table.loc["e2", "blind_company_given"])
        self.assertFalse(table.loc["e2", "named_outcome_correct"])
        self.assertNotIn("startup_name", table.columns)
        self.assertFalse(table.loc["e3", "named_probe_run"])
        self.assertTrue(pd.isna(table.loc["e3", "named_outcome_correct"]))

    def test_independent_audit_detects_tampering(self):
        audit = script_module("08_audit.py")
        self.assertIsNotNone(audit, "audit script has not been implemented")
        self.populate()
        self.analysis.analyze(self.root, "synthetic")
        result = audit.audit(self.root, "synthetic")
        self.assertEqual(result["status"], "pass", result)
        metrics_path = self.root / "results/analysis/metrics.csv"
        metrics = pd.read_csv(metrics_path)
        metrics.loc[metrics.predictor == "plain_mean", "accuracy"] = .9
        metrics.to_csv(metrics_path, index=False)
        self.assertEqual(audit.audit(self.root, "synthetic")["status"], "fail")
        self.assertEqual(audit.audit(self.root, None)["status"], "pending")

    def test_scribe_copies_every_attempt_without_labels(self):
        scribe = script_module("06_scribe.py")
        records = self.populate()
        for r in records:
            r["payload"] = {"card": {"pitch_id": r["pitch_id"], "industry": "Food", "description": "",
                                     "ask_amount": 1, "equity_pct": 10, "valuation": 10}}
        (self.run_dir / "calls.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
        log = scribe.scribe(self.root, "synthetic")
        self.assertEqual(len(log), len(records))
        self.assertEqual(int(log.status.ne("ok").sum()), 2)
        self.assertEqual(set(log.loc[log.status.eq("ok"), "panel"]), {"persona", "plain"})
        text = (self.root / "results/scribe/synthetic/scribe_summary.md").read_text()
        self.assertIn("Plain panel (no persona)", text)
        self.assertIn("(empty description)", text)
        self.assertNotIn("got_deal", text)
        self.assertNotIn("Example & Co", text)


if __name__ == "__main__":
    unittest.main()
