# AI log

How AI was used in this project, and how its work was checked. The summary is in [report/m7_ai_judgment.md](report/m7_ai_judgment.md).

## Tools

| Tool | Used for |
|---|---|
| Claude | Helping to build the code, notebooks, app and written drafts |
| Gemini (`gemini-3.5-flash-lite`) | Writing the SQL and the short answers on the "Ask the data" page |

## Work and checks

| Part | How it was checked | Where to look |
|---|---|---|
| M1 cleaning | Row counts before and after each step, and six checks on the cleaned data | `outputs/data_quality_log.csv`, notebook 01 |
| M2 margin | Store cost adds up to 16 stores x 56 nights x ₹2,300 | `src/margin.py`, notebook 02 |
| M3 answers | Each answer sits next to the code that produced it | notebook 03, `outputs/answers.csv` |
| M4 experiment | Group sizes and pre-launch behaviour compared, and 95% confidence intervals | notebook 04 |
| Forecast | Four methods tested on weeks they had not seen | notebook 05, `outputs/forecast_backtest.csv` |
| App | All five pages and the four ready-made questions opened without errors | `app/` |
| Chat safety | 12 unsafe or broken queries were all blocked | `tests/check_chat_safety.py` |
| Chat answers | 11 of 12 correct on the first full run | `tests/eval_ask.py`, `outputs/ask_eval.csv` |
| M6 memo | City figures recalculated from the outputs folder | `report/cfo_memo.md`, `outputs/whatif_city.csv` |

## Mistakes the AI made

| # | Mistake | Correct result |
|---|---|---|
| 1 | Advised keeping night delivery in high-volume stores | 15 of 16 stores lose money, and the other only breaks even |
| 2 | Rounded too early and gave a 14.86% lift | 14.85% |
| 3 | Said all 3,702 repeated order IDs were in both systems | 1,547 were in both, 2,155 were within one system |
| 4 | Labelled all 123 duplicate refunds as logged in both systems (step 7 of the cleaning log). Found by the second AI check | 50 were in both, 73 were within one system |
| 5 | Raised rider shortage as a risk without checking | Delivery time stays at about 12.5 minutes, even in busy hours |
| 6 | Expected a fading curve to forecast best | Repeating the last week did better: 1.27% error against 1.87% |

Recheck them with `python tests/check_ai_claims.py`.

## Chat score

- **Official score: 11 of 12**, from the first full run on 24 December 2026 with `gemini-3.5-flash-lite`. The prompt was not changed afterwards.
- **Correct:** nine questions answered with the right numbers. The chat also correctly said that its data could not answer Q10 (duplicates) and Q11 (UTC rows).
- **Wrong: Q8**, "Of customers with at least one night order, what percent placed 2 or more?" The chat said 97.97%. The correct answer is 85.72%. Its query found the night customers but then counted all their orders, day and night. It should have counted night orders only.
- **Unclear wording in Q8:** my test question did not say "2 or more night orders", so it was partly unclear. The score stays at 11 of 12, and the test was not rerun.
- **How it was scored:** the script compares the numbers in the query result with the verified answers.
- **Earlier attempt:** the same day, `gemini-3.8-flash` was overloaded and failed before answering any question, so it has no score. In the official run, three temporary server errors were retried. No wrong answer was retried.

The Q8 query:

```sql
WITH night_customers AS (
  SELECT DISTINCT customer_id FROM orders WHERE band = 'night'
), customer_orders AS (
  SELECT c.customer_id, count(o.order_id) AS order_count
  FROM night_customers c
  JOIN orders o ON c.customer_id = o.customer_id   -- missing: AND o.band = 'night'
  GROUP BY c.customer_id
)
SELECT round(100.0 * sum(CASE WHEN order_count >= 2 THEN 1 ELSE 0 END) / count(*), 2) AS repeat_rate_pct
FROM customer_orders
```

## My part

Checks I asked for:

- I asked for a full verification of all results and assumptions. That is what found the Q12 rounding error (mistake 2) and the wrong store advice (mistake 1).
- I questioned the rider shortage claim, which led to the check that removed it (mistake 5).
- I asked why store cost applies only at night. The cost sheet gives a store cost only for night-enabled stores, for the hours 00:00 to 04:00, and none for the day.
- I checked that AOV used night orders only, and asked for a before/after comparison. That led to the control-group explanation: there were no night orders before launch to compare with, so free delivery is judged against customers who paid the fee over the same weeks.

Decisions I made:

- Test rows are left out of the duplicate count: 3,685, not 3,702.
- The numbered answers (Q1 to Q12) are kept only in notebook 03.
- The chat uses Gemini's free tier, to avoid cost.

## Changes on 24 December 2026

- Claude reran the whole project in a separate copy. The results matched.
- Claude drafted the CFO memo, M7 and this log. The 4-week Mumbai trial and the 38-order target in the memo were Claude's suggestions. I kept them, labelled as proposals.
- Claude found that step 7 of the cleaning log wrongly said all 123 duplicate refunds were in both systems. Only 50 were. The label was fixed, and no numbers changed.
- Claude drafted the report and the script that builds the PDF. Its tables and code come straight from the outputs folder and notebook 03.
- Claude measured the effect of the time zone fix (notebook 01): without it, 8,769 night orders would have been counted as day orders.
- Claude wrote the README and tested its steps in a fresh copy of the repo with a new Python environment. The results matched.
- Claude ran the final check: the figures in the report and memo match the output files, a fresh copy gives the same 12 answers, and no keys are in the Git history.
- Claude found a typo in the example key file (`MINI_API_KEY`) and corrected it to `GEMINI_API_KEY`.
