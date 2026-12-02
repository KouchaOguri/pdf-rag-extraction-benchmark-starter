# PDF to Markdown, Typed Tables & Deterministic RAG Chunks — Starter & Benchmark

Drop-in ingestion scripts (LangChain, Dify/FastGPT, MCP) and transparent 20-document benchmark results for [`hachimi/pdf-to-markdown-rag-extractor`](https://apify.com/hachimi/pdf-to-markdown-rag-extractor) — a deterministic native-PDF extraction Actor built on a zero-AGPL MIT/BSD stack (`$1.00 / 1,000 pages`).

- **Apify Store**: https://apify.com/hachimi/pdf-to-markdown-rag-extractor
- **1-Click Live Example Task**: https://apify.com/hachimi/pdf-to-markdown-rag-extractor/examples/pdf-to-markdown-rag-extractor-task
- **Hosted MCP Endpoint**: `https://mcp.apify.com/?tools=actors%2Cdocs%2Chachimi%2Fpdf-to-markdown-rag-extractor`

## Why teams use this instead of generic PDF dumpers

1. **Typed financial tables (JSON + CSV + Markdown)**: Parses currencies, parenthesized negatives (`($1,234.50)`), European decimal commas (`€1.234,50`), and percentages into verified numeric values while keeping raw text and exact cell coordinates.
2. **Deterministic `cl100k_base` RAG chunks**: Strict hard ceiling (`<= 512` tokens by default, zero breaches) with stable SHA-256 document hashes, exact `pageStart` / `pageEnd` citations, and table IDs.
3. **Private base64 bytes or public HTTPS**: Send private PDFs as base64 bytes or run-scoped key-value store keys without exposing internal URLs.
4. **Honest scope (born-digital PDFs only)**: No hidden OCR guesses, no LLM hallucinations, no AGPL dependencies. Scanned pages (`needs_ocr`), blank pages (`blank_page`), encrypted PDFs (`encrypted_pdf`), corrupted files (`invalid_pdf`), and SHA-256 duplicates (`duplicate_pdf`) are explicitly flagged and **never billed**.

## 20-Document Golden Benchmark Summary (Original Rights-Cleared Suite)

Full machine-readable summary: [`benchmarks/summary_20pdf.json`](./benchmarks/summary_20pdf.json).

| Metric | Measured Result |
|---|---:|
| Documents submitted (19 unique byte streams + 1 duplicate) | `20` |
| Ruled tables evaluated | `13` across `12` documents |
| Normalized table cell exact match | **`335 / 335` (`100.0%`)** |
| Numeric cell parsing errors (`$`, `€`, `£`, `¥`, parenthesized negatives, `%`) | **`0 / 218`** |
| Token ceiling breaches (`cl100k_base`, limit `512`) | **`0`** (max observed: `512`) |
| Expected text parts present in reading order (incl. two-column layouts) | **`378 / 378`** |
| Billing parity (pages billed vs. delivered native pages; scans/blanks/dups `$0`) | **`23 / 23` (`100%`)** |
| Warm per-document wall-clock latency (`p50` / `p95`, 133 samples) | **`9.65 ms` / `1,748 ms`** *(p95 driven by 8-page 7,544-token narrative)* |

*Note: Benchmark corpus consists of original synthetic financial, multi-column, datasheet, Unicode, and adversarial edge-case PDFs. Native text PDFs only; image-only scans require an upstream OCR step.*

## Reproducible Head-to-Head Benchmark (`pypdf` Baseline vs. Structured Extraction)

Run the self-contained fixture generator and naive-extractor benchmark locally in under 5 seconds (generates 3 original synthetic PDFs: ruled financial grid with `($1,240.50)`, 2-column analyst brief, and borderless three-line financial table):

```bash
pip install -r benchmarks/requirements.txt
python benchmarks/repro_naive_vs_structured.py --write-report benchmarks/NAIVE_BASELINE_REPORT.md

# Optional: include live side-by-side Apify Actor results via base64 upload
export APIFY_TOKEN="your_token"
python benchmarks/repro_naive_vs_structured.py --run-apify
```

Latest measured `pypdf 7.2.0` baseline excerpts (`0/2` Markdown tables preserved, `0/2` parenthesized negatives typed, `3/3` two-column lines interleaved, `0` RAG chunks): [`benchmarks/NAIVE_BASELINE_REPORT.md`](./benchmarks/NAIVE_BASELINE_REPORT.md).

> **Need 100% air-gapped local execution on Windows (zero cloud upload)?** See the standalone zero-Python offline desktop edition: [DocGrid Local (`docgrid-local-free-trial`)](https://github.com/KouchaOguri/docgrid-local-free-trial).

## 1. Connect to Claude Desktop / Cursor (MCP)

See [`mcp/claude_desktop_config.json`](./mcp/claude_desktop_config.json):

```json
{
  "mcpServers": {
    "apify-pdf-rag-extractor": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "https://mcp.apify.com/?tools=actors%2Cdocs%2Chachimi%2Fpdf-to-markdown-rag-extractor",
        "--header",
        "Authorization: Bearer ${APIFY_TOKEN}"
      ]
    }
  }
}
```

## 2. Ingest Private Local PDFs into LangChain / Vector DB

```bash
pip install apify-client
export APIFY_TOKEN="your_token"
python examples/langchain_rag_ingest.py path/to/report.pdf
```

See [`examples/langchain_rag_ingest.py`](./examples/langchain_rag_ingest.py) (sends PDF bytes via `pdfBase64Files` — no public hosting needed) and [`examples/dify_export_adapter.py`](./examples/dify_export_adapter.py) (formats chunks for Dify / FastGPT custom-delimiter import).

## Pricing (Pay-Per-Event on Apify Store)

| Event | Price (USD) | Notes |
|---|---:|---|
| `apify-actor-start` | `$0.00005` | Once per run |
| `page-extracted` | **`$1.00 / 1,000 pages`** (`$0.001 / page`) | Unique born-digital PDF pages extracted; no extra charge per table or chunk |

Duplicate SHA-256 PDFs, scanned pages, blank pages, encrypted files, and invalid files incur **$0** page charges.

## License

MIT — these starter adapters and benchmark summaries are free to use and modify.
