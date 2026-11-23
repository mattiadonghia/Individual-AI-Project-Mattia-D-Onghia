# Shark Tank Replay: to-do until submission

Written 23 November 2026, for the office hour. Due: **Sunday 6 December, 11:59 p.m.**
Target: submit by **Friday 4 December**, keeping the weekend as a buffer.
Who: **Me** = the student; **Agent** = Claude Code. No live model call starts before the access gate (step 2).

## Questions for the professor (office hour, 23 Nov)
1. **Analysis results.** The deliverables list code, README, error analysis and reflection. Where should the analysis itself go (question, results, interpretation)? In the README, or in a separate results document?
2. **Error analysis scope.** Should it cover only the coding agent's mistakes (how they were found and fixed), or also the judge agents' prediction errors (wrong calls, unsupported claims in their reasons, recognised companies)? Plan: both, in two sections.
3. **Data in the repo.** The raw CSV includes entrepreneur names. Is it acceptable to include the dataset, or should the repo keep it out (link and hash only) and include only the derived files without personal data? Same question for the per-call records (no personal data: blind cards and model answers).
4. **Repo visibility.** Public or private repo (shared with you)?
5. **Reflection points.** Which syllabus reflection points should the one page follow?
6. **Company names in the memory probe.** May the company name be sent to the model in the recall test (28 of 50 pitches; companies named after a founder are already excluded)?
7. **Sample size.** Plan: 200 evaluation pitches, with a pre-registered early stop at 150 or more if usage limits require it. Is that acceptable?

## Week 1: run the experiment (23–29 Nov)
| Day | Who | Task | Done when |
|---|---|---|---|
| Mon 23 | Me | Office hour: questions above; note the answers | Answers in mistakes.md |
| Mon 23 | Me | Disable extra usage in the Claude account; confirm to the agent | Confirmation in chat |
| Mon 23–Tue 24 | Me | Check the AI's dataset claims by hand (results/manual_check_sheet.md, about 20 min) | data/derived/manual_checks.csv filled by me |
| Mon 23 | Agent | Preflight with confirmation, then canary (1 call, invented card) | results/canary.json = pass |
| Mon 23 | Agent | Pilot: 10 pitches, 100 calls; scribe summary | results/scribe/pilot-v2/ exists |
| Tue 24 | Me | Read the pilot summary; mark each of 10 pitches approved / fix_needed | pilot_review.csv filled by me |
| Tue 24 | Agent | Fix prompts if needed (new pilot), then freeze and commit | frozen_protocol.json |
| Tue 24–Fri 27 | Agent | Evaluation: 200 pitches, 2000 calls, blocks of 200; daily progress report | status shows complete, or early stop >= 150 decided |
| Fri 27 | Agent | Lock predictions; memory probes (up to 78 calls) | predictions_lock.json; memory run |
| Sat 28 | Agent + Me | Analysis run 1: step by step, I approve each choice | results/analysis/ |
| Sat 28 | Agent | Analysis run 2: autonomous, fresh session; list choices made without asking; audit | second results folder; results/audit.json |
| Sun 29 | Me | Recompute the headline in a spreadsheet from spreadsheet_check.csv, without the agent | My numbers and any discrepancy recorded |

## Week 2: write and submit (30 Nov–4 Dec)
| Day | Who | Task | Done when |
|---|---|---|---|
| Mon 30 | Agent | README: question, how the repo is organised, how to rerun, where each deliverable is, headline results read from results/ | README.md complete |
| Mon 30–Tue 1 | Agent + Me | Error analysis (.md): coding-agent errors from mistakes.md (where, how found, fix, lesson) and judge errors (per the professor's answer) | docs/error-analysis.md |
| Wed 2 | Me | One-page reflection following the syllabus points; agent only checks facts and numbers | docs/reflection.md |
| Thu 3 | Agent | Final checks: every number traced to a results/ file and its script; tests pass; data policy applied | Checklist ticked |
| Thu 3 | Me | Create the GitHub repo (training opt-out per the brief); agent pushes after my OK | Repo online |
| Fri 4 | Me | Download the zip; post link + zip on Blackboard | Submitted |
| Sat 5–Sun 6 | — | Buffer only | — |

## Risks
- **Usage limits:** 2000 evaluation calls on a Pro plan may take several days. Fallback, fixed in advance: lock the first N >= 150 pitches of the random order.
- **Access gate:** nothing live runs until extra usage is confirmed disabled; each day of delay shortens the evaluation.
- **Data policy:** the dataset and run records stay out of git until the professor answers question 3.
