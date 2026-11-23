"""Blinded, resumable experimental calls (plan v2). Each call uses a fresh CLI process.

Per pitch: five persona calls and five plain (generic, no persona) calls, all
independent, all on the same blind card. No call sees another call's answer.
"""
import json
import math
from pathlib import Path

import pandas as pd

from .preparation import CARD_FIELDS
from .storage import ROOT, append_jsonl, digest, now, protocol_hash, read_json, read_jsonl, write_json
from .transport import auth_status, claude_command, invoke, parse_events

INVESTORS = ("visionary", "value", "consumer", "skeptic", "impact")
PLAIN_ROLE = "generic"
PLAIN_REPEATS = 5
CORE_STAGES = ("initial",)
CALLS_PER_PITCH = len(INVESTORS) + PLAIN_REPEATS
CANARY_CARD = {"pitch_id": "p-canary-invented", "industry": "Invented Category",
               "description": "invented test product, not a real pitch", "ask_amount": 50000,
               "equity_pct": 10.0, "valuation": 500000.0}
PREDICTION_SCHEMA = {"type": "object", "additionalProperties": False,
    "properties": {"pitch_id": {"type": "string"}, "p_deal": {"type": "number", "minimum": 0, "maximum": 1},
                   "decision": {"type": "string", "enum": ["deal", "no_deal"]},
                   "reason": {"type": "string", "maxLength": 1600},
                   "evidence": {"type": "array", "items": {"type": "string", "enum": list(CARD_FIELDS)[1:]}},
                   "missing": {"type": "array", "items": {"type": "string"}}},
    "required": ["pitch_id", "p_deal", "decision", "reason", "evidence", "missing"]}
RECALL_SCHEMA = {"type": "object", "additionalProperties": False,
    "properties": {"pitch_id": {"type": "string"}, "company_name": {"type": ["string", "null"]},
                   "known_outcome": {"type": ["integer", "null"], "enum": [0, 1, None]},
                   "reason": {"type": "string", "maxLength": 1600}},
    "required": ["pitch_id", "company_name", "known_outcome", "reason"]}


def validate_card(card):
    if set(card) != set(CARD_FIELDS):
        raise ValueError("Unexpected or missing fields in blind card")
    if not all(isinstance(card[k], str) for k in ("pitch_id", "industry", "description")):
        raise ValueError("Card text fields must be strings; empty description is permitted")
    for key in ("ask_amount", "equity_pct", "valuation"):
        if isinstance(card[key], bool) or not isinstance(card[key], (int, float)) or not math.isfinite(card[key]):
            raise ValueError("Non-finite numeric input")
    if card["ask_amount"] < 0 or not 0 < card["equity_pct"] <= 100:
        raise ValueError("Invalid ask/equity")
    if not math.isclose(card["valuation"], card["ask_amount"] / (card["equity_pct"] / 100), rel_tol=1e-9, abs_tol=1e-9):
        raise ValueError("Valuation is not consistent with offer")


def validate_response(response, pitch_id, recall=False):
    schema = RECALL_SCHEMA if recall else PREDICTION_SCHEMA
    if set(response) != set(schema["required"]) or response.get("pitch_id") != pitch_id:
        raise ValueError("Response keys or pitch_id do not match")
    if not isinstance(response["reason"], str) or not response["reason"].strip() or len(response["reason"]) > 1600:
        raise ValueError("Reason must be a nonempty bounded string")
    if recall:
        if response["company_name"] is not None and not isinstance(response["company_name"], str):
            raise ValueError("Invalid recalled company")
        value = response["known_outcome"]
        if value is not None and (type(value) is not int or value not in (0, 1)):
            raise ValueError("Invalid recalled outcome")
        return
    p = response["p_deal"]
    if type(p) not in (int, float) or not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError("Invalid probability; never coerce a missing response to zero")
    if response["decision"] not in ("deal", "no_deal"):
        raise ValueError("decision must be 'deal' or 'no_deal'")
    for key in ("evidence", "missing"):
        if not isinstance(response[key], list) or not all(isinstance(x, str) for x in response[key]):
            raise ValueError("Expected arrays of strings")
    if set(response["evidence"]) - set(CARD_FIELDS[1:]):
        raise ValueError("Evidence must reference permitted card fields")


def core_calls(card, call):
    """Ten independent calls; the payload is only the card, never a peer answer."""
    validate_card(card)
    for role in INVESTORS:
        call("initial", role, 0, {"card": card})
    for repeat in range(PLAIN_REPEATS):
        call("initial", PLAIN_ROLE, repeat, {"card": card})


STAGE_INSTRUCTIONS = {
    "initial": "Assess independently using only the card. Return the probability of the historical agreement and your forced deal/no_deal call, not your personal willingness to invest.",
    "recall_blind": "Memory diagnostic AFTER prediction freeze. From this anonymized card, state a company you actually recognize and the historical agreement you recall. Use null when unknown; do not guess solely to fill fields.",
    "recall_named": "Memory diagnostic AFTER prediction freeze. Given this company name and card, state any historical agreement you actually recall. Use null when unknown. No web or tools.",
}


class BudgetReached(RuntimeError):
    pass


class Runner:
    def __init__(self, root, run_id, max_calls):
        self.root = Path(root)
        if not run_id or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in run_id):
            raise ValueError("Use a simple run identifier")
        self.run_id = run_id
        self.directory = self.root / "data/derived/runs" / run_id
        self.calls_file = self.directory / "calls.jsonl"
        self.config = read_json(self.root / "config/protocol.json")
        self.agents = read_json(self.root / "config/agents.json")
        self.hash = protocol_hash(self.root)
        self.max_calls = max_calls
        self.used = 0
        self.records = read_jsonl(self.calls_file)
        if any(r.get("protocol_hash") != self.hash or r.get("model") != self.config["model"] for r in self.records):
            raise ValueError("Run belongs to a different protocol/model; never silently mix runs")
        self.success = {}
        for record in self.records:
            if record["status"] == "ok":
                if record["call_id"] in self.success:
                    raise ValueError("Duplicate successful call")
                self.success[record["call_id"]] = record

    def call(self, pitch_id, stage, role, repeat, payload):
        validate_card(payload["card"])
        call_id = f"{pitch_id}:{stage}:{role}:{repeat}"
        base_stage = "initial" if stage == "canary" else stage
        recall = stage.startswith("recall_")
        schema = RECALL_SCHEMA if recall else PREDICTION_SCHEMA
        system = self.agents["common_prompt"] + "\n" + self.agents["profiles"][role]["prompt"] + "\n" + STAGE_INSTRUCTIONS[base_stage]
        prompt_hash = digest({"system": system, "payload": payload, "schema": schema})
        if call_id in self.success:
            old = self.success[call_id]
            if old["prompt_hash"] != prompt_hash:
                raise ValueError("Cached call no longer matches its exact prompt")
            validate_response(old["response"], pitch_id, recall)
            return old["response"]
        previous = [r for r in self.records if r["call_id"] == call_id]
        remaining = self.config["max_attempts_per_call"] - len(previous)
        if remaining <= 0:
            raise ValueError(f"Attempt limit reached for {call_id}; inspect retained errors")
        for attempt in range(len(previous) + 1, len(previous) + remaining + 1):
            if self.used >= self.max_calls:
                raise BudgetReached("Requested call limit reached; rerun resumes completed calls")
            self.used += 1
            record = {"call_id": call_id, "pitch_id": pitch_id, "stage": stage, "role": role, "repeat": repeat,
                      "attempt": attempt, "model": self.config["model"], "protocol_hash": self.hash,
                      "prompt_hash": prompt_hash, "started_at": now(), "system_prompt": system,
                      "payload": payload, "schema": schema, "status": "error", "response": None}
            # Persist intent before launching; interrupted/unknown calls cannot silently disappear.
            append_jsonl(self.directory / "requests.jsonl", {k: v for k, v in record.items() if k != "response"})
            raw = invoke(self.config["model"], system, payload, schema, self.config["effort"], self.config["timeout_seconds"])
            record["transport"] = raw
            fatal = False
            try:
                if raw["returncode"] or raw["canary_leaked"]:
                    fatal = True
                    raise ValueError("CLI failure, timeout, or isolation canary leak; stop without automatic retry")
                events = [json.loads(line) for line in raw["stdout"].splitlines() if line.strip()]
                try:
                    response = parse_events(events, self.config["model"])
                except ValueError:
                    fatal = True
                    raise
                validate_response(response, pitch_id, recall)
                record.update(status="ok", response=response)
            except (ValueError, TypeError) as error:
                record["error"] = str(error)
            record["finished_at"] = now()
            append_jsonl(self.calls_file, record)
            self.records.append(record)
            if record["status"] == "ok":
                self.success[call_id] = record
                return record["response"]
            if fatal:
                raise RuntimeError(record["error"])
        raise ValueError(f"No valid response for {call_id}; attempts retained")


MIN_EVALUATION_PITCHES = 150
NAME_SEPARATORS = (",", "&", "/", ";", " and ")


def selected_data(root, phase):
    """Pitches of a phase in processing order: sorted by opaque pitch_id.

    pitch_id is a seeded hash of the row index, so this order is random with
    respect to season, company and outcome. An evaluation stopped early is
    therefore a random subset (plan v2 stopping rule), not the oldest seasons.
    """
    private = pd.read_csv(root / "data/derived/private.csv", keep_default_na=False)
    cards = {card["pitch_id"]: card for card in read_jsonl(root / "data/derived/blind.jsonl")}
    selection = private.loc[private["split"].eq("pilot" if phase == "pilot" else "evaluation")]
    if phase == "memory":
        selection = selection.loc[selection["secondary"].astype(str).str.lower().eq("true")]
    return selection.sort_values("pitch_id", kind="stable"), cards


def _letters(value):
    return "".join(c for c in str(value).casefold() if c.isalnum())


def founder_in_company_name(startup_name, entrepreneur_names):
    """True / False / None (founder names not recorded). Local check; names never reach a model.

    Any founder name part of three or more letters found inside the normalized
    company name counts as a match. Deliberately broad: a false match only
    skips one probe.
    """
    if entrepreneur_names is None or pd.isna(entrepreneur_names) or not str(entrepreneur_names).strip():
        return None
    text = str(entrepreneur_names)
    for separator in NAME_SEPARATORS:
        text = text.replace(separator, " ")
    company = _letters(startup_name)
    return any(len(_letters(part)) >= 3 and _letters(part) in company for part in text.split())


def named_probe_plan(root, selection):
    """Which memory pitches may receive the company name: founder names known and not in it."""
    raw = pd.read_csv(Path(root) / "data/raw/Shark Tank US.csv", usecols=["Startup Name", "Entrepreneur Names"])
    rows = raw.loc[selection["row_index"].to_numpy()]
    if rows["Startup Name"].astype(str).tolist() != selection["startup_name"].astype(str).tolist():
        raise ValueError("private.csv row_index no longer matches the raw file")
    status = [founder_in_company_name(n, e) for n, e in zip(rows["Startup Name"], rows["Entrepreneur Names"])]
    return pd.Series(["skip_founder_unknown" if v is None else "skip_founder_in_name" if v else "run" for v in status],
                     index=selection.index)


def freeze(root, pilot_run):
    """Needs a complete pilot under the current protocol and the user's per-pitch approval."""
    root = Path(root)
    calls = read_jsonl(root / f"data/derived/runs/{pilot_run}/calls.jsonl")
    expected_hash = protocol_hash(root)
    pilot, _ = selected_data(root, "pilot")
    for pitch_id in pilot["pitch_id"]:
        selected = [r for r in calls if r["pitch_id"] == pitch_id and r["stage"] in CORE_STAGES and r["status"] == "ok"]
        if len(selected) != CALLS_PER_PITCH or any(r["protocol_hash"] != expected_hash for r in selected):
            raise ValueError("Complete the entire pilot under the current protocol before freezing")
    review_path = root / "data/derived/pilot_review.csv"
    review = pd.read_csv(review_path, keep_default_na=False)
    if set(review["pitch_id"]) != set(pilot["pitch_id"]) or review["pitch_id"].duplicated().any():
        raise ValueError("Pilot review must have exactly one row per pilot pitch")
    if not review["verdict"].eq("approved").all():
        raise ValueError("The user must mark every pilot pitch 'approved' after reading the scribe summary")
    record = {"protocol_hash": expected_hash, "model": read_json(root / "config/protocol.json")["model"],
              "pilot_run": pilot_run, "frozen_at": now(), "pilot_review_sha256": digest(review_path.read_bytes())}
    target = root / "data/derived/frozen_protocol.json"
    if target.exists() and read_json(target)["protocol_hash"] != expected_hash:
        raise ValueError("Protocol already frozen at another version")
    if not target.exists():
        write_json(target, record)
    return record


def require_freeze(root):
    frozen = read_json(root / "data/derived/frozen_protocol.json")
    if frozen["protocol_hash"] != protocol_hash(root):
        raise ValueError("Protocol/data/code changed after freeze")
    return frozen


def lock_predictions(root, run_id, n_pitches=None):
    """Lock the first n_pitches of the evaluation in processing order (default: all).

    Every call slot of a locked pitch must be answered or out of attempts; a slot
    that failed every allowed attempt stays missing (reported, never 'no deal').
    Stopping early is allowed only at n_pitches >= MIN_EVALUATION_PITCHES, and the
    locked pitches are always a prefix of the pre-fixed random order.
    """
    root = Path(root)
    require_freeze(root)
    runner = Runner(root, run_id, 0)
    selection, _ = selected_data(root, "evaluation")
    order = selection["pitch_id"].tolist()
    if n_pitches is None:
        n_pitches = len(order)
    elif not MIN_EVALUATION_PITCHES <= n_pitches <= len(order):
        raise ValueError(f"An early stop must keep between {MIN_EVALUATION_PITCHES} and {len(order)} pitches")
    locked = order[:n_pitches]
    slots = [("initial", r, 0) for r in INVESTORS] + [("initial", PLAIN_ROLE, k) for k in range(PLAIN_REPEATS)]
    unfinished, exhausted = [], []
    for pitch_id in locked:
        for stage, role, repeat in slots:
            call_id = f"{pitch_id}:{stage}:{role}:{repeat}"
            if call_id in runner.success:
                continue
            tries = sum(r["call_id"] == call_id for r in runner.records)
            (exhausted if tries >= runner.config["max_attempts_per_call"] else unfinished).append(call_id)
    if unfinished:
        raise ValueError(f"{len(unfinished)} calls of the first {n_pitches} pitches still have attempts left; finish them first")
    core = [r for r in runner.records if r["stage"] in CORE_STAGES and r["pitch_id"] in set(locked)]
    record = {"locked_at": now(), "protocol_hash": runner.hash, "core_sha256": digest(core), "run_id": run_id,
              "order": "sorted by opaque pitch_id", "n_pitches": n_pitches, "n_planned": len(order),
              "pitch_ids": locked, "answered_calls": n_pitches * len(slots) - len(exhausted),
              "missing_calls": exhausted}
    destination = runner.directory / "predictions_lock.json"
    if destination.exists():
        old = read_json(destination)
        if old["core_sha256"] != record["core_sha256"] or old["pitch_ids"] != locked:
            raise ValueError("Predictions already locked with different content or sample")
        return old
    write_json(destination, record)
    return record


def check_subscription(root):
    status = auth_status()
    if not status.get("loggedIn") or status.get("authMethod") not in {"claude.ai", "oauth", "oauth_token"}:
        raise RuntimeError("Claude subscription login unavailable. Run claude auth login in your terminal; no API fallback.")
    acknowledgement = root / "data/derived/subscription_check.json"
    if not acknowledgement.exists() or read_json(acknowledgement).get("extra_usage_disabled") is not True:
        raise RuntimeError("Confirm extra usage is disabled in your account before live calls (preflight --confirm-no-extra-usage)")
    return status


def preflight(root, confirm_no_extra_usage=False):
    root = Path(root)
    status = auth_status()
    if confirm_no_extra_usage:
        write_json(root / "data/derived/subscription_check.json", {"extra_usage_disabled": True, "confirmed_at": now(), "source": "user confirmation; not independently observable via CLI"})
    canary = root / "results/canary.json"
    canary_status = read_json(canary)["status"] if canary.exists() else "not_run"
    summary = {"checked_at": now(), "producer": "src/05_run_experiment.py", "auth": status,
               "live_canary_test": canary_status, "model_verified_by_live_call": canary_status == "pass",
               "subscription_confirmation": (root / "data/derived/subscription_check.json").exists()}
    write_json(root / "results/preflight.json", summary)
    return summary


def canary(root, run_id="canary"):
    """One live call on an invented card: checks model identity, disabled tools and file isolation."""
    root = Path(root)
    check_subscription(root)
    runner = Runner(root, run_id, 1)
    result = {"producer": "src/05_run_experiment.py", "run_id": run_id, "checked_at": now(),
              "card": "invented, not from the dataset", "model_requested": runner.config["model"]}
    try:
        runner.call(CANARY_CARD["pitch_id"], "canary", PLAIN_ROLE, 0, {"card": CANARY_CARD})
        result["status"] = "pass"
    except (ValueError, RuntimeError, BudgetReached) as error:
        result.update(status="fail", error=str(error))
    last = runner.records[-1] if runner.records else {}
    result["attempt_status"] = last.get("status")
    write_json(root / "results/canary.json", result)
    return result


def review_form(root, runner):
    """Pilot approval form for the user: one row per pitch, verdict left empty.

    The user fills verdict with 'approved' or 'fix_needed' after reading the scribe
    summary. Code never fills a verdict; a pitch whose answers changed loses its old verdict.
    """
    destination = root / "data/derived/pilot_review.csv"
    rows = {}
    for r in runner.records:
        if r["status"] == "ok" and r["stage"] in CORE_STAGES:
            rows.setdefault(r["pitch_id"], []).append(r["prompt_hash"] + digest(r["response"]))
    if not rows:
        return
    frame = pd.DataFrame([{"pitch_id": pid, "answers_sha256": digest(sorted(v)), "n_answers": len(v),
                           "verdict": "", "notes": ""} for pid, v in sorted(rows.items())])
    if destination.exists():
        old = pd.read_csv(destination, keep_default_na=False).set_index("pitch_id")
        for i, r in frame.iterrows():
            if r["pitch_id"] in old.index and old.loc[r["pitch_id"], "answers_sha256"] == r["answers_sha256"]:
                frame.loc[i, ["verdict", "notes"]] = old.loc[r["pitch_id"], ["verdict", "notes"]].tolist()
    frame.to_csv(destination, index=False)


def execute(root, phase, run_id, max_calls=10, dry_run=False):
    root = Path(root)
    selection, cards = selected_data(root, phase)
    for pitch_id in selection["pitch_id"]:
        validate_card(cards[pitch_id])
    named = named_probe_plan(root, selection) if phase == "memory" else None
    if dry_run:
        planned = (len(selection) + int(named.eq("run").sum())) if phase == "memory" else CALLS_PER_PITCH * len(selection)
        summary = {"phase": phase, "run_id": run_id, "n_pitches": len(selection), "live_calls": 0,
                   "mode": "request_plan_only", "model": read_json(root / "config/protocol.json")["model"],
                   "order": "sorted by opaque pitch_id (seeded random order)", "planned_calls": planned,
                   "pitch_ids": selection["pitch_id"].tolist()}
        if phase == "memory":
            summary["named_probe"] = {k: int(v) for k, v in named.value_counts().sort_index().items()}
            summary["note"] = ("blind probe on every memory pitch; named probe only where founder names are recorded "
                               "and none appears in the company name. Counts before the evaluation lock; the live "
                               "phase keeps only locked pitches.")
        else:
            summary["calls_per_pitch"] = CALLS_PER_PITCH
        write_json(root / f"results/dry_run_{phase}.json", summary)
        return summary
    if phase != "pilot":
        require_freeze(root)
    check_subscription(root)
    if phase == "memory":
        # Memory probes run in their own run directory, only after the evaluation predictions are locked,
        # and only on memory pitches that are part of the locked sample.
        lock = root / "data/derived/runs" / run_id.removesuffix("-memory") / "predictions_lock.json"
        if not run_id.endswith("-memory") or not lock.exists():
            raise ValueError("Use --run-id <evaluation-run>-memory after lock-predictions on that evaluation run")
        keep = selection["pitch_id"].isin(read_json(lock)["pitch_ids"])
        selection, named = selection.loc[keep], named.loc[keep]
    runner = Runner(root, run_id, max_calls)
    status = "complete"
    try:
        for _, row in selection.iterrows():
            pid, card = row["pitch_id"], cards[row["pitch_id"]]
            call = lambda stage, role, repeat, payload: runner.call(pid, stage, role, repeat, payload)
            if phase == "memory":
                call("recall_blind", PLAIN_ROLE, 0, {"card": card})
                if named.loc[row.name] == "run":
                    call("recall_named", PLAIN_ROLE, 0, {"card": card, "company_name": row["startup_name"]})
            else:
                core_calls(card, call)
    except BudgetReached:
        status = "paused_at_call_limit"
    finally:
        if phase == "pilot":
            review_form(root, runner)
        write_json(runner.directory / "status.json", {"phase": phase, "run_id": run_id, "status": status if status != "complete" else "inspect_completion", "new_attempts": runner.used, "updated_at": now()})
    summary = {"phase": phase, "run_id": run_id, "status": status, "new_attempts": runner.used,
               "successful_calls": len(runner.success), "protocol_hash": runner.hash}
    write_json(runner.directory / "status.json", summary)
    return summary
