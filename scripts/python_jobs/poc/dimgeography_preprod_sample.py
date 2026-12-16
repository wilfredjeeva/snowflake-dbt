#!/usr/bin/env python3
"""One-off: SELECT * FROM PREPROD_GOLD.GEOGRAPHY.DIMGEOGRAPHY LIMIT 100.

Run via Actions > python-script-execution:
  target_env  = preprod
  script_path = scripts/python_jobs/poc/dimgeography_preprod_sample.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from python_jobs.sf_connect import connect

SQL = """
SELECT *
FROM PREPROD_GOLD.GEOGRAPHY.DIMGEOGRAPHY
LIMIT 100
"""

OUTPUT_DIR = Path("output")
CSV_PATH = OUTPUT_DIR / "dimgeography_preprod_sample.csv"


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Connecting via GitHub Environment secrets (JWT)…")
    print(SQL.strip())
    conn = connect()
    try:
        df = pd.read_sql(SQL, conn)
        print(f"Rows: {len(df)}  Columns: {list(df.columns)}")
        print(df.to_string(index=False, max_rows=20))
        df.to_csv(CSV_PATH, index=False)
        print(f"Wrote CSV: {CSV_PATH.resolve()}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
