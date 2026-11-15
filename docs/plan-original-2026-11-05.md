# Plan: Shark Tank Replay

Status: **draft**. Question, theory and test below are proposals to confirm before any model call.
Last updated: 2026-11-05 (Session 1).

---

## 1. What we did today (Session 1, Thu 5 Nov)

- Read the project brief (grading: analysis 50%, reflection 30%, verification 20%).
- Reviewed ideas from the brief and from the repo `ashishpatel26/500-AI-Agents-Projects`.
  Useful patterns taken from it: group chat with a moderator (AutoGen), AgentEval critic/quantifier,
  simulated users (LangGraph), reflection/critic pair, simulated market (Stockagent).
- Chose the project: **synthetic investment committee on Shark Tank pitches**
  (brief ideas 10 synthetic judges + 11 synthetic investors + 15 stakeholder debate).
- Tooling: Claude Code orchestrates the project (not OpenCode). Open point: which model judges (see 3).
- Agent mistake, worth logging in `mistakes.md`: the agent wrote a full project setup into the folder
  without being asked to execute. Caught by the user, who stopped it; the folder was restored to the
  template (overwritten files rewritten byte for byte, new files deleted). Lesson: approve the plan
  before any action that writes files.
- Dataset loaded and checked (read only, nothing modified). Findings in section 2.

## 2. Dataset check (read only)

File: `Shark Tank US.csv` (Kaggle, Thirumani), currently in the project root, **not yet in `data/raw/`**.

| Check | Result |
|---|---|
| Rows, columns | 1,274 pitches, 48 columns; no duplicate rows |
| Seasons | 1 to 14 (36 to 116 pitches per season) |
| Outcome `Got Deal` | 765 deal (60%), 509 no deal; no missing values |
| Consistency | deal = 1 always has a deal amount and deal = 0 never does |
| Ask, equity, valuation | no missing values; valuation = ask / equity in all but 2 rows |
| Industries | 16; largest Food and Beverage (276), smallest Liquor/Alcohol (8) |
| Deal rate over time | rises from 42% (season 1) to 71% (season 14) |

Columns by role:
- **Features the panel could see:** Industry, Business Description, Original Ask Amount, Original Offered Equity, Valuation Requested.
- **Outcome (never shown to the panel):** Got Deal, Total Deal Amount/Equity, Deal Valuation, Number of sharks in deal, Investment/Equity per shark, Royalty Deal, Loan, each shark's investment amount and equity, Guest Investment, Guest Name.
- **Personal data (drop before any model reads the file):** Entrepreneur Names, Pitchers City, Pitchers State, Pitchers Gender, Pitchers Average Age, Company Website.
- **Context:** Season/Episode/Pitch Number, Original Air Date, US Viewership, Multiple Entrepreneurs, shark "Present" flags.

Problems found:
1. **Descriptions are very short:** median 5 words, 226 have 3 words or fewer (e.g. "Suction tripod and mount").
   Judges would decide on a few words plus the deal terms. This is the biggest design issue.
2. **The company name is often inside the description** (about 277 of 1,274), so hiding the name column
   is not enough to stop the model recognising the company.
3. **Encoding errors** in 8 text fields (e.g. "Ryâ€™s").
4. 2 descriptions mention sharks or investing ("Shark Wheel", "cryptocurrency investing app"): false alarms, not leaks.
5. 3 companies pitched twice (CopadiVino, EchoValleyMeats, FortMagic), sometimes with different outcomes.
6. Shark "Present" flags missing for seasons 11 to 14. 1 pitch offers 100% equity.

## 3. Open decisions (to settle before Session 2)

- [ ] **Judge model.** Brief allows only GLM / DeepSeek (OpenCode), GPT-OSS via Ollama, Gemini Flash-Lite (AI Studio),
      Copilot. Ask the professor whether Claude is acceptable; otherwise GPT-OSS locally or Gemini. Write the exact
      model name here before the first call.
- [ ] **Short descriptions.** Options: (a) accept, and make "how much can a model judge from 5 words + terms" part of the question;
      (b) find a version of the dataset with longer descriptions; (c) other. Not (d): letting a model expand descriptions,
      which would inject its own knowledge.
- [ ] **Names inside descriptions.** Mask them, or keep them and measure recognition with the recall probe.
- [ ] **Sample.** Balanced (50/50) or natural (60% deal); size 150 or 200, depending on compute time.
- [ ] **Season in the baseline**, given the rising deal rate.
- [ ] Repeated companies: keep both pitches or one.

## 4. Question, theory, test (draft)

**Question.** Can a panel of synthetic investors with different theses predict which pitches got a deal,
and does a debate between them improve the prediction?

**Theory.**
- H1: the panel beats a coin flip but not a logistic regression on the deal terms. With ~5 words of description,
  the deal terms carry most of the signal.
- H2: the panel is more accurate on companies the model recognises (memory, not judgement).
- H3: the debate does not improve accuracy on split pitches; the chair tends to follow the last speaker.
- H4: personas with different theses vote more alike than their theses suggest.

**Test.** Accuracy, AUC and calibration vs coin flip and vs logistic baseline (paired bootstrap CIs);
accuracy on recognised vs unrecognised companies; McNemar test chair vs majority on split pitches, plus swapped speaking order;
Fleiss' kappa and agreement with a generic judge. Refutation thresholds to be fixed before any model call.

## 5. Steps

### Phase 1: know the dataset (Session 1, Thu 5 Nov)
- [x] Load the CSV and check rows and columns (section 2)
- [ ] Move the CSV into `data/raw/` (never edited afterwards)
- [ ] Hand-check 3 claims from the data report (brief requirement)
- [ ] Write `data/README.md`: every column, meaning, units, missing values, role

### Phase 2: question and plan (Session 1)
- [ ] Settle the open decisions in section 3
- [ ] Finalise section 4 with refutation thresholds
- [ ] Update `AGENTS.md` with the brief's starter rules and project rules (blindness, logging)

### Phase 3: design the agents (Session 2, Mon 9 Nov)
For each agent: role and thesis, exact input, JSON output, rules, what counts as failure.
- [ ] Judges: which 5 personas, plus a generic control judge
- [ ] Debate: bull, bear, chair; number of rounds; what the chair sees
- [ ] Recall probe: does the model know the company and its outcome?
- [ ] Worker agents in Claude Code: data preparation, analysis, independent audit
- [ ] Human benchmark: I judge 30 pitches myself (fund/pass) before seeing any model vote

### Phase 4: pilot and freeze
- [ ] Run the judges on 10 pitches, read every output together
- [ ] Fix prompts, then freeze them; log every change in `mistakes.md`

### Phase 5: run (Session 3, Thu 12 Nov)
- [ ] Clean data, drop personal data, build the blind file and the sample
- [ ] Logistic baseline
- [ ] Recall probe, panel, debate, debate with swapped order, second panel run (stability)
- [ ] Main analysis twice: step by step (workflow) and by the agent alone; list the choices it made without asking

### Phase 6: evaluate and verify (Session 4, Mon 16 Nov)
- [ ] Tables and figures in `results/`, each made by one script
- [ ] Headline number recomputed by hand in a spreadsheet
- [ ] Independent audit in a fresh session; re-run with the other model; sycophancy check; leakage check in the logs
- [ ] `mistakes.md` complete

### Phase 7: write-up
- [ ] Analysis, reflection, verification; every number traceable to a script and a file
