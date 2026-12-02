"""Send a local born-digital PDF via base64 to hachimi/pdf-to-markdown-rag-extractor
and emit LangChain-ready chunk dicts with exact page & SHA-256 citations.
"""

import base64
import json
import os
import sys
from pathlib import Path
from apify_client import ApifyClient


def extract_pdf_to_rag_docs(pdf_path: Path, chunk_size: int = 512, overlap: int = 64) -> dict:
    client = ApifyClient(os.environ["APIFY_TOKEN"])
    b64 = base64.b64encode(pdf_path.read_bytes()).decode("ascii")

    run_input = {
        "pdfBase64Files": [{"filename": pdf_path.name, "contentBase64": b64}],
        "outputMode": "all",
        "chunkSizeTokens": chunk_size,
        "chunkOverlapTokens": overlap,
        "extractTables": True,
        "includePageDetails": True,
    }

    run = client.actor("hachimi/pdf-to-markdown-rag-extractor").call(run_input=run_input)
    items = list(client.dataset(run["defaultDatasetId"]).iterate_items())

    chunks = [x for x in items if x.get("recordType") == "chunk"]
    tables = [x for x in items if x.get("recordType") == "table"]
    warnings = [x for x in items if x.get("recordType") == "warning"]

    langchain_docs = [
        {
            "page_content": c["text"],
            "metadata": {
                "source": c.get("filename"),
                "document_sha256": c.get("documentSha256"),
                "chunk_id": c.get("chunkId"),
                "chunk_index": c.get("chunkIndex"),
                "page_start": c.get("pageStart"),
                "page_end": c.get("pageEnd"),
                "token_count": c.get("tokenCount"),
            },
        }
        for c in chunks
    ]
    return {"documents": langchain_docs, "tables": tables, "warnings": warnings}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python examples/langchain_rag_ingest.py <path-to-pdf>")
        raise SystemExit(1)
    result = extract_pdf_to_rag_docs(Path(sys.argv[1]))
    print(
        f"Extracted {len(result['documents'])} RAG chunks, "
        f"{len(result['tables'])} typed tables, {len(result['warnings'])} warnings."
    )
    if result["documents"]:
        print(json.dumps(result["documents"][0], indent=2, ensure_ascii=False))
