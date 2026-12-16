#!/usr/bin/env python3
"""Run a committed .sql file against Snowflake (CI secrets via sf_connect).

Supports multi-statement files (e.g. several DROP / DML / SELECT separated by ;).
Each statement is executed one at a time (Snowflake default is 1 statement per execute).

Usage:
  SQL_FILE=scripts/python/sql/mo_2.sql python scripts/python/run_sql.py
  python scripts/python/run_sql.py scripts/python/sql/mo_2.sql

Writes:
  output/<sql_stem>.csv   (last SELECT result set, if any)
  output/<sql_stem>.html  (statement log + optional preview table)
"""

from __future__ import annotations

import html
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sf_connect import connect

OUTPUT_DIR = Path("output")
PREVIEW_ROWS = 50


def _sql_path() -> Path:
    raw = (os.environ.get("SQL_FILE") or "").strip()
    if not raw and len(sys.argv) > 1:
        raw = sys.argv[1].strip()
    if not raw:
        raise SystemExit(
            "Missing SQL path. Set SQL_FILE or pass as argv, e.g.\n"
            "  python scripts/python/run_sql.py scripts/python/sql/my.sql"
        )
    path = Path(raw)
    if not path.is_file():
        raise SystemExit(f"SQL file not found: {path}")
    if path.suffix.lower() != ".sql":
        raise SystemExit(f"Expected a .sql file, got: {path}")
    return path


def split_statements(sql_text: str) -> list[str]:
    """Split on ';' into non-empty statements (ignores comment-only chunks)."""
    statements: list[str] = []
    for chunk in sql_text.split(";"):
        stmt = chunk.strip()
        if not stmt:
            continue
        code_lines = [
            ln
            for ln in stmt.splitlines()
            if ln.strip() and not ln.strip().startswith("--")
        ]
        if not code_lines:
            continue
        statements.append(stmt)
    return statements


def _write_html(
    sql_text: str,
    sql_file: Path,
    stmt_log: list[str],
    df: pd.DataFrame | None,
    csv_path: Path | None,
) -> Path:
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    log_html = "<ol>" + "".join(f"<li><pre>{html.escape(s)}</pre></li>" for s in stmt_log) + "</ol>"
    if df is not None and not df.empty:
        preview = df.head(PREVIEW_ROWS)
        table_html = preview.to_html(index=False, border=0, classes="data", escape=True)
        result_meta = (
            f"Rows: {len(df)} | Columns: {len(df.columns)} | "
            f"CSV: {html.escape(csv_path.name if csv_path else '')} | "
            f"Preview: first {min(PREVIEW_ROWS, len(df))} rows"
        )
    else:
        table_html = "<p><em>No result-set (DDL/DML only, or empty SELECT).</em></p>"
        result_meta = f"Statements executed: {len(stmt_log)}"

    out = OUTPUT_DIR / f"{sql_file.stem}.html"
    out.write_text(
        f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <title>{html.escape(sql_file.name)}</title>
  <style>
    body {{ font-family: Segoe UI, Arial, sans-serif; margin: 24px; background: #f5f7fa; }}
    pre {{ background: #1e1e1e; color: #d4d4d4; padding: 12px; border-radius: 8px; overflow: auto; }}
    table.data {{ border-collapse: collapse; background: #fff; width: 100%; }}
    table.data th {{ background: #3D0F6E; color: #fff; text-align: left; padding: 8px 10px; }}
    table.data td {{ padding: 8px 10px; border-bottom: 1px solid #eee; }}
    .card {{ background: #fff; padding: 12px 16px; border-radius: 8px; margin-bottom: 16px;
             box-shadow: 0 1px 4px rgba(0,0,0,.08); }}
  </style>
</head>
<body>
  <h1>{html.escape(sql_file.name)}</h1>
  <p>Generated {html.escape(generated)} | {result_meta}</p>
  <div class="card">
    <h2>File</h2>
    <pre>{html.escape(sql_text.strip())}</pre>
  </div>
  <div class="card">
    <h2>Execution log</h2>
    {log_html}
  </div>
  <div class="card">
    <h2>Last result set</h2>
    {table_html}
  </div>
</body>
</html>
""",
        encoding="utf-8",
    )
    return out


def main() -> int:
    sql_file = _sql_path()
    sql_text = sql_file.read_text(encoding="utf-8").strip()
    if not sql_text:
        raise SystemExit(f"SQL file is empty: {sql_file}")

    statements = split_statements(sql_text)
    if not statements:
        raise SystemExit(f"No executable statements found in: {sql_file}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = OUTPUT_DIR / f"{sql_file.stem}.csv"

    print(f"SQL file : {sql_file}")
    print(f"Statements: {len(statements)}")
    print(sql_text)
    print("Connecting via GitHub Environment secrets (JWT)…")

    stmt_log: list[str] = []
    last_df: pd.DataFrame | None = None

    conn = connect()
    try:
        cur = conn.cursor()
        for i, stmt in enumerate(statements, start=1):
            one_liner = re.sub(r"\s+", " ", stmt).strip()
            print(f"\n=== Statement {i}/{len(statements)} ===")
            print(stmt)
            cur.execute(stmt)
            cols = cur.description
            if cols:
                rows = cur.fetchall()
                col_names = [d[0] for d in cols]
                last_df = pd.DataFrame(rows, columns=col_names)
                print(f"OK — rows: {len(last_df)}  columns: {col_names}")
                if not last_df.empty:
                    print(last_df.head(20).to_string(index=False))
                stmt_log.append(f"OK (result set {len(last_df)} rows): {one_liner}")
            else:
                # DDL / DML / DROP — no rowset
                rowcount = cur.rowcount
                print(f"OK — no result set (rowcount={rowcount})")
                stmt_log.append(f"OK (rowcount={rowcount}): {one_liner}")
        cur.close()
    finally:
        conn.close()

    wrote_csv = False
    if last_df is not None:
        last_df.to_csv(csv_path, index=False)
        wrote_csv = True
        print(f"\nWrote CSV : {csv_path.resolve()}")

    html_path = _write_html(
        sql_text,
        sql_file,
        stmt_log,
        last_df,
        csv_path if wrote_csv else None,
    )
    print(f"Wrote HTML: {html_path.resolve()}")
    print(f"\nDone — {len(statements)} statement(s) succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
