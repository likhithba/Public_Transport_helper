"""Build report/Group_87_A1_PhaseI_Report.pdf from report_src.md + real evidence files.

Requires: pandoc and Google Chrome / Chromium (headless print to PDF).
Run after:  python scripts/run_evidence.py
Usage:      python report/build_report.py [--chrome PATH]
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EV = ROOT / "evidence"

CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: 'Segoe UI', Calibri, Arial, sans-serif; font-size: 10.5pt; line-height: 1.4; color:#111; }
h1 { font-size: 16pt; border-bottom: 2px solid #1f3b73; color:#1f3b73; margin-top: 1.4em; page-break-after: avoid; }
h2 { font-size: 13pt; color:#1f3b73; }
table { border-collapse: collapse; width: 100%; margin: .6em 0; font-size: 8.6pt; page-break-inside: auto; }
th, td { border: 1px solid #9aa5b8; padding: 3px 5px; vertical-align: top; }
th { background: #e6ebf5; }
tr { page-break-inside: avoid; }
code { font-family: Consolas, monospace; font-size: 8.8pt; background:#f3f4f7; }
pre { background:#f3f4f7; padding: 6px 8px; font-size: 8.4pt; white-space: pre-wrap; border-left: 3px solid #1f3b73; }
figure { margin: .8em 0; text-align:center; page-break-inside: avoid; }
img { max-width: 100%; max-height: 165mm; border: 1px solid #ccc; }
figcaption { font-size: 8.8pt; color:#444; font-style: italic; }
.cover { text-align:center; page-break-after: always; padding-top: 25mm; }
.cover h1 { border: none; font-size: 20pt; } .cover h2 { font-size: 15pt; }
.cover table { width: 85%; margin: 1.5em auto; font-size: 10pt; }
header#title-block-header { display:none; }
.turn { border-left: 3px solid #9aa5b8; padding-left: 8px; margin: .4em 0; font-size: 9pt; }
"""


def test_table() -> str:
    md = (EV / "test_results.md").read_text(encoding="utf-8").splitlines()
    rows = [l for l in md if l.startswith("|")]
    summary = next((l for l in md if l.startswith("**Summary")), "")
    run = md[1] if len(md) > 1 else ""
    return f"*{run}*\n\n" + "\n".join(rows) + f"\n\n{summary}\n"


def llm_summary() -> str:
    f = EV / "llm" / "test_results.md"
    if not f.exists():
        return "*LLM-mode evidence not generated yet (run `scripts/run_evidence.py --nlu llm`).*"
    md = f.read_text(encoding="utf-8").splitlines()
    rows = [l for l in md if l.startswith("|")]
    keep = [rows[0], rows[1]] + rows[2:]
    slim = []
    for r in keep:
        c = [x.strip() for x in r.strip("|").split("|")]
        slim.append("| " + " | ".join([c[0], c[1], c[6], c[7]]) + " |")
    extra = [l for l in md if l.startswith("**Summary") or l.startswith("**LLM parser") or l.startswith("Fallback")]
    return "\n".join(slim) + "\n\n" + "\n\n".join(extra) + "\n"


def scenario_excerpts() -> str:
    out = []
    names = {"T01": "UC1", "T02": "UC2", "T03": "UC3", "T04": "UC4", "T05": "UC5"}
    for tid, uc in names.items():
        text = (EV / "transcripts" / f"{tid}.md").read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ")
        out.append(f"**{uc} ({title})**\n")
        for block in re.split(r"\n### Turn \d+\n", text)[1:]:
            user = re.search(r"\*\*User:\*\* (.*)", block).group(1)
            ans = block.split("**Assistant:**", 1)[1].split("\n- intent:")[0].strip()
            ans_lines = [l for l in ans.splitlines() if l.strip() and not l.startswith("_Demo")
                         and not l.startswith("You can ask")]
            short = " ".join(ans_lines[:3])
            if len(ans_lines) > 3:
                short += " …"
            tools = re.findall(r"- tool call: `(\w+)`", block)
            meta = re.search(r"- intent: `(\w+)`.*action: `(\w+)`", block)
            out.append(f"::: turn\n**User:** {user}  \n**Assistant:** {short}  \n"
                       f"*intent `{meta.group(1)}`, action `{meta.group(2)}`; tools: "
                       f"{', '.join(tools) if tools else 'none'}*\n:::\n")
            if "Application restarted" in block:
                out.append("**[Application restarted here: new ConversationManager, same SQLite DB and session id]**\n")
        res = re.search(r"\*\*Result: (PASS|FAIL)\*\* - (.*)", text)
        out.append(f"Result: **{res.group(1)}**: {res.group(2)} (evidence/transcripts/{tid}.md)\n")
    return "\n".join(out)


def find_chrome(explicit: str | None) -> str:
    cands = [explicit, shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser"),
             r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]
    for c in cands:
        if c and Path(c).exists():
            return c
    raise SystemExit("Chrome/Edge not found; pass --chrome PATH")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chrome")
    a = ap.parse_args()
    src = (HERE / "report_src.md").read_text(encoding="utf-8")
    src = (src.replace("{{DATE}}", date.today().isoformat())
              .replace("{{TEST_TABLE}}", test_table())
              .replace("{{SCENARIO_EXCERPTS}}", scenario_excerpts())
              .replace("{{LLM_SUMMARY}}", llm_summary()))
    (HERE / "_build.md").write_text(src, encoding="utf-8")
    (HERE / "_style.css").write_text(CSS, encoding="utf-8")
    html = HERE / "_report.html"
    subprocess.run(["pandoc", str(HERE / "_build.md"), "-s", "--embed-resources", "--css", str(HERE / "_style.css"),
                    "--resource-path", str(HERE), "--metadata", "pagetitle=Group 87 P38 Report",
                    "-o", str(html)], check=True)
    pdf = HERE / "Group_87_A1_PhaseI_Report.pdf"
    subprocess.run([find_chrome(a.chrome), "--headless=new", "--no-sandbox", "--disable-gpu",
                    "--no-pdf-header-footer", f"--print-to-pdf={pdf}", html.as_uri()], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in ("_build.md", "_style.css"):
        (HERE / f).unlink(missing_ok=True)
    print(f"Wrote {pdf}")


if __name__ == "__main__":
    main()
