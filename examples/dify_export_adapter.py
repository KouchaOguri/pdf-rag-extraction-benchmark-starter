"""Convert Apify dataset items from hachimi/pdf-to-markdown-rag-extractor
into a Dify / FastGPT custom-delimiter Markdown file.
"""

import json
import sys
from pathlib import Path

DELIMITER = "\n\n===RAG_CHUNK===\n\n"


def convert_dataset_json_to_dify_md(dataset_json_path: Path, out_md_path: Path) -> int:
    items = json.loads(dataset_json_path.read_text(encoding="utf-8"))
    chunks = [x for x in items if x.get("recordType") == "chunk"]
    blocks = []
    for c in chunks:
        header = (
            f"<!-- source: {c.get('filename')} | pages: {c.get('pageStart')}-{c.get('pageEnd')} "
            f"| tokens: {c.get('tokenCount')} | chunk_id: {c.get('chunkId')} -->\n"
        )
        blocks.append(header + c.get("text", "").strip())
    out_md_path.write_text(DELIMITER.join(blocks) + "\n", encoding="utf-8")
    return len(blocks)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python examples/dify_export_adapter.py <dataset.json> <output_dify.md>")
        raise SystemExit(1)
    n = convert_dataset_json_to_dify_md(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"Wrote {n} chunks to {sys.argv[2]} (use custom delimiter: ===RAG_CHUNK===)")
