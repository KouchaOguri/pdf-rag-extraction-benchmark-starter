# SPDX-License-Identifier: MIT
import base64
import hashlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pypdf import PdfReader

from benchmarks import repro_naive_vs_structured as bench


class ReproTests(unittest.TestCase):
    def setUp(self):
        bench.FIXTURE_ROOT.mkdir(exist_ok=True)
        temp_dir = TemporaryDirectory(dir=bench.FIXTURE_ROOT)
        self.addCleanup(temp_dir.cleanup)
        self.directory = Path(temp_dir.name)
        self.paths = bench.generate_fixtures(self.directory / "first")

    def test_fixtures_are_byte_reproducible_and_have_expected_rules(self):
        repeated = bench.generate_fixtures(self.directory / "second")
        self.assertEqual([path.name for path in self.paths], [bench.GRID, bench.BRIEF, bench.THREE_LINE])
        for original, copy, expected_pages in zip(self.paths, repeated, (1, 2, 1)):
            with self.subTest(fixture=original.name):
                self.assertEqual(original.read_bytes(), copy.read_bytes())
                self.assertEqual(len(PdfReader(original).pages), expected_pages)

        for path, horizontal, vertical in ((self.paths[0], 6, 5), (self.paths[2], 3, 0)):
            operations = PdfReader(path).pages[0].get_contents().operations
            segments = [
                (start, end) for (start, first), (end, second) in zip(operations, operations[1:])
                if first == b"m" and second == b"l"
            ]
            self.assertEqual(len(segments), horizontal + vertical)
            self.assertEqual(sum(start[1] == end[1] for start, end in segments), horizontal)
            self.assertEqual(sum(start[0] == end[0] for start, end in segments), vertical)

    def test_baseline_measures_plain_text_failures(self):
        outputs = {path.name: bench.extract_baseline(path) for path in self.paths}
        self.assertIn("68.40%", outputs[bench.GRID].text)
        for name, (raw, _) in bench.NEGATIVES.items():
            with self.subTest(fixture=name):
                self.assertIn(raw, outputs[name].text)
                self.assertEqual(bench.metric_cells(name, outputs[name]), ("no", "no", "n/a", "0 chunks"))

        brief = outputs[bench.BRIEF]
        self.assertIn("Observation 42.", brief.text)
        self.assertEqual(
            bench.metric_cells(bench.BRIEF, brief),
            ("n/a", "n/a", "3 mixed lines, 6/6 markers, column order no", "0 chunks"),
        )
        self.assertIn("LEFT_COL_1", bench.render_report(outputs))

    def test_apify_request_and_scoring_with_mock_dataset(self):
        expected_files = {path.name: path.read_bytes() for path in self.paths}

        def respond(request, *, timeout):
            self.assertEqual(request.get_method(), "POST")
            self.assertTrue(request.full_url.endswith("/hachimi~pdf-to-markdown-rag-extractor/run-sync-get-dataset-items"))
            self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
            self.assertGreater(timeout, 0)
            payload = json.loads(request.data)
            self.assertEqual(payload["chunkSizeTokens"], 512)
            self.assertEqual(payload["outputMode"], "all")
            submitted = {
                item["filename"]: base64.b64decode(item["contentBase64"], validate=True)
                for item in payload["pdfBase64Files"]
            }
            self.assertEqual(submitted, expected_files)

            items = []
            for name, pdf in submitted.items():
                digest = hashlib.sha256(pdf).hexdigest()
                is_brief = name == bench.BRIEF
                markdown = "\n".join(bench.BRIEF_ORDER) if is_brief else "# Quarterly results"
                items.extend([
                    {"docSha256": digest, "recordType": "document", "markdown": markdown},
                    {
                        "docSha256": digest, "recordType": "chunk", "chunkIndex": 0,
                        "chunkId": f"{digest[:16]}:c0001", "text": markdown,
                        "tokenCount": 512, "pageStart": 1, "pageEnd": 2 if is_brief else 1,
                    },
                ])
                if name in bench.TABLES:
                    header, *rows = bench.TABLES[name]
                    pipe_table = "\n".join(" | ".join(row) for row in (header, ("---",) * len(header), *rows))
                    raw, value = bench.NEGATIVES[name]
                    items.append({
                        "docSha256": digest, "recordType": "table", "markdownTable": pipe_table,
                        "cells": [{"rawText": raw, "numericValue": value}],
                    })
            return io.BytesIO(json.dumps(items).encode("utf-8"))

        with patch.object(bench, "urlopen", side_effect=respond) as post:
            report = bench.run_benchmark(self.directory / "actor", "test-token")

        self.assertEqual(post.call_count, 2)
        self.assertEqual(report.count("Apify (live)"), 3)
        self.assertEqual(report.count("Apify (live) | yes | yes"), 2)
        self.assertIn("0 mixed lines, 6/6 markers, column order yes", report)
        self.assertEqual(report.count("capped yes, page anchors yes, repeat match yes"), 3)

    def test_chunk_scoring_rejects_over_limit_invalid_anchors_and_unstable_output(self):
        chunks = ((0, "chunk-id", "text", 513, 0, 2),)
        repeated = ((0, "chunk-id", "changed", 513, 0, 2),)
        self.assertIn(
            "capped no, page anchors no, repeat match no",
            bench.chunk_result(chunks, repeated, pages=2),
        )


if __name__ == "__main__":
    unittest.main()
