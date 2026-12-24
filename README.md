# Zippto Night Owl

Zippto, a 10-minute grocery app, launched midnight to 4 AM delivery and gave a random half of its customers free night delivery.
**Finding:** night orders lose money, ₹21.52 each after all costs. Free delivery brought 14.85% more night orders but earned ₹12.48 less per customer.
**Advice:** stop free night delivery, keep Bengaluru, run Mumbai as a trial, and pause Gurugram and Hyderabad.

## Links

- **Report:** [report/night_owl_report.pdf](report/night_owl_report.pdf)
- **Dashboard:** [https://zippto-night-owl-oqdyjnxmx3cpgol89fzszd.streamlit.app/](https://zippto-night-owl-oqdyjnxmx3cpgol89fzszd.streamlit.app/)
- **CFO memo:** [report/cfo_memo.md](report/cfo_memo.md)
- **AI log:** [AI_LOG.md](AI_LOG.md)

## Run it from the raw files

You need Python 3.11 or newer. Run every command from the main project folder, in this order.

**1. Get the code**

```
git clone https://github.com/38bharatkaushik8-maker/zippto-night-owl.git
cd zippto-night-owl
```

**2. Create a Python environment and turn it on**

```
python -m venv .venv
```

- Windows (PowerShell): `.venv\Scripts\Activate.ps1`
- Mac or Linux: `source .venv/bin/activate`

If PowerShell blocks the script, run `Set-ExecutionPolicy -Scope Process RemoteSigned` and try again. This only affects the open window.

**3. Install the packages**

```
python -m pip install -r requirements.txt
```

**4. Clean the raw data and build the app's data**

```
python src/clean.py
python src/dashboard_data.py
```

**5. Run the notebooks, in order**

```
python -m jupyter nbconvert --to notebook --execute --inplace notebooks/01_data_quality_M1.ipynb
python -m jupyter nbconvert --to notebook --execute --inplace notebooks/02_unit_economics_M2.ipynb
python -m jupyter nbconvert --to notebook --execute --inplace notebooks/03_answers_M3.ipynb
python -m jupyter nbconvert --to notebook --execute --inplace notebooks/04_experiment_M4.ipynb
python -m jupyter nbconvert --to notebook --execute --inplace notebooks/05_bonus_analysis.ipynb
```

You can also open them in VS Code or Jupyter and choose "Run All". The 12 answers are in notebook 03 and are saved to `outputs/answers.csv`.

**6. Open the dashboard**

```
python -m streamlit run app/Home.py
```

It opens at http://localhost:8501. Press Ctrl+C to stop it.

**7. Build the report PDF (optional, needs Edge or Chrome)**

```
python src/build_report.py
```

### Turn on the chat (optional)

The dashboard works without a key, including the ready-made questions on the "Ask the data" page. To type your own questions, you need a Gemini API key:

1. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
2. Put your key between the quotes.

Git ignores `secrets.toml`. Never commit it.

### Checks (optional)

| Command | What it checks |
|---|---|
| `python tests/check_ai_claims.py` | The AI mistakes listed in the report, against the data |
| `python tests/check_chat_safety.py` | The chat blocks unsafe queries |
| `python tests/eval_ask.py` | The chat's answers to the 12 questions (needs a Gemini key) |

## Folder guide

| Folder | What is in it |
|---|---|
| `data/raw/` | The original files, never changed |
| `data/clean/` | Cleaned data, made by the scripts in `src/` |
| `src/` | Cleaning, margin formula, app data and report builder |
| `notebooks/` | 01 data quality, 02 unit economics, 03 the 12 answers, 04 experiment, 05 forecast and day orders |
| `outputs/` | Result tables and charts |
| `app/` | The Streamlit dashboard |
| `report/` | Report, CFO memo and AI judgment |
| `tests/` | Checks for the AI claims and the chat |

## How AI was used

Claude helped build this project. Gemini powers the "Ask the data" chat. The AI's mistakes and how they were caught are in [AI_LOG.md](AI_LOG.md).
