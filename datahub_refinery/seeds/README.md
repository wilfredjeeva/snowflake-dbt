# dbt seeds (CSV → Snowflake table)

Put legacy-extract CSVs here, then run Actions → **dbt-seed-to-dev** from your **feature branch**.

No macro changes are required. Schema comes from the **folder path** (existing `generate_schema_name` behaviour).

## Layout

| Path | Snowflake table |
|------|-----------------|
| `seeds/Addresses/DimStreets_sql.csv` | `<DEV_DB>.ADDRESSES.DIMSTREETS_SQL` (**preferred**) |
| `seeds/DimStreets_sql.csv` | `<DEV_DB>.<profile default schema>.DIMSTREETS_SQL` (often `DEFAULT`) |

- File name (without `.csv`) = table name.
- First row = column headers.
- Ignore any `.sql` next to the CSV (`dbt seed` only reads `.csv`).

## Optional `target_schema` on the workflow

If the CSV is flat under `seeds/` and you pass **target_schema=Addresses**, the workflow copies it to `seeds/Addresses/` for that run only (still no macro edits).

## Size

Keep CSVs well under ~100 MB. Larger extracts need a stage / `COPY INTO` path later.
