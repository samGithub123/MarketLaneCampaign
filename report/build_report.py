"""Turn report/report.md into approach_and_results.pdf.

Run from the project root:  python report/build_report.py "Your Team Name"
Needs the packages markdown, matplotlib and pymupdf, and Microsoft Edge (used to print the PDF).
"""
# Reads the results file the chart is drawn from
import csv
# Holds a chart in memory
import io
# Pulls the interval numbers out of a sentence
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown
import matplotlib
# Draw without opening a window
matplotlib.use("Agg")
import matplotlib.pyplot as plt
# Adds page numbers and counts pages
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "approach_and_results.pdf"
# The two places Edge is installed on Windows
EDGE = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")]
# Two colours that stay distinct for colour-blind readers, plus text and grid inks
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#dddddd"
GROUPS = {"3": "Lapsed buyers", "4": "Quiet-app regulars", "1": "Engaged regulars", "0": "Newer light buyers"}

plt.rcParams.update({"font.family": "Segoe UI", "font.size": 9, "text.color": INK, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": INK, "axes.edgecolor": GRID, "svg.fonttype": "path"})


def svg(figure) -> str:
    # The chart as inline SVG, so it stays sharp in the PDF
    buffer = io.StringIO()
    figure.savefig(buffer, format="svg", bbox_inches="tight")
    plt.close(figure)
    text = buffer.getvalue()
    return '<div class="figure">' + text[text.index("<svg"):] + "</div>"


def tidy(axis) -> None:
    # Light vertical grid only; no box around the chart
    for side in ("top", "right", "left"):
        axis.spines[side].set_visible(False)
    axis.grid(axis="x", color=GRID, linewidth=0.6)
    axis.set_axisbelow(True)
    axis.tick_params(length=0)


def groups_chart() -> str:
    # Figures from evidence/cluster_profiles.md
    names = ["Engaged regulars", "Quiet-app regulars", "Lapsed buyers", "Newer light buyers", "Browsers yet to buy"]
    customers = [1704, 1503, 949, 905, 139]
    value = [45.9, 33.7, 15.6, 4.9, 0.0]
    share = [100 * c / sum(customers) for c in customers]
    figure, axis = plt.subplots(figsize=(6.6, 2.5))
    for offset, numbers, colour, label in ((-0.19, share, BLUE, "Share of customers"), (0.19, value, ORANGE, "Share of kept value")):
        places = [i + offset for i in range(len(names))]
        axis.barh(places, numbers, height=0.34, color=colour, label=label)
        for place, number in zip(places, numbers):
            axis.text(number + 0.6, place, f"{number:.0f}%", va="center", color=MUTED, fontsize=8)
    axis.set_yticks(range(len(names)), names)
    axis.invert_yaxis()
    axis.set_xlim(0, 52)
    axis.set_xlabel("percent")
    axis.legend(frameon=False, loc="lower right")
    tidy(axis)
    return svg(figure)


def effect_chart() -> str:
    """Each variant minus control, with its 95% interval, read from the results file."""
    found = {}
    with open(ROOT / "evidence" / "experiment_results.csv", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            # Control rows have no effect of their own
            if row["variant_version"].startswith("CONTROL"):
                continue
            low, high = map(float, re.search(r"bootstrap (\S+) to (\S+?);", row["uncertainty"]).groups())
            arm = row["variant_version"].split("-")[-2]
            found[(row["cluster_id"], arm)] = (float(row["effect_vs_control"]), low, high)
    figure, axis = plt.subplots(figsize=(6.6, 2.9))
    for index, group in enumerate(GROUPS):
        for arm, offset, colour, marker in (("A", -0.17, BLUE, "o"), ("B", 0.17, ORANGE, "s")):
            effect, low, high = found[(group, arm)]
            axis.plot([low, high], [index + offset] * 2, color=colour, linewidth=2, solid_capstyle="round")
            axis.plot(effect, index + offset, marker, color=colour, markersize=6,
                      label=f"Message {arm}" if index == 0 else None)
    # Zero means "no better than sending nothing"; 25 is the gain worth acting on
    axis.axvline(0, color=INK, linewidth=1)
    axis.axvline(25, color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
    axis.text(27, -0.55, "INR 25 target", color=MUTED, fontsize=8)
    axis.set_yticks(range(len(GROUPS)), list(GROUPS.values()))
    axis.set_ylim(len(GROUPS) - 0.5, -0.75)
    axis.set_xlabel("difference from control, INR per customer (dot: estimate, line: 95% interval) — SIMULATED")
    axis.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    tidy(axis)
    return svg(figure)


STYLE = """
@page { size: A4; margin: 17mm 16mm 18mm 16mm; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 10.3pt; line-height: 1.45; color: #191919; margin: 0; }
h1 { font-size: 25pt; margin: 0 0 4pt; }
h2 { font-size: 15pt; margin: 18pt 0 7pt; padding-bottom: 3pt; border-bottom: 1.5pt solid #257de0; break-after: avoid; }
h3 { font-size: 11.5pt; margin: 12pt 0 5pt; break-after: avoid; }
p, ul, ol { margin: 0 0 7pt; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 10pt; font-size: 9.2pt; line-height: 1.35; }
th { text-align: left; background: #f1f4f8; border-bottom: 1pt solid #9aa7b5; padding: 3.5pt 6pt; }
td { border-bottom: 0.5pt solid #dddddd; padding: 3.5pt 6pt; vertical-align: top; }
tr { break-inside: avoid; }
code { font-family: Consolas, monospace; font-size: 9pt; }
.subtitle { font-size: 13pt; color: #444444; }
.meta { color: #666666; font-size: 9.5pt; }
.answer { background: #f1f4f8; border-left: 3pt solid #257de0; padding: 9pt 12pt 3pt; margin: 8pt 0; }
.figure { text-align: center; margin: 6pt 0 10pt; break-inside: avoid; }
.figure svg { max-width: 100%; height: auto; }
"""


def main() -> None:
    team = sys.argv[1] if len(sys.argv) > 1 else "TEAM_NAME"
    edge = next((path for path in EDGE if path.exists()), None)
    if edge is None:
        raise SystemExit("Microsoft Edge was not found; it is needed to print the PDF")
    source = (ROOT / "report" / "report.md").read_text(encoding="utf-8").replace("{{TEAM}}", team)
    body = markdown.markdown(source, extensions=["tables", "md_in_html"])
    # Charts go in after the Markdown is converted, so it cannot mangle them
    body = body.replace("<p>{{FIG_GROUPS}}</p>", groups_chart()).replace("<p>{{FIG_EFFECT}}</p>", effect_chart())
    page = f'<!doctype html><html><head><meta charset="utf-8"><title>MarketLane Campaign Lab</title><style>{STYLE}</style></head><body>{body}</body></html>'
    with tempfile.TemporaryDirectory() as folder:
        html, printed = Path(folder) / "report.html", Path(folder) / "printed.pdf"
        html.write_text(page, encoding="utf-8")
        # A separate Edge profile, so an open Edge window does not swallow the request
        subprocess.run([str(edge), "--headless=new", "--disable-gpu", f"--user-data-dir={Path(folder) / 'profile'}",
                        "--no-pdf-header-footer", f"--print-to-pdf={printed}", html.as_uri()],
                       check=True, capture_output=True, timeout=120)
        document = pymupdf.open(printed)
        # Page numbers, bottom centre
        for number, sheet in enumerate(document, start=1):
            sheet.insert_text((sheet.rect.width / 2 - 14, sheet.rect.height - 22), f"{number} / {document.page_count}",
                              fontsize=8, color=(0.4, 0.4, 0.4))
        document.save(OUTPUT, garbage=4, deflate=True)
        pages = document.page_count
        document.close()
    # The submission builder checks this, so a PDF with the wrong name is never packed
    (ROOT / "report" / "built_for.txt").write_text(team + "\n", encoding="utf-8")
    print(f"written {OUTPUT.name}: {pages} pages (team: {team})")


if __name__ == "__main__":
    main()
