# Naive vs. structured PDF extraction

Three original synthetic fixtures generated with ReportLab 5.1.3. The baseline is pypdf 7.2.0 (layout mode) with blank vertical spacing disabled.

A Markdown pass requires the expected header, a pipe separator row, and all expected body rows. Numeric typing requires the expected negative as a numeric cell value. A mixed line contains both a left and a right marker. Column order requires all left markers in sequence followed by all right markers in sequence. The chunk check requires chunks of at most 512 tokens with page anchors and matching output across repeated runs.

Apify status: not run.

| Fixture | Extractor | Markdown table | Typed negative | Two-column reading order | Chunks |
|---|---|---|---|---|---|
| `01_financial_grid.pdf` | pypdf 7.2.0 (layout mode) | no | no | n/a | 0 chunks |
| `02_two_column_brief.pdf` | pypdf 7.2.0 (layout mode) | n/a | n/a | 3 mixed lines, 6/6 markers, column order no | 0 chunks |
| `03_three_line_table.pdf` | pypdf 7.2.0 (layout mode) | no | no | n/a | 0 chunks |

## Verbatim baseline excerpts

### `01_financial_grid.pdf`

~~~text
Quarterly results
  Quarter                 Revenue                   Operating result                  Gross margin
  Q1                      $8,410.00                 ($1,240.50)                       68.40%
  Q2                      $9,020.00                 $880.25                           70.10%
  Q3                      $9,580.00                 $1,140.00                         71.25%
  Q4                      $9,960.00                 $1,520.75                         72.00%
~~~

### `02_two_column_brief.pdf`

~~~text
LEFT_COL_1 Revenue rose on contract renewals.                    RIGHT_COL_1 Costs rose as freight rates increased.
LEFT_COL_2 New orders remained steady in June.                   RIGHT_COL_2 Margins improved after price changes.
LEFT_COL_3 The backlog supports the next quarter.                RIGHT_COL_3 Cash reserves covered scheduled debt.
~~~

### `03_three_line_table.pdf`

~~~text
Quarterly portfolio results
 Quarter                Revenue                   Operating result                 Gross margin
 Q1                     $5,090.00                 ($325.75)                        61.20%
 Q2                     $5,320.00                 $412.50                          63.10%
 Q3                     $5,650.00                 $580.00                          64.90%
~~~
