"""Build the SWYNEX Task 2 report from the cleaned WTO CSV. Uses Python 3 only."""

import argparse
import csv
import gzip
import html
import math
import statistics
from collections import Counter
from pathlib import Path


YEARS = tuple(range(2019, 2026))
FLOWS = {"BAT_BV_X": "Exports", "BAT_BV_M": "Imports"}
MAJOR = ("SA", "SB", "SC", "SD", "SE", "SF", "SG", "SH", "SI", "SJ", "SK", "SL")
SHORT = {
    "SC": "Transport", "SD": "Travel", "SJ": "Other business services",
    "SI": "Telecom, computer and information", "SH": "Intellectual property charges",
}
COLORS = {"Exports": "#176b87", "Imports": "#b35c31"}


def read_data(path):
    totals, partners, sectors = {}, {}, {}
    seen, reporters, codes = set(), set(), Counter()
    rows = invalid = 0
    with (gzip.open(path, "rt", encoding="utf-8-sig", newline="") if path.suffix == ".gz" else path.open(encoding="utf-8-sig", newline="")) as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            rows += 1
            reporters.add(row["Reporting Economy"])
            code = row["Indicator Code"]
            codes[code] += 1
            try:
                value = float(row["Value"])
                year = int(row["Year"])
                if not math.isfinite(value):
                    raise ValueError("nonfinite value")
            except (ValueError, TypeError):
                invalid += 1
                continue
            if code not in FLOWS or year not in YEARS or row["Frequency"] != "Annual":
                continue
            partner, sector = row["Partner Economy Code"], row["Product/Sector Code"]
            key = (code, year, partner, sector)
            if key in seen:
                raise ValueError(f"Duplicate balanced-series key: {key}")
            seen.add(key)
            if sector == "S":
                if row["Partner Economy"] == "World":
                    totals[code, year] = value
                else:
                    partners[code, year, partner] = (row["Partner Economy"], value)
            if row["Partner Economy"] == "World" and sector in MAJOR:
                sectors[code, year, sector] = (row["Product/Sector"], value)
    if len(reporters) != 1 or len(totals) != len(FLOWS) * len(YEARS):
        raise ValueError("Expected one reporting economy and a World total for each flow/year.")
    if len(sectors) != len(FLOWS) * len(YEARS) * len(MAJOR):
        raise ValueError("A required major sector is missing.")
    for code in FLOWS:
        for year in YEARS:
            partner_sum = sum(v for (c, y, _), (_, v) in partners.items() if c == code and y == year)
            sector_sum = sum(sectors[code, year, s][1] for s in MAJOR)
            if abs(partner_sum - totals[code, year]) > 0.01 or abs(sector_sum - totals[code, year]) > 0.01:
                raise ValueError(f"World total does not reconcile with partners or major sectors for {code}, {year}.")
    return totals, partners, sectors, next(iter(reporters)), rows, invalid, codes


def pct_change(new, old):
    return (new / old - 1) * 100


def bn(value):
    return value / 1000


def esc(value):
    return html.escape(str(value), quote=True)


def svg_text(x, y, label, anchor="start", size=13, fill="#34475a", weight="normal"):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{fill}" font-weight="{weight}">{esc(label)}</text>'


def svg_wrap(title, width, height, elements):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}" '
            f'font-family="Arial, sans-serif"><title>{esc(title)}</title>'
            f'<rect width="{width}" height="{height}" rx="10" fill="#ffffff"/>' + "".join(elements) + "</svg>")


def line_chart(totals):
    left, top, width, height = 65, 25, 610, 230
    pieces = []
    for tick in range(0, 31, 5):
        y = top + height * (1 - tick / 30)
        pieces.append(f'<line x1="{left}" y1="{y}" x2="{left+width}" y2="{y}" stroke="#dce5eb"/>')
        pieces.append(svg_text(left-10, y+4, str(tick), "end"))
    for i, year in enumerate(YEARS):
        x = left + width * i / (len(YEARS)-1)
        pieces.append(svg_text(x, top+height+22, year, "middle"))
    for code, label in FLOWS.items():
        pts = [(left+width*i/(len(YEARS)-1), top+height*(1-bn(totals[code,y])/30)) for i, y in enumerate(YEARS)]
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        pieces.append(f'<polyline points="{coords}" fill="none" stroke="{COLORS[label]}" stroke-width="3"/>')
        pieces.extend(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="{COLORS[label]}"/>' for x, y in pts)
    pieces.append(svg_text(65, 305, "USD billions", size=12))
    for x, label in [(310, "Exports"), (435, "Imports")]:
        pieces.append(f'<line x1="{x}" y1="301" x2="{x+22}" y2="301" stroke="{COLORS[label]}" stroke-width="3"/>')
        pieces.append(svg_text(x+29, 305, label))
    return svg_wrap("Colombia balanced services exports and imports, 2019 to 2025", 720, 325, pieces)


def bar_chart(title, items, color):
    left, right, top, step = 260, 645, 22, 43
    maximum = max(v for _, v in items) * 1.15
    pieces = []
    for i, (label, value) in enumerate(items):
        y = top + i * step
        w = (right-left) * value / maximum
        pieces.append(svg_text(left-12, y+19, label, "end", 12))
        pieces.append(f'<rect x="{left}" y="{y}" width="{w:.2f}" height="27" rx="3" fill="{color}"/>')
        pieces.append(svg_text(left+w+7, y+19, f"{value:.2f}", size=12, weight="bold"))
    pieces.append(svg_text(left, top+len(items)*step+12, "USD billions", size=12))
    return svg_wrap(title, 720, top+len(items)*step+30, pieces)


def table(headers, rows):
    return "<table><thead><tr>" + "".join(f"<th>{esc(x)}</th>" for x in headers) + "</tr></thead><tbody>" + "".join(
        "<tr>" + "".join(f"<td>{esc(x)}</td>" for x in row) + "</tr>" for row in rows
    ) + "</tbody></table>"


def md_table(headers, rows):
    return "| " + " | ".join(map(str, headers)) + " |\n| " + " | ".join("---" for _ in headers) + " |\n" + "\n".join(
        "| " + " | ".join(map(str, row)) + " |" for row in rows
    )


def build(source, out):
    totals, partners, sectors, reporter, row_count, invalid, codes = read_data(source)
    out.mkdir(parents=True, exist_ok=True)
    charts = out / "charts"
    charts.mkdir(exist_ok=True)
    x, m = "BAT_BV_X", "BAT_BV_M"
    yearly = []
    for i, year in enumerate(YEARS):
        exports, imports = totals[x, year], totals[m, year]
        growth_x = pct_change(exports, totals[x, YEARS[i-1]]) if i else None
        growth_m = pct_change(imports, totals[m, YEARS[i-1]]) if i else None
        yearly.append((year, exports, imports, exports-imports, growth_x, growth_m))
    top_partners = sorted((v for (c, y, _), v in partners.items() if c == x and y == 2025), key=lambda v: -v[1])[:5]
    top_sectors = sorted(((s, *sectors[x, 2025, s]) for s in MAJOR), key=lambda v: -v[2])[:5]
    exp19, exp20, exp24, exp25 = (totals[x, y] for y in (2019, 2020, 2024, 2025))
    imp19, imp20, imp24, imp25 = (totals[m, y] for y in (2019, 2020, 2024, 2025))
    travel19, travel20, travel25 = (sectors[x, y, "SD"][1] for y in (2019, 2020, 2025))
    deficits = [r[3] for r in yearly]
    top_share = top_partners[0][1] / exp25 * 100
    top5_share = sum(v for _, v in top_partners) / exp25 * 100
    findings = [
        f"Exports fell {abs(pct_change(exp20, exp19)):.1f}% in 2020, from ${bn(exp19):.2f}bn to ${bn(exp20):.2f}bn. Imports fell {abs(pct_change(imp20, imp19)):.1f}% over the same interval.",
        f"By 2025, exports were {pct_change(exp25, exp19):.1f}% above 2019 and imports were {pct_change(imp25, imp19):.1f}% above 2019. These are changes in dollar values.",
        f"Imports exceeded exports in every year. The 2025 balance was -${bn(abs(deficits[-1])):.2f}bn, compared with -${bn(abs(deficits[-2])):.2f}bn in 2024.",
        f"{top_partners[0][0]} was the largest 2025 export partner at ${bn(top_partners[0][1]):.2f}bn, or {top_share:.1f}% of the World total. The five largest partners together accounted for {top5_share:.1f}%.",
        f"Travel was the largest major export sector in 2025 at ${bn(travel25):.2f}bn, or {travel25/exp25*100:.1f}% of total services exports.",
        f"Travel exports fell {abs(pct_change(travel20, travel19)):.1f}% in 2020. Their ${bn(travel19-travel20):.2f}bn decline accounted for {(travel19-travel20)/(exp19-exp20)*100:.1f}% of the total export decline.",
    ]
    svg = {
        "annual_trade": line_chart(totals),
        "export_partners": bar_chart("Top five services export partners in 2025", [(n, bn(v)) for n, v in top_partners], COLORS["Exports"]),
        "export_sectors": bar_chart("Top five major services export sectors in 2025", [(SHORT.get(s, n), bn(v)) for s, n, v in top_sectors], "#397b68"),
    }
    for name, graphic in svg.items():
        (charts / f"{name}.svg").write_text(graphic, encoding="utf-8")
    year_headers = ["Year", "Exports (USD bn)", "Imports (USD bn)", "Balance (USD bn)"]
    year_rows = [[y, f"{bn(a):.2f}", f"{bn(b):.2f}", f"{bn(c):.2f}"] for y, a, b, c, _, _ in yearly]
    partner_headers = ["2025 export partner", "USD bn", "Share of World"]
    partner_rows = [[n, f"{bn(v):.2f}", f"{v/exp25*100:.1f}%"] for n, v in top_partners]
    sector_headers = ["2025 major export sector", "USD bn", "Share of World"]
    sector_rows = [[n, f"{bn(v):.2f}", f"{v/exp25*100:.1f}%"] for _, n, v in top_sectors]
    scope = (f"The cleaned file contains {row_count:,} rows and reports {reporter} as the sole reporting economy. "
             "This analysis uses annual BaTiS balanced services values for 2019-2025, total services (S), "
             "and World or individual partners as appropriate. Values in the source are millions of US dollars; "
             "charts divide by 1,000 to show billions. The separate commercial-services series and quarterly rows, "
             "including 2026, are excluded for comparability. Major-sector comparisons use only SA-SL, "
             "avoiding overlap with subcategories and memo totals.")
    data_note = (f"The file has {invalid:,} nonnumeric or nonfinite values. Selected balanced-series keys are unique. "
                 "For each year and flow, individual partners and major sectors each reconcile to the World total within 0.01 million USD. "
                 "Balanced values may be adjusted estimates. The data alone cannot establish causes.")
    desc = ["Annual services trade", "Largest export partners in 2025", "Largest major export sectors in 2025"]
    names = list(svg)
    md = ["# Task 2 - Exploratory Data Analysis", "## Scope", scope, "## Findings"]
    md += [f"{i}. {f}" for i, f in enumerate(findings, 1)]
    md += ["## Charts and supporting values"]
    for title, name, headers, values in zip(desc, names, [year_headers, partner_headers, sector_headers], [year_rows, partner_rows, sector_rows]):
        md += [f"### {title}", f"![{title}](charts/{name}.svg)", md_table(headers, values)]
    md += ["## Data quality and limits", data_note,
           f"Annual export mean ${bn(statistics.mean(totals[x,y] for y in YEARS)):.2f}bn and median ${bn(statistics.median(totals[x,y] for y in YEARS)):.2f}bn. "
           f"Annual import mean ${bn(statistics.mean(totals[m,y] for y in YEARS)):.2f}bn and median ${bn(statistics.median(totals[m,y] for y in YEARS)):.2f}bn.",
           "Source: [WTO cleaned Task 1 CSV](../../WTO_Cleaned_Data.csv). Calculations and charts are generated by [analyze_wto.py](analyze_wto.py)."]
    (out / "report.md").write_text("\n\n".join(md) + "\n", encoding="utf-8")
    sections = []
    for title, name, headers, values in zip(desc, names, [year_headers, partner_headers, sector_headers], [year_rows, partner_rows, sector_rows]):
        sections.append(f"<section><h2>{esc(title)}</h2>{svg[name]}{table(headers, values)}</section>")
    html_doc = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SWYNEX Task 2 - WTO services trade analysis</title><style>
body{{margin:0;background:#f0f4f7;color:#263746;font:16px/1.55 Arial,sans-serif}} main{{max-width:880px;margin:auto;padding:28px 18px 50px}}
header,section{{background:white;border:1px solid #d8e2e8;border-radius:12px;padding:22px;margin:0 0 16px}} header{{border-top:6px solid #176b87}}
h1,h2{{color:#17324d;line-height:1.2}} h1{{margin:0 0 8px}} h2{{font-size:21px;margin:0 0 12px}} .tag{{color:#176b87;font-weight:bold;font-size:13px}}
svg{{display:block;width:100%;height:auto}} table{{border-collapse:collapse;width:100%;font-size:14px;margin-top:12px}} th,td{{text-align:left;padding:7px;border-bottom:1px solid #dce5eb}} th{{background:#eaf1f6}} li{{margin:8px 0}} a{{color:#176b87}} @media print{{body{{background:white}} section{{break-inside:avoid}}}}
</style></head><body><main><header><div class="tag">SWYNEX | TASK 2</div><h1>Exploratory Data Analysis</h1><p>Colombia services trade, 2019-2025</p></header>
<section><h2>Scope</h2><p>{esc(scope)}</p></section><section><h2>Findings</h2><ol>{''.join('<li>'+esc(f)+'</li>' for f in findings)}</ol></section>
{''.join(sections)}<section><h2>Data quality and limits</h2><p>{esc(data_note)}</p><p>Source: WTO_Cleaned_Data.csv. Calculations are reproducible with analyze_wto.py.</p></section></main></body></html>'''
    (out / "report.html").write_text(html_doc, encoding="utf-8")
    with (out / "annual_summary.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["year", "exports_usd_million", "imports_usd_million", "balance_usd_million", "export_growth_pct", "import_growth_pct"])
        writer.writerows(yearly)
    (out / "README.md").write_text('''# SWYNEX Task 2 - Exploratory Data Analysis\n\nOpen `report.html` for the standalone report or `report.md` for the GitHub view. The `charts` folder contains the three SVG figures. `annual_summary.csv` contains the yearly calculations.\n\nTo regenerate from the workspace root, run\n\n```powershell\npython output/task2_eda/analyze_wto.py --input WTO_Cleaned_Data.csv --output output/task2_eda\n```\n\nPython 3 is sufficient. Keep the cleaned CSV at the repository root when sharing the project, or pass its location with `--input`. The script checks selected keys and reconciles partner and sector totals to World totals.\n''', encoding="utf-8")
    (out / "linkedin_draft.txt").write_text(
        "For Task 2 of my SWYNEX internship, I explored Colombia's services trade using the cleaned WTO dataset. "
        "I compared annual exports and imports, ranked partners, and examined major service sectors. "
        f"The analysis showed a {abs(pct_change(exp20, exp19)):.1f}% export decline in 2020 and a recovery to ${bn(exp25):.2f} billion in 2025. "
        "I documented the calculations, charts, and limitations in my project report. [Add your GitHub repository link.]\n", encoding="utf-8")
    print(f"Created report and supporting files in {out.resolve()}")
    print(f"Rows: {row_count:,}; reporting economy: {reporter}; findings: {len(findings)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Cleaned WTO CSV from Task 1")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    build(args.input, args.output)
