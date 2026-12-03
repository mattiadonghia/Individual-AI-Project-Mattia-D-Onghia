# Reflection

## What I did

I tested whether five investor personas help Claude predict Shark Tank deals better than five plain calls of the same model. The code, agents and scripts were written by Claude Code under my direction: I set the rules (AGENTS.md), reviewed and approved every plan, and decided the design, the sampling, the stopping rule and every change. The pipeline ran 2000 isolated judge calls on 200 blind pitch cards and analysed them. One thread connects what follows: the parts I could check, in code or by hand, are the parts I can trust.

## What went wrong

The main result is inconclusive. The persona panel scored −0.010 against the plain panel, and both panels did worse than the rule "always say deal". The judge model leaned strongly to "no deal": it never gave a p_deal above 0.50. The pilot showed this before the freeze. I chose to freeze the protocol as it was and report the lean as a finding, rather than give the judges the base rate or keep tweaking prompts until the output looked right.

The coding agent also made its own mistakes. On 5 Nov I asked it only to look and plan, and it wrote a whole project setup into the folder; I stopped it. In run 2, an autonomous session opened two run 1 files its brief did not allow. Several numbers had no script behind them: 277 in the plan against 730 from the script, 15 against 17 in chat, and two sentences in the README draft. The code had design flaws too: JSON keys the validator would reject, a seed that did not match the config, and pitches run in season order. And the agent asked me for the reflection points when they were already in the project brief.

Most of these I would have missed without the log. I stopped the agent on 5 Nov and caught the Q5 question myself, but the wrong JSON keys, the wrong seed, the untraceable numbers and the run 2 overstep were all found and reported by the agent. I only know about them because it wrote them down. That is useful, but it also means my picture of what went wrong depends on the agent's own honesty.

## Why it went wrong

The judge's lean has a likely cause. The cards are thin: many descriptions have three words or fewer, and the prompt tells the judge to be careful with missing information. A cautious forecaster with no traction data ends up below 0.5.

The agent's mistakes follow three patterns. It writes numbers from memory or from reading output by eye, mostly when it summarises in chat or drafts prose. When a request is open, it fills the gap with action. And it keeps choices from earlier versions, like the 0.5 rule and the seed, without checking them again.

My requests were not always precise, but the bigger factor was where the rules stopped. Specific rules held: the agent never filled a human form, never gave the judges labels, and the rule against hand-typed numbers led to a script that checks the README. The problems came where no rule existed: an autonomous run opening files it was not given, and personal data left in the git history and commit email.

## What this means for relying on the agent next time

I would not rely on instructions alone. What worked were checks built into the workflow: the freeze hash, the predictions lock before the labels were joined, human review forms the agent was not allowed to fill, and a script that re-reads every number quoted in the README. The pilot found the decision-rule problem, which needed live data to show up.

I would also keep the checks a person does. I recomputed the headline in Excel without the agent and checked six of its claims about the raw data by hand. This took me about 10 hours. Everything matched, so they found no error in the agent's work. I still think they were worth it. Before them, the agent's numbers were claims, and after them I had checked them myself. They also showed that checking is not free of mistakes: my first COUNTIF returned 0 because Excel expected an Italian decimal comma.

The numbers without a file behind them came from chat and prose, not from tested code, so next time I would treat any number the agent types in chat as unverified until a results file backs it. With half the time, I would keep the checks built into the code, because they cost me nothing once written, and my own recomputation of the headline. I would drop most of the manual checks on the raw data, since all six matched.
