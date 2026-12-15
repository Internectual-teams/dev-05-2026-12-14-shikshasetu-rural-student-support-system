# PY-0002-W4-01 - Implement CSV Data Ingestion and Cleaning Script

> **Project:** ShikshaSetu Rural Student Support System (Gramin Shiksha Vikas Foundation)  
> **Team:** Team-gamma · **Role:** Python Developer (Jeswanth Kumar) · **Part:** Data Pipeline & CLI Tool

As a Python developer, I want a robust data cleaning script that processes raw student CSV exports and removes inconsistencies so downstream ML dropout-risk pipelines receive clean, standardized data offline.

## Acceptance criteria
- [x] Generates a valid sample `student_raw.csv` file with 30-50 rows including intentional messy rows if file does not exist.
- [x] Cleans missing values and eliminates duplicate records.
- [x] Handles file I/O exceptions gracefully.
- [x] Includes comprehensive unit tests for cleaning functions.

## Approach & Design Decisions

1. **Zero External Dependencies (Offline-Capable):** Uses Python's standard library (`csv`, `re`, `dataclasses`, `datetime`, `pathlib`, `statistics`, `argparse`) so field coordinators can run it in offline rural centers without `pip` access.
2. **Sample Data Generation (`generate_sample_csv`):** Creates `student_raw.csv` with **40 rows** across operational states (`Bihar`, `Rajasthan`, `Madhya Pradesh`) containing intentional messy data:
   - Missing value tokens (`""`, `"NA"`, `"N/A"`, `"null"`, `"--"`)
   - Duplicate & near-duplicate `student_id` records with casing/whitespace differences
   - Formatting errors (`"88%"`, `"Grade 6"`, `"8th"`, `"01/12/2026"`, `"2026.12.02"`, `"  priya   verma "`, `"M.P."`)
   - Out-of-range numeric values (`-5`, `112`, `105`, `-1`) and an unidentifiable row missing `student_id`
3. **Deterministic Cleaning & Deduplication (`data_pipeline.py`):**
   - Normalizes IDs (`STU-XXXX`), names (collapsed spaces + title case), state aliases (`MP`/`M.P.` -> `Madhya Pradesh`, `RJ` -> `Rajasthan`), grades (`1`–`12`), percentages/scores (`0.0`–`100.0`), booleans (`Yes`/`No`), textbook counts (`0`–`50`), and ISO dates (`YYYY-MM-DD`).
   - Drops rows missing a valid `student_id`.
   - Deduplicates by normalized `student_id`, retaining the record with the highest completeness and latest `last_updated` date.
   - Imputes remaining missing numeric fields using column medians and categorical fields using safe defaults.
4. **Graceful File I/O & CLI (`main.py`):** Catches `FileNotFoundError`, `FileExistsError`, `IsADirectoryError`, `PermissionError`, `ValueError` (encoding/malformed CSV/missing headers), and `OSError`, reporting clear messages to `stderr` with non-zero exit codes.

## How to Run

### Run the Data Cleaning CLI
```powershell
python main.py
```
This automatically generates `student_raw.csv` (if missing) and writes `student_cleaned.csv`.

Optional CLI flags:
```powershell
python main.py --input student_raw.csv --output student_cleaned.csv
python main.py --generate-only --force-generate
python main.py --no-auto-generate -i custom_raw.csv -o custom_clean.csv
```

### Run Unit Tests
```powershell
python -m pytest -v
```
