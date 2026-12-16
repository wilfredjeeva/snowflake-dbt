# Python / SQL jobs on Snowflake (via GitHub Actions)

Use the **`python-script-execution`** workflow to run a committed **`.py`** script or **`.sql`** file against a Snowflake Environment (`DEV`, `test`, `preprod`, `prod`).

Cron/schedules come later. For now everything is **Run workflow** (manual).

## How a team member runs a SQL query (preferred for one-off SELECTs)

1. Branch from `main` (or your team’s working branch).
2. Add any `.sql` under `scripts/SQL/`, e.g. `scripts/SQL/my_query.sql`.
3. Push the branch.
4. GitHub → **Actions** → **python-script-execution** → **Run workflow** (select **that branch**).
5. Fill in:
   - **run_title** — e.g. `Sai DimGeography check`
   - **target_env** — match the objects in the SQL (`preprod` for `PREPROD_GOLD…`)
   - **script_path** — whatever you added, e.g. `scripts/SQL/my_query.sql` (typed each run; nothing is locked to one file)
6. Download the Actions artifact (`output/*.csv` + `*.html`).

No Python wrapper needed for plain SQL. The workflow always uses the shared runner `scripts/python/run_sql.py`; only **your** SQL path changes per run.

## How a team member runs a Python script

1. Add your script under this folder, e.g.  
   `scripts/python_jobs/my_team/my_job.py`
2. Open a PR / merge it to the branch you will dispatch from (usually `test`).
3. GitHub → **Actions** → **python-script-execution** → **Run workflow**
4. Fill in:
   - **run_title** — e.g. `Nilesh OpenData cleanup`
   - **target_env** — `DEV` (or test / preprod / prod)
   - **script_path** — `scripts/python_jobs/my_team/my_job.py`
5. Open the run log → **Run Python or SQL job** to see stdout (query results, prints).

You do **not** put Snowflake passwords in the script. CI injects the Environment secrets.

## Minimal script template

```python
#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/
from python_jobs.sf_connect import connect

def main() -> int:
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT CURRENT_TIMESTAMP()")
        print(cur.fetchone())
        cur.close()
    finally:
        conn.close()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
```

## Proof script

`scripts/poc_snowflake_connect.py` runs a generator `SELECT` and prints 5 rows. Use that path first to prove connectivity.
