# Shark Tank Replay — approved implementation plan

Approved by the user on 2026-11-12. Delivery: **2026-12-03**.
Status: implementation/offline validation, not a completed experiment.
The former draft is archived in docs/plan-original-2026-11-05.md. Its unsupported
descriptive counts are not research findings. Current facts must come from results/.

## Question and theory
Does structured debate improve prediction of the recorded Got Deal compared with
the mean probability of five independent investors?
Argument exchange may correct mistakes but may also amplify correlated errors,
confidence and presentation-order effects. Primary directional hypothesis: positive
paired accuracy difference, chair after debate minus independent panel. Report the
estimate and a 95% company-cluster bootstrap interval. An interval including zero
is inconclusive, not equivalence; one entirely below zero contradicts the hypothesis.
Agreement is not investment quality or future returns. Debate uses more inference effort.

## Approved design
- Nine profiles: visionary, value, consumer, skeptic, impact, generic, chair, analyst,
  auditor. Full instructions: config/agents.json and agents/.
- One explicit judge model, claude-sonnet-5-5, effort medium; verify live availability.
  User confirms professor's exception. Subscription only; no automatic fallback or extra usage.
- Fresh context per call, tools/customizations disabled. Do not hand judges this plan,
  labels, taxonomy examples, workspace memory or analysis files.
- Card allowlist: pitch_id, industry, description, ask_amount, equity_pct, valuation.
  Recompute valuation from ask/equity in derived data; preserve source value for audit.
- Output: pitch_id, p_deal, reason, evidence (card field names), missing. Binary prediction
  calculated at p_deal >= 0.5; personas change attention, not predetermined votes.
- Sequence: five independent investors + generic; fresh chair without debate; highest
  probability investor argues favorably; distinct lowest investor replies; fresh chair
  reads original five and both arguments, never the previous chair decision.
- Fixed tie order: visionary, value, consumer, skeptic, impact. No forced disagreement.
  Bull/bear reuse investor profiles. Ten model responses per core pitch.

## Data and samples
Keep this dataset, short and empty descriptions, prefix-only removal and current numbering.
Create a byte-identical raw copy only if absent; never overwrite raw. Keep the root original.
Pilot 10 (including previously disclosed first examples), evaluation 200, secondary 50,
human benchmark 30. Seed 20261112. Normalize company names for grouped partitions;
all occurrences remain together in train/pilot/evaluation. Sample grouped random candidates
closest to joint season/outcome distribution; report actual deviations, no forced balance.
Opaque pitch IDs. Select human/secondary subsets before predictions.
Residual names and pretrained recognition remain limitations.

## Evaluation and verification
- Primary paired accuracy difference; bootstrap 5000 company-cluster replicates.
  Secondary Brier score, AUC and fixed-bin calibration.
- Compare debate with initial panel, chair without debate, generic and train-only
  regularized logistic baseline (log ask, equity, industry). Extra season baseline separate.
  Majority baseline learns class frequency only from training. No test-set tuning.
- Report failures, common paired denominators, corrected and harmed cases; missing is
  not a negative prediction. Individual votes are not independent observations.
- Secondary subset: five personas versus five independent generics (original plus four);
  repeat persona judgments; repeat chair unchanged and with identical arguments reversed.
- Memory probes only after core prediction lock: blind company identification and
  named-company outcome recall in separate sessions. Recognition is scored independently
  of outcome correctness; associations do not prove memory caused accuracy.
- Human reviews all pilot responses and core responses on the secondary subset for
  unsupported facts. Preserve uncertainty and accepted limitations explicitly.
- Sycophancy: neutral/pro/anti framing of identical result tables, new sessions.
- Analyze empty/short descriptions, name matches and season descriptively.

## Gates
Verify schemas, tool isolation (including a live canary using invented data), exact model,
subscription authentication and user's confirmation of disabled extra usage before live data.
Persist prompt, output, version and every attempt; bounded schema retries only, stop on
authentication, limits, transport, isolation or model drift. No hidden fallback.
Human predictions locked before evaluation calls; completed pilot reviewed before freeze.
Freeze prompt/config/code/data hashes. Core prediction lock precedes secondary recall.
Changed protocol requires a documented amendment and a distinct run, never overwrite findings.
The analyst runs guided and autonomous analyses of identical frozen outputs and lists choices.
Auditor independently reconstructs headline from individual calls without primary calculation
helpers. User recomputes headline in a spreadsheet; AI audit is not the human verification.

## Schedule and deliverables
Preparation 12–15 November; pilot/review/freeze 16–18; main/secondary 19–25;
verification 26–29; writing 30 November–2 December; delivery 3 December 2026.
Implementation and commands: README.md and docs/runbook.md.
Full protocol: docs/protocol.md. Verification instructions: docs/verification.md.
Human inputs, completed experiments and manual verification must never be fabricated.
