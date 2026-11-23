import json
import tempfile
import unittest
from pathlib import Path

from my_analysis import experiment


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.card = {"pitch_id": "p-test", "industry": "Other", "description": "", "ask_amount": 100., "equity_pct": 10., "valuation": 1000.}

    def test_prompts_name_the_same_response_keys_as_the_validator(self):
        # Regression: the prompt once asked for evidence_fields/missing_fields while the
        # validator and JSON schema required evidence/missing.
        root = Path(__file__).resolve().parent.parent
        agents = json.loads((root / "config/agents.json").read_text())
        keys = ", ".join(experiment.PREDICTION_SCHEMA["required"])
        self.assertIn(f"exactly {keys}.", agents["common_prompt"])
        self.assertNotIn("evidence_fields", json.dumps(agents))
        self.assertNotIn("missing_fields", json.dumps(agents))

    def test_unknown_card_field_is_rejected(self):
        with self.assertRaises(ValueError):
            experiment.validate_card(dict(self.card, got_deal=1))

    def test_response_id_and_probability_must_be_valid(self):
        valid = {"pitch_id": "p-test", "p_deal": .5, "decision": "no_deal", "reason": "Limited information", "evidence": ["ask_amount"], "missing": ["sales"]}
        experiment.validate_response(valid, "p-test")
        for value in ["maybe", None, 1, "Deal"]:
            with self.assertRaises(ValueError):
                experiment.validate_response(dict(valid, decision=value), "p-test")
        with self.assertRaises(ValueError):
            experiment.validate_response({k: v for k, v in valid.items() if k != "decision"}, "p-test")
        for value in [True, -1, 2, float("nan"), "0.5"]:
            with self.assertRaises(ValueError):
                experiment.validate_response(dict(valid, p_deal=value), "p-test")
        with self.assertRaises(ValueError):
            experiment.validate_response(dict(valid, pitch_id="wrong"), "p-test")

    def test_transport_command_disables_tools_memory_and_resumption(self):
        command = experiment.claude_command("model-fixed", "prompt", {}, "medium")
        for flag in ["--safe-mode", "--no-session-persistence", "--strict-mcp-config", "--disable-slash-commands"]:
            self.assertIn(flag, command)
        self.assertEqual(command[command.index("--tools") + 1], "")
        self.assertNotIn("--resume", command)
        self.assertNotIn("--fallback-model", command)

    def test_model_drift_and_tool_calls_are_rejected(self):
        events = [{"type": "system", "subtype": "init", "model": "fixed", "tools": []},
                  {"type": "result", "subtype": "success", "structured_output": {"x": 1}, "modelUsage": {"fixed": {}}}]
        self.assertEqual(experiment.parse_events(events, "fixed")["x"], 1)
        events[0]["model"] = "changed"
        with self.assertRaises(ValueError):
            experiment.parse_events(events, "fixed")
        events[0]["model"] = "fixed"
        events.insert(1, {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read"}]}})
        with self.assertRaises(ValueError):
            experiment.parse_events(events, "fixed")

    def test_pipeline_requests_five_personas_and_five_plain_calls_on_card_only(self):
        seen = []
        def call(stage, role, repeat, payload):
            seen.append((stage, role, repeat, payload))
            return {"pitch_id": "p-test", "p_deal": .5, "reason": "OK", "evidence": [], "missing": []}
        experiment.core_calls(self.card, call)
        self.assertEqual(len(seen), experiment.CALLS_PER_PITCH)
        self.assertEqual(len(seen), 10)
        personas = [(role, repeat) for stage, role, repeat, _ in seen if role in experiment.INVESTORS]
        plain = [repeat for stage, role, repeat, _ in seen if role == experiment.PLAIN_ROLE]
        self.assertEqual(personas, [(r, 0) for r in experiment.INVESTORS])
        self.assertEqual(plain, [0, 1, 2, 3, 4])
        # No call may see another call's answer: the payload is exactly the card.
        for stage, _, _, payload in seen:
            self.assertEqual(stage, "initial")
            self.assertEqual(payload, {"card": self.card})

    def test_config_has_no_v1_debate_profiles(self):
        root = Path(__file__).resolve().parent.parent
        agents = json.loads((root / "config/agents.json").read_text())
        self.assertNotIn("chair", agents["profiles"])
        self.assertEqual(agents["investor_order"], list(experiment.INVESTORS))
        text = json.dumps(agents).lower()
        for word in ("debate", "bull", "bear", "chair"):
            self.assertNotIn(word, text)

    def test_lock_accepts_exhausted_calls_but_not_unfinished_ones(self):
        import pandas as pd
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "config").mkdir()
            (root / "data/derived/runs/r").mkdir(parents=True)
            (root / "src").mkdir()
            (root / "config/protocol.json").write_text(json.dumps({"model": "m", "max_attempts_per_call": 2}))
            (root / "config/agents.json").write_text("{}")
            (root / "data/derived/blind.jsonl").write_text(json.dumps(self.card) + "\n")
            pd.DataFrame([{"pitch_id": "p-test", "split": "evaluation", "secondary": False}]).to_csv(
                root / "data/derived/private.csv", index=False)
            phash = experiment.protocol_hash(root)
            (root / "data/derived/frozen_protocol.json").write_text(json.dumps({"protocol_hash": phash}))
            def rec(role, repeat, status):
                return {"call_id": f"p-test:initial:{role}:{repeat}", "pitch_id": "p-test", "stage": "initial",
                        "role": role, "repeat": repeat, "status": status, "model": "m", "protocol_hash": phash,
                        "response": {"p_deal": .5} if status == "ok" else None}
            rows = [rec(r, 0, "ok") for r in experiment.INVESTORS] + [rec("generic", k, "ok") for k in range(4)]
            rows += [rec("generic", 4, "error")]
            path = root / "data/derived/runs/r/calls.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in rows))
            with self.assertRaisesRegex(ValueError, "attempts left"):
                experiment.lock_predictions(root, "r")
            path.write_text("".join(json.dumps(r) + "\n" for r in rows + [rec("generic", 4, "error")]))
            lock = experiment.lock_predictions(root, "r")
            self.assertEqual(lock["missing_calls"], ["p-test:initial:generic:4"])
            self.assertEqual(lock["answered_calls"], 9)

    def test_founder_name_check_is_broad_and_unknown_is_not_false(self):
        check = experiment.founder_in_company_name
        self.assertTrue(check("Smith Family Foods", "Anna Smith"))
        self.assertTrue(check("JoJo's Treats", "Jo Bell, Jojo Bell"))
        self.assertFalse(check("Rocket Socks", "Anna Smith & Bob Lee"))
        self.assertIsNone(check("Rocket Socks", None))
        self.assertIsNone(check("Rocket Socks", "  "))

    def test_processing_order_is_by_opaque_id_not_file_order(self):
        root = Path(__file__).resolve().parent.parent
        selection, _ = experiment.selected_data(root, "evaluation")
        self.assertEqual(selection["pitch_id"].tolist(), sorted(selection["pitch_id"]))
        self.assertGreater(selection["season"].head(20).nunique(), 1)

    def test_canary_card_is_valid_and_invented(self):
        experiment.validate_card(experiment.CANARY_CARD)
        self.assertIn("invented", experiment.CANARY_CARD["pitch_id"])


if __name__ == "__main__":
    unittest.main()
