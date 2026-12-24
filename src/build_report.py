"""Build report/night_owl_report.pdf from report/report.md.

Run from the repo root, after the notebooks:  python src/build_report.py
Tables come from outputs/, the memo and M7 from their own files, and the code from notebook 03.
Needs mistune (installed with jupyter) and Edge or Chrome to print the PDF."""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import matplotlib
import mistune
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REPORT, OUT = ROOT / "report", ROOT / "outputs"
REPO = "https://github.com/38bharatkaushik8-maker/zippto-night-owl"
INK, MUTE, GRID, ORANGE = "#191919", "#666666", "#e5e5e5", "#f47230"
BROWSERS = ["msedge", "chrome", "google-chrome", "chromium",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]

CSS = """
@page { size: A4; margin: 18mm 17mm; @bottom-right { content: counter(page); font: 9pt "Segoe UI", sans-serif; color: #666; } }
body { font: 10.5pt/1.5 "Segoe UI", "Noto Sans", Arial, sans-serif; color: #191919; }
h1 { font-size: 21pt; line-height: 1.2; margin: 0 0 8pt; }
h2 { font-size: 15pt; margin: 20pt 0 6pt; padding-top: 6pt; border-top: 1px solid #ddd; }
h3 { font-size: 12pt; margin: 14pt 0 4pt; }
h4 { font-size: 10.5pt; margin: 10pt 0 3pt; }
h1, h2, h3, h4 { break-after: avoid; }
p, ul, ol { margin: 6pt 0; } li { margin: 2pt 0; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0; font-size: 9.3pt; }
th, td { padding: 4pt 6pt; border-bottom: 1px solid #e2e2e2; text-align: left; vertical-align: top; }
th { border-bottom: 1.5px solid #888; } tr { break-inside: avoid; }
img { width: 80%; display: block; margin: 8pt auto; break-inside: avoid; }
code { font: 0.9em Consolas, monospace; overflow-wrap: anywhere; }
pre { background: #f5f6f8; padding: 6pt 8pt; margin: 3pt 0; break-inside: avoid; white-space: pre-wrap; }
pre code { font-size: 8.3pt; } a { color: #1c62b0; overflow-wrap: anywhere; }
mark { background: #ffe58a; } .page { break-after: page; } .page + h2 { border-top: 0; margin-top: 0; }
"""


def store_chart():
    """Margin per night order for each of the 16 stores."""
    d = pd.read_parquet(ROOT / "data" / "clean" / "dashboard_orders.parquet")
    n = d[d.band == "night"]
    s = n.groupby(["city", "store_id"], observed=True).agg(cm=("cm", "mean"), orders=("cm", "size")).reset_index()
    s["per_night"] = s.orders / n.order_date.nunique()
    s = s.sort_values("per_night").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    ax.barh(s.index, s.cm, color=ORANGE, height=0.62)
    ax.axvline(0, color=INK, lw=1)
    for i, r in s.iterrows():
        ax.text(min(r.cm, 0) - 0.8, i, f"{'-' if r.cm < 0 else '+'}₹{abs(r.cm):.2f}", va="center", ha="right", fontsize=9, color=INK)
    ax.set_yticks(s.index, [f"{r.city} {r.store_id[-2:]}  ({r.per_night:.1f} a night)" for r in s.itertuples()])
    ax.set_xlim(-63, 3)
    ax.set_xlabel("Margin per night order, after store cost (₹)", color=MUTE)
    losing = int((s.cm < 0).sum())
    ax.set_title(f"{losing} of {len(s)} stores lose money at night, and quiet stores lose most", loc="left", color=INK, fontsize=12.5)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTE, length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    fig.text(0.01, 0.01, "In brackets: average night orders per store. Sorted from busiest (top) to quietest.", fontsize=8, color=MUTE)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUT / "store_margin.png")


def md_table(df):
    rows = [list(df.columns), ["---"] * df.shape[1], *df.astype(str).values.tolist()]
    return "\n".join("| " + " | ".join(c.replace("|", "\\|") for c in r) + " |" for r in rows)


def quality_log():
    t = pd.read_csv(OUT / "data_quality_log.csv")
    t = t[(t.rows_removed > 0) | (t.rows_changed > 0)]
    num = "{:,}".format
    return md_table(pd.DataFrame({"Step": t.step, "Problem": t.issue, "Rule": t.rule, "Rows before": t.rows_before.map(num),
                                  "Removed": t.rows_removed.map(num), "Changed": t.rows_changed.map(num),
                                  "Rows after": t.rows_after.map(num)}))


def answers():
    t = pd.read_csv(OUT / "answers.csv", dtype=str)
    return md_table(t.rename(columns={"q": "No.", "question": "Question", "answer": "Answer", "query": "How it was computed"}))


def queries():
    """The code cell under each '### Qn.' heading in notebook 03."""
    parts, title = [], None
    for c in json.loads((ROOT / "notebooks" / "03_answers_M3.ipynb").read_text(encoding="utf-8"))["cells"]:
        text = "".join(c["source"])
        head = re.match(r"### (Q\d+\. .+)", text)
        if head:
            title = head[1]
        elif title and c["cell_type"] == "code":
            parts.append(f"#### {title}\n\n```python\n{text}\n```")
            title = None
    assert len(parts) == 12, f"expected 12 queries, found {len(parts)}"
    return "\n\n".join(parts)


def section(name):
    """Another report file, without its title, with headings moved one level down."""
    text = (REPORT / name).read_text(encoding="utf-8")
    return re.sub(r"^(#+) ", r"#\1 ", re.sub(r"\A# .+\n", "", text), flags=re.M)


def main():
    store_chart()
    md = (REPORT / "report.md").read_text(encoding="utf-8")
    parts = {"memo": section("cfo_memo.md"), "m7": section("m7_ai_judgment.md"), "quality_log": quality_log(),
             "answers": answers(), "queries": queries(), "repo": REPO}
    for name, text in parts.items():
        md = md.replace("{{" + name + "}}", text)
    assert "{{" not in md, "a {{part}} was not filled in"

    body = mistune.create_markdown(escape=False, plugins=["table"])(md)
    body = re.sub(r"\[(PLACEHOLDER: [^\]]+)\]", r"<mark>[\1]</mark>", body)
    body = re.sub(r'src="\.\./([^"]+)"', lambda m: f'src="{(ROOT / m[1]).as_uri()}"', body)
    page = f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Zippto Night Owl report</title><style>{CSS}</style>{body}</html>'

    browser = next((b for b in (shutil.which(x) or x for x in BROWSERS) if Path(b).exists()), None)
    if not browser:
        raise SystemExit("Install Edge or Chrome to print the PDF.")
    pdf = REPORT / "night_owl_report.pdf"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        html = Path(tmp) / "report.html"
        html.write_text(page, encoding="utf-8")
        new = Path(tmp) / "report.pdf"
        subprocess.run([browser, "--headless", "--disable-gpu", f"--user-data-dir={tmp}/profile", "--no-pdf-header-footer",
                        f"--print-to-pdf={new}", html.as_uri()], check=True, capture_output=True, timeout=60)
        shutil.copyfile(new, pdf)
    print(f"Wrote {pdf.relative_to(ROOT)} ({pdf.stat().st_size / 1e6:.1f} MB)")
    for p in sorted(set(re.findall(r"\[(PLACEHOLDER: [^\]]+)\]", md))):
        print("Still to fill in:", p)


if __name__ == "__main__":
    main()
