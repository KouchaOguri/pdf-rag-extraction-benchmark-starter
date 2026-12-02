# SPDX-License-Identifier: MIT
"""Reproduce a plain-text PDF baseline on three original synthetic fixtures."""

import argparse
import base64
import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pypdf
import reportlab
from reportlab.pdfgen.canvas import Canvas


FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "tmp_fixtures"
ACTOR = "hachimi/pdf-to-markdown-rag-extractor"
TOKEN_LIMIT = 512
GRID = "01_financial_grid.pdf"
BRIEF = "02_two_column_brief.pdf"
THREE_LINE = "03_three_line_table.pdf"
COLUMNS = ("Quarter", "Revenue", "Operating result", "Gross margin")
TABLES = {
    GRID: (
        COLUMNS,
        ("Q1", "$8,410.00", "($1,240.50)", "68.40%"),
        ("Q2", "$9,020.00", "$880.25", "70.10%"),
        ("Q3", "$9,580.00", "$1,140.00", "71.25%"),
        ("Q4", "$9,960.00", "$1,520.75", "72.00%"),
    ),
    THREE_LINE: (
        COLUMNS,
        ("Q1", "$5,090.00", "($325.75)", "61.20%"),
        ("Q2", "$5,320.00", "$412.50", "63.10%"),
        ("Q3", "$5,650.00", "$580.00", "64.90%"),
    ),
}
NEGATIVES = {GRID: ("($1,240.50)", -1240.5), THREE_LINE: ("($325.75)", -325.75)}
BRIEF_COLUMNS = {
    "LEFT": (
        "Revenue rose on contract renewals.",
        "New orders remained steady in June.",
        "The backlog supports the next quarter.",
    ),
    "RIGHT": (
        "Costs rose as freight rates increased.",
        "Margins improved after price changes.",
        "Cash reserves covered scheduled debt.",
    ),
}
BRIEF_ORDER = [
    f"{side}_COL_{index}"
    for side, lines in BRIEF_COLUMNS.items()
    for index in range(1, len(lines) + 1)
]
MARKER = re.compile(r"\b(?:LEFT|RIGHT)_COL_\d+\b")


@dataclass
class Extraction:
    text: str
    negative: float | int | None = None
    chunks: tuple = ()


def draw_title(pdf, title):
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(48, 744, title)
    pdf.setFont("Helvetica", 10)


def draw_table(pdf, name):
    ruled = name == GRID
    draw_title(pdf, "Quarterly results" if ruled else "Quarterly portfolio results")
    rows = TABLES[name]
    edges = (48, 155, 275, 426, 564)
    top, row_height = 704, 26
    bottom = top - len(rows) * row_height
    for index in range(len(rows) + 1):
        if ruled or index in (0, 1, len(rows)):
            y = top - index * row_height
            pdf.line(edges[0], y, edges[-1], y)
    if ruled:
        for x in edges:
            pdf.line(x, bottom, x, top)
    for index, row in enumerate(rows):
        pdf.setFont("Helvetica-Bold" if index == 0 else "Helvetica", 10)
        for x, cell in zip(edges, row):
            pdf.drawString(x + 9, top - index * row_height - 17, cell)


def draw_brief(pdf):
    draw_title(pdf, "Analyst brief")
    for x, (side, lines) in zip((48, 312), BRIEF_COLUMNS.items()):
        for index, line in enumerate(lines, start=1):
            pdf.drawString(x, 722 - index * 21, f"{side}_COL_{index} {line}")

    pdf.showPage()
    draw_title(pdf, "Analyst brief - supporting observations")
    for index in range(1, 43):
        pdf.drawString(
            48,
            728 - index * 15,
            f"Observation {index:02d}. The team reviewed order volume and shipment timing for region {index:02d}.",
        )


def generate_fixtures(out_dir):
    """Write three byte-reproducible PDFs and return their paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name in (GRID, BRIEF, THREE_LINE):
        path = out_dir / name
        pdf = Canvas(str(path), pagesize=(612, 792), invariant=True)
        if name == BRIEF:
            draw_brief(pdf)
        else:
            draw_table(pdf, name)
        pdf.save()
        paths.append(path)
    return paths


def extract_baseline(path):
    reader = pypdf.PdfReader(path)
    return Extraction("\n".join(
        page.extract_text(extraction_mode="layout", layout_mode_space_vertically=False)
        for page in reader.pages
    ))


def preserves_table(text, expected):
    rows = [
        tuple(cell.strip() for cell in line.strip().strip("|").split("|"))
        for line in text.splitlines()
    ]
    for index, row in enumerate(rows[:-1]):
        separator = rows[index + 1]
        if (
            row == expected[0]
            and len(separator) == len(row)
            and all(re.fullmatch(r":?-{3,}:?", cell) for cell in separator)
            and tuple(rows[index + 2:index + 1 + len(expected)]) == expected[1:]
        ):
            return True
    return False


def mixed_lines(text):
    return [
        line for line in text.splitlines()
        if "LEFT_COL_" in line and "RIGHT_COL_" in line
    ]


def call_actor(paths, token):
    payload = {
        "pdfBase64Files": [
            {"filename": path.name, "contentBase64": base64.b64encode(path.read_bytes()).decode("ascii")}
            for path in paths
        ],
        "outputMode": "all",
        "chunkSizeTokens": TOKEN_LIMIT,
        "chunkOverlapTokens": 64,
        "extractTables": True,
        "includePageDetails": True,
    }
    endpoint = ACTOR.replace("/", "~")
    request = Request(
        f"https://api.apify.com/v2/acts/{endpoint}/run-sync-get-dataset-items",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=310) as response:
            items = json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"Apify returned HTTP {error.code}") from error
    if not isinstance(items, list):
        raise RuntimeError("Apify did not return a dataset item list")
    return items


def actor_extraction(items, name, digest):
    records = [item for item in items if item.get("docSha256") == digest]
    documents = [item for item in records if item.get("recordType") == "document"]
    if len(documents) != 1 or not isinstance(documents[0].get("markdown"), str):
        raise RuntimeError(f"Apify dataset is missing document Markdown for {name}")
    chunks = sorted(
        (item for item in records if item.get("recordType") == "chunk"),
        key=lambda item: item["chunkIndex"],
    )
    fields = ("chunkIndex", "chunkId", "text", "tokenCount", "pageStart", "pageEnd")
    expected_raw = NEGATIVES.get(name, (None, None))[0]
    markdown = [documents[0]["markdown"]]
    negative = None
    for table in (item for item in records if item.get("recordType") == "table"):
        if name in TABLES and isinstance(table.get("markdownTable"), str):
            markdown.append(table["markdownTable"])
        for cell in table.get("cells", []):
            value = cell.get("numericValue")
            if expected_raw is not None and cell.get("rawText") == expected_raw:
                if type(value) in (int, float):
                    negative = value
    return Extraction(
        "\n\n".join(markdown),
        negative,
        tuple(tuple(chunk.get(key) for key in fields) for chunk in chunks),
    )


def chunk_result(chunks, repeated, pages):
    if not chunks:
        return "0 chunks"
    covered_pages = set()
    counts = []
    valid_anchors = True
    for _, _, text, tokens, start, end in chunks:
        if type(tokens) is int and tokens > 0 and isinstance(text, str) and text.strip():
            counts.append(tokens)
        if type(start) is int and type(end) is int and 1 <= start <= end <= pages:
            covered_pages.update(range(start, end + 1))
        else:
            valid_anchors = False
    capped = len(counts) == len(chunks) and max(counts) <= TOKEN_LIMIT
    anchored = valid_anchors and len(covered_pages) == pages
    return (
        f"{len(chunks)} chunks, max reported tokens {max(counts, default='missing')}, "
        f"capped {yes_no(capped)}, page anchors {yes_no(anchored)}, "
        f"repeat match {yes_no(chunks == repeated)}"
    )


def yes_no(value):
    return "yes" if value else "no"


def metric_cells(name, output, repeat=()):
    if name in TABLES:
        markdown = yes_no(preserves_table(output.text, TABLES[name]))
        typed = yes_no(output.negative == NEGATIVES[name][1])
        order = "n/a"
    else:
        markdown = typed = "n/a"
        markers = MARKER.findall(output.text)
        order = (
            f"{len(mixed_lines(output.text))} mixed lines, "
            f"{len(set(markers) & set(BRIEF_ORDER))}/{len(BRIEF_ORDER)} markers, "
            f"column order {yes_no(markers == BRIEF_ORDER)}"
        )
    return markdown, typed, order, chunk_result(output.chunks, repeat, 2 if name == BRIEF else 1)


def render_report(baseline, live=None):
    label = f"pypdf {pypdf.__version__} (layout mode)"
    lines = [
        "# Naive vs. structured PDF extraction",
        "",
        f"Three original synthetic fixtures generated with ReportLab {reportlab.Version}. "
        f"The baseline is {label} with blank vertical spacing disabled.",
        "",
        "A Markdown pass requires the expected header, a pipe separator row, and all expected "
        "body rows. Numeric typing requires the expected negative as a numeric cell value. "
        "A mixed line contains both a left and a right marker. Column order requires all "
        "left markers in sequence followed by all right markers in sequence. "
        f"The chunk check requires chunks of at most {TOKEN_LIMIT} tokens with page anchors "
        "and matching output across repeated runs.",
        "",
    ]
    if live is None:
        lines.extend(["Apify status: not run.", ""])
    else:
        lines.extend([
            f"Live Actor: {ACTOR}. Markdown tables are checked in document and table records. "
            "Chunk caps use the Actor's reported token counts. "
            "Page anchors must cover all source pages with valid 1-based ranges. "
            "Repeat match compares chunk IDs, indices, text, token counts, and anchors "
            "across two runs of the same PDFs.",
            "",
        ])
    lines.extend([
        "| Fixture | Extractor | Markdown table | Typed negative | Two-column reading order | Chunks |",
        "|---|---|---|---|---|---|",
    ])
    for name, output in baseline.items():
        lines.append("| " + " | ".join((f"`{name}`", label, *metric_cells(name, output))) + " |")
        if live is not None:
            first, second = live
            cells = metric_cells(name, first[name], second[name].chunks)
            lines.append("| " + " | ".join((f"`{name}`", "Apify (live)", *cells)) + " |")
    lines.extend(["", "## Verbatim baseline excerpts", ""])
    for name, output in baseline.items():
        excerpt = "\n".join(mixed_lines(output.text)) if name == BRIEF else output.text
        if not excerpt:
            excerpt = "\n".join(output.text.splitlines()[:7])
        lines.extend([f"### `{name}`", "", "~~~text", excerpt, "~~~", ""])
    return "\n".join(lines)


def run_benchmark(out_dir, token):
    paths = generate_fixtures(out_dir)
    baseline = {path.name: extract_baseline(path) for path in paths}
    live = None
    if token:
        digests = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
        live = []
        for _ in range(2):
            items = call_actor(paths, token)
            live.append({name: actor_extraction(items, name, digest) for name, digest in digests.items()})
    return render_report(baseline, live)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, help="Keep the generated PDFs in this directory")
    parser.add_argument("--write-report", type=Path, help="Write Markdown to this path")
    parser.add_argument(
        "--run-apify", action="store_true", help="Run the Actor twice using APIFY_TOKEN (billable)"
    )
    args = parser.parse_args()
    token = os.environ.get("APIFY_TOKEN", "").strip() if args.run_apify else ""
    if args.run_apify and not token:
        parser.error("--run-apify requires APIFY_TOKEN")
    try:
        if args.out_dir is None:
            FIXTURE_ROOT.mkdir(exist_ok=True)
            with TemporaryDirectory(dir=FIXTURE_ROOT) as directory:
                report = run_benchmark(Path(directory), token)
        else:
            report = run_benchmark(args.out_dir, token)
        if args.write_report is not None:
            args.write_report.parent.mkdir(parents=True, exist_ok=True)
            args.write_report.write_text(report, encoding="utf-8", newline="\n")
            print(f"Wrote {args.write_report.as_posix()}")
        else:
            print(report, end="")
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        parser.exit(1, f"Benchmark failed: {error}\n")


if __name__ == "__main__":
    main()
