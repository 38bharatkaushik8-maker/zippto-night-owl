"""Score the "Ask the data" chat on the 12 business questions (evidence for M7).

    set GEMINI_API_KEY first, then:  python tests/eval_ask.py
Makes about 22 Gemini calls, slowly, to stay within free limits (about 5 minutes). Writes outputs/ask_eval.csv."""
import sys
import time
from pathlib import Path

import pandas as pd
from google.genai import errors

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from lib import ai  # noqa: E402

# question -> numbers that must appear in the result; None = the app should say it can't answer
CASES = {
    "How many delivered orders are there across all 16 weeks?": [316981],
    "What is net GMV (GMV minus refunds) by city since launch, ranked?": [32123771.74, 29164027.49, 17017372.66, 16815852.52],
    "What share of orders since launch are night orders, in percent?": [16.89],
    "What is the average order value of night and day orders since launch?": [475.08, 575.30],
    "What percent of night and day orders were on time since launch?": [80.31, 66.58],
    "What is the contribution margin per order for night and day since launch?": [-21.52, 97.17],
    "Which city has the most negative contribution margin per night order?": [-52.14],
    "Of customers with at least one night order, what percent placed 2 or more?": [85.72],
    "What is the refund rate for night and day orders since launch?": [2.72, 1.81],
    "How many duplicate order rows were removed?": None,
    "How many raw rows have timestamps in UTC?": None,
    "What are night orders per assigned user in each experiment group, and the lift?": [0.7467, 0.6501],
}


def numbers(table):
    values = pd.to_numeric(pd.Series(table.astype(str).to_numpy().ravel()), errors="coerce")
    return values.dropna().tolist()


def correct(result, expected):
    if expected is None:
        return result["table"] is None
    if result["table"] is None:
        return False
    got = numbers(result["table"])
    return all(any(abs(g - e) <= max(0.006 if abs(e) > 1 else 0.00006, abs(e) * 1e-6) for g in got) for e in expected)


def ask_patiently(llm, con, question):
    """Wait and retry when the free limit (429) or a temporary server error (5xx) gets in the way.

    This never retries a wrong answer: the first answer Gemini completes is the one that is scored."""
    for wait in (30, 65, 120, 300, None):
        try:
            return ai.ask(llm, con, question)
        except errors.APIError as e:
            if wait is None or not (e.code == 429 or e.code >= 500):
                raise
            print(f"   Gemini error {e.code}, waiting {wait} seconds...")
            time.sleep(wait)


def main():
    key = ai.get_setting("GEMINI_API_KEY")
    if not key:
        sys.exit("Set GEMINI_API_KEY first.")
    llm, con = ai.Gemini(key, ai.get_setting("GEMINI_MODEL")), ai.connect()
    rows = []
    for i, (q, expected) in enumerate(CASES.items(), 1):
        if i > 1:
            time.sleep(20)
        try:
            r = ask_patiently(llm, con, q)
            ok = correct(r, expected)
        except ai.QueryError as e:
            r, ok = {"answer": f"ERROR: {e}", "sql": ""}, False
        rows.append([f"Q{i}", q, "yes" if ok else "NO", r["answer"], r["sql"]])
        print(f"Q{i}: {'correct' if ok else 'WRONG'}  {r['answer']}")
    out = pd.DataFrame(rows, columns=["q", "question", "correct", "answer", "sql"])
    out.to_csv(ai.ROOT / "outputs" / "ask_eval.csv", index=False)
    print(f"\n{(out.correct == 'yes').sum()} of {len(out)} correct ({llm.model})")


if __name__ == "__main__":
    main()
