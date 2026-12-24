# M7: AI judgment

## Where AI helped

- **Claude** helped build the project: the code, notebooks, app and written drafts.
- **Gemini** powers the "Ask the data" page. It turns a question into one SQL query. The app runs that query on the cleaned data and shows it, so anyone can check it.

## My part

- I asked for a full check of all results and assumptions. It found the Q12 rounding error and the wrong store advice.
- I questioned claims and assumptions: the rider shortage, why store cost applies only at night, and whether AOV used night orders only.
- I made the final choices, such as leaving test rows out of the duplicate count (Q10) and using Gemini's free tier to avoid cost.

## How I checked it

- **Full rerun:** the cleaning and all five notebooks were run again in a separate copy. The results matched the saved ones.
- **One margin formula:** the notebooks and the app both take their margin from `src/margin.py`.
- **Totals that must match:** the night store cost spread over orders adds up to the full ₹2,060,800 (16 stores x 56 nights x ₹2,300).
- **Chat safety:** it can only run a single read-only query. In a test, it blocked every attempt to change data, read files or run a very slow query (`tests/check_chat_safety.py`).
- **Chat score:** 11 of 12 business questions on the first full run, using `gemini-3.5-flash-lite`. Two of the 11 were questions the app's data cannot answer, and the chat correctly said so.
- **The one wrong answer (Q8, night repeat rate):** it said 97.97%, but the answer is 85.72%. It counted all orders by night customers, including day orders, instead of night orders only. The test question was partly unclear: it did not say "2 or more night orders". I kept the score at 11 of 12. Mistakes like this are why the app always shows the query.

## Where AI was wrong

| What the AI said | What the data showed | What changed |
|---|---|---|
| Keep night delivery in high-volume stores. | 15 of 16 stores lose money. The busiest one, with 46.2 orders a night, only breaks even (₹0.25 per order). | The advice now starts with ending free delivery, then decides city by city. |
| The experiment lift is 14.86%. | It is 14.85%. The AI had rounded the two rates before dividing. | Numbers are now rounded only when shown. |
| All 3,702 repeated order IDs were logged in both systems. | Only 1,547 were. The other 2,155 repeat within one system. | The claim was dropped. |
| All 123 duplicate refunds were logged in both systems (a label in the cleaning log). | Only 50 were. The other 73 repeat within one system. | A second AI check found it. The label was fixed, and no numbers changed. |
| A rider shortage is a risk at night. | I questioned this. Delivery takes about 12.5 minutes whether a store has 1 or more than 20 orders in that hour. | The risk was removed. |
| A fading curve will forecast night orders best. | Repeating the last week had a lower average error: 1.27% against 1.87%. | The forecast repeats the last week. |

To recheck all six, run `python tests/check_ai_claims.py`.

## What I learned

The AI's mistakes sounded reasonable, and none of them caused an error message. They were found by asking "does the data show this?" and checking. AI made the work faster, but I only kept a claim once the data supported it.
