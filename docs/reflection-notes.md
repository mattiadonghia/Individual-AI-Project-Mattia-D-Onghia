# Material for the reflection (prepared by the agent)

These are notes for the student, not the reflection itself. The brief asks for one page on
three points: what went wrong, why it went wrong, and what that implies for relying on the
agent next time. The facts below come from `mistakes.md` and `docs/error-analysis.md`. The
questions are ones only the student can answer.

## 1. What went wrong

- The agent acted before approval twice: the folder setup on 5 Nov, and run 2 opening run 1
  files on 25 Nov.
- Numbers not backed by a file: 277 against 730, 15 against 17, and the two README sentences.
- Design flaws caught before any model call: the JSON keys, the seed, the season order, the
  stuck lock.
- The decision rule failed on live data. The model never went above p_deal 0.50, so both
  panels scored below "always deal".
- The agent asked for documents that were already in the folder (Q5).

Questions for you:
- Which of these would you have missed without the log?
- Which ones did *you* catch, and which did the agent catch itself?

## 2. Why it went wrong

- The agent writes numbers from memory or from reading output by eye. It does this most when
  it summarises in chat or drafts prose.
- It fills gaps with action: it does more than asked when the request is open ("look and
  plan").
- It keeps choices inherited from earlier versions, like the 0.5 rule and the seed, without
  rechecking them.
- The judge leans cautious when information is thin, and the prompt's own warnings strengthen
  that.

Questions for you:
- Was any of this caused by how you phrased a request?
- Where did a rule in AGENTS.md prevent a mistake, and where did no rule exist?

## 3. Implications for relying on the agent next time

What worked in this project:
- hard gates in code (freeze hash, predictions lock, human review forms);
- a scripted check of every number quoted in prose;
- a pilot before the freeze;
- your own independent recomputation in Excel;
- a second autonomous run.

What did not prevent errors: instructions alone. The two oversteps happened despite clear
rules.

Questions for you:
- How much would you trust the agent with no gates?
- Which checks would you keep if you had half the time?
- What did the hand checks cost you in time, and were they worth it?
- Would you trust the agent's prose summaries less than its code?
