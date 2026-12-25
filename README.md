# Venmito – Data Engineering Project

**Author:** Daniella Melero Pereira  
**Email:** daniellaisabellee@gmail.com  
**Phone:** 787-427-9999

A complete, local, reproducible pipeline for ingesting heterogeneous data (**JSON, YAML, CSV, XML**), conforming it into a unified **SQLite** model, generating business insights, and exposing them through:

- a non-technical **dashboard** (static HTML with charts), and  
- a technical **CLI** (SQL-backed analytics for power users).

This README explains **what** was built, **why**, and **how** to run, debug, and extend it.

---

## Table of Contents

- [Project Goals](#project-goals)
- [What’s Included](#whats-included)
- [Architecture & Data Flow](#architecture--data-flow)
- [Data Sources & Normalization](#data-sources--normalization)
  - [People](#people)
  - [Transactions & Items](#transactions--items)
  - [Promotions](#promotions-critical-column-responded)
  - [Transfers](#transfers)
- [Persistence & SQLite Views](#persistence--sqlite-views)
- [Non-Technical Consumption: Executive Dashboard](#non-technical-consumption-executive-dashboard)
- [Technical Consumption: CLI](#technical-consumption-cli)
- [Setup & Quick Start](#setup--quick-start)
- [How to Rebuild / Refresh](#how-to-rebuild--refresh)
- [Troubleshooting & Common Pitfalls](#troubleshooting--common-pitfalls)
- [Design Choices & Rationale](#design-choices--rationale)
- [Extending the Project](#extending-the-project)
- [Security, Privacy, and Data Handling](#security-privacy-and-data-handling)
- [FAQ](#faq)

---

## Project Goals

- Unify messy data from **JSON, YAML, CSV, XML**.  
- Persist consolidated data to **SQLite** (durable, queryable, reproducible).  
- Surface insights for non-technical users (**HTML dashboard**).  
- Enable deep analysis for technical users (**CLI** using SQL views).  
- Keep maintenance low (minimal deps, clear normalization, repeatable builds).

---

## What’s Included

```text
venmito_local/
├─ data/                      # Raw sources (drop updates here)
│  ├─ people.json             # Customer profiles (uses telephone)
│  ├─ people.yml              # Customer profiles (uses phone)
│  ├─ promotions.csv          # Campaign responses (uses telephone + responded)
│  ├─ transactions.xml        # Sales transactions (has phone)
│  └─ transfers.csv           # Company transfers (no customer phone)
│
├─ output/                    # Generated artifacts (by ETL)
│  ├─ venmito.sqlite          # Unified SQLite DB
│  ├─ venmito_dashboard.html  # Executive dashboard (open in browser)
│  ├─ report_assets/          # PNG charts
│  └─ exports/                # CSV exports from canonical views
│
├─ cli/
│  └─ venmito_cli.py          # Technical CLI for analytics
│
├─ scripts/
│  └─ etl_build.py            # ETL: ingest → conform → persist → views → charts → HTML
│
├─ requirements.txt           # Minimal Python deps
└─ README.md                  # This document
```

---

## Architecture & Data Flow

```mermaid
flowchart LR
  A[Raw Data: JSON/YAML/CSV/XML] --> B[ETL Ingest (pandas, yaml, xml.etree)]
  B --> C[Normalize & Map<br/>headers, phones, synonyms]
  C --> D[SQLite: tables]
  D --> E[SQLite Views<br/>(v_tx_detailed, v_item_revenue, ...)]
  E --> F[Charts (Matplotlib)]
  F --> G[Static HTML Dashboard]
  E --> H[CLI (SQL-backed analytics)]
  D --> I[Exports (CSV)]
```

**ETL (`scripts/etl_build.py`)**  
- **Ingest:**  
  - JSON via `json` + `pandas.json_normalize`  
  - YAML via `yaml.safe_load` *(optional dependency)*  
  - CSV via `pandas.read_csv`  
  - XML via `xml.etree.ElementTree`
- **Conform:**  
  - Normalize headers (lowercase, trim, spaces → `_`)  
  - Normalize phones to `###-###-####` via `std_phone`  
  - Map synonyms (e.g., `telephone → phone`)  
  - Merge people (JSON + YAML) and de-duplicate with coalescing key (**phone → email → id**)
- **Persist:** save normalized tables to `output/venmito.sqlite`
- **Model:** create analytic views (see below)
- **Output:** charts (Matplotlib), HTML dashboard, CSV exports

**Consumption paths**  
- Non-technical: open `output/venmito_dashboard.html`  
- Technical: run `cli/venmito_cli.py` commands

---

## Data Sources & Normalization

### People
**Files:** `people.json` (uses `telephone`), `people.yml` (uses `phone`)  
**Steps:**
- Map `telephone → phone`  
- Create `full_name = first_name + ' ' + last_name`  
- Normalize phone via `std_phone`  
- Deduplicate across sources by coalescing key: **phone → email → id**

### Transactions & Items
**File:** `transactions.xml`  
**Tables:**  
- `transactions(transaction_id, date, store, phone)`  
- `transaction_items`: item lines with `line_total` computed from available fields  
**Views:**  
- `v_tx_detailed`: transactions + items + people  
- `v_store_revenue`: store daily revenue  
- `v_item_revenue`: per-item revenue (units, lines, totals)

### Promotions (critical column: `responded`)
**File:** `promotions.csv`  
**Key fields:**  
- `telephone` (mapped to canonical `phone`)  
- `responded`: `"Yes"` = **Accepted**, `"No"` = **Rejected**  
**Robustness:**  
- Header variants (e.g., `Responded ` with trailing space) are aliased to `responded`  
- Values trimmed + lowercased in SQL (e.g., `' YES '`, `'Yes please'` → **accepted**)

### Transfers
**File:** `transfers.csv`  
**Notes:**  
- No customer phone → company-level and monthly KPIs  
- Normalize amount from one of: `amount`, `value`, `transfer_amount`  
- Parse dates; aggregate by `strftime('%Y-%m', date)`

---

## Persistence & SQLite Views

Created by the ETL for stable, documented interfaces:

- `v_tx_detailed` – transaction/line items + people  
- `v_item_revenue` – per-item revenue ranking  
- `v_store_revenue` – store revenue by day  
- `v_promotions_summary` – Accepted/Rejected derived from `responded` with robust matching  
- `v_transfer_overall` – overall count/sum/avg of transfers  
- `v_transfer_monthly` – monthly rollups of transfers  
- `v_rfm` – recency (days), frequency (orders), monetary (spend) + simple R/F/M scores

---

## Non-Technical Consumption: Executive Dashboard

**File:** `output/venmito_dashboard.html`

**Includes**
- **KPI cards:** Top Product, Top Store, Top Customer, Transfers (overall)  
- **Charts:**  
  - Top 10 Products by Revenue (bar)  
  - Revenue by Store (bar)  
  - Monthly Revenue Trend (line)  
  - **Promotions: Accepted vs Rejected** (grouped bars, computed from `responded`)  
- **Tables:**  
  - Promotions snapshot (Accepted/Rejected per promotion)  
  - Top items and Top customers (samples)

*Why static HTML?* Zero backend, opens anywhere, easy to version/archive/share.

---

## Technical Consumption: CLI

**Script:** `cli/venmito_cli.py`  
**Output:** JSON (easy to read, or pipe to `jq`/Python)

```bash
# Top products, top stores
python cli/venmito_cli.py --top-products
python cli/venmito_cli.py --top-stores

# Lookup a customer’s recent purchases
python cli/venmito_cli.py --customer 414-618-5713

# Promotions summary (Accepted/Rejected from `responded`)
python cli/venmito_cli.py --promotions-summary

# Per-person promotion roster with normalized yes/no (inline)
python cli/venmito_cli.py --promotions-roster

# Transfers rollups
python cli/venmito_cli.py --transfers-overall
python cli/venmito_cli.py --transfers-monthly

# RFM: top 25 customers by Monetary
python cli/venmito_cli.py --rfm-top

# Ad-hoc SQL (be careful!)
python cli/venmito_cli.py --sql "SELECT * FROM v_item_revenue LIMIT 5;"
```

---

## Setup & Quick Start

Open in **VS Code** (project root).

### 1) (Optional) Create a virtual env
```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

### 2) Install dependencies
```bash
pip install -r requirements.txt
```

### 3) Build everything
```bash
python scripts/etl_build.py
```

### 4) Open the dashboard
```bash
# macOS
open output/venmito_dashboard.html
# Windows
start outputenmito_dashboard.html
# Linux
xdg-open output/venmito_dashboard.html
```

---

## How to Rebuild / Refresh

When any `data/` file changes:
```bash
python scripts/etl_build.py
open output/venmito_dashboard.html
```

If a view changed or the DB seems stale:
```bash
rm -f output/venmito.sqlite
python scripts/etl_build.py
```

---

## Troubleshooting & Common Pitfalls

### Promotions chart/table shows zeros
Earlier versions didn’t read `responded`. The ETL now computes the snapshot directly from `responded` and rebuilds the view to use `responded`.

**Fix (clean rebuild):**
```bash
rm -f output/venmito.sqlite
python scripts/etl_build.py
```

**Sanity checks:**
```bash
python cli/venmito_cli.py --sql "SELECT responded, COUNT(*) c FROM promotions GROUP BY responded ORDER BY c DESC;"
python cli/venmito_cli.py --promotions-summary
```

### KeyError for CSV columns (e.g., `amount`)
Different schemas across files. ETL searches common candidates and normalizes; extend candidate lists in `etl_build.py` if needed.

### `sqlite3.OperationalError: no such column`
Old views in an old DB. Delete `output/venmito.sqlite` and rebuild.

### Weird `Responded` header
Trailing-space headers (e.g., `Responded `) are aliased to `responded` during ETL.

### Matplotlib “font cache” delay / `{ font-family` KeyError
First run warms the cache. HTML generation uses `string.Template` (not `.format`) to avoid CSS/format clashes.

---

## Design Choices & Rationale

- **SQLite:** zero-config, portable, ideal for local analytics and CI artifacts.  
- **Views:** stable, documented abstraction for consumers (dashboard/CLI/SQL).  
- **`responded` as source of truth:** matches file of record; no synthetic columns.  
- **Static dashboard:** simple to open/share; no server to maintain.  
- **CLI JSON:** friendly for devs and automation (`jq`, notebooks, scripts).  
- **Minimal deps:** Pandas + Matplotlib (+ optional PyYAML) keeps setup light.

---

## Extending the Project

**KPIs & Insights**
- Promotions conversion rate = `accepted / (accepted + rejected)`  
- Flag high-rejection promotions  
- RFM-based customer segments; cohort analysis  
- Market-basket affinity (co-purchase) insights

**CLI Flags**
- `--promotions-conversion`  
- `--store-kpis` (avg basket size, repeat rate)  
- `--affinity --item="Soda"`

**Dashboard**
- Add conversion % badges, rejection warnings  
- Add “Last Built” timestamp and tiny JS filters

**Data Quality**
- Add validation step & contracts (expected columns/types) with a summary report

---

## Security, Privacy, and Data Handling

- All processing is **local**; no external calls in ETL/CLI.  
- DB and exports live in `output/`; restrict access or add encryption if needed.  
- Phone normalization formats numbers; add masking for public exports if required.

---

## FAQ

**Do charts update when data changes?**  
Yes—re-run:
```bash
python scripts/etl_build.py
```

**Why no per-customer stats for transfers?**  
The file lacks customer phones; we compute company-level and monthly KPIs.

**What counts as Accepted/Rejected?**  
`responded = 'Yes'` (and variants like `" YES "`, `"Yes please"`) → **Accepted**.  
`responded = 'No'` (and variants like `"No thanks"`) → **Rejected**.

**I pulled changes and got a view error.**  
Delete the DB and rebuild:
```bash
rm -f output/venmito.sqlite
python scripts/etl_build.py
```
