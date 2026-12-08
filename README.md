# CPO Geospatial Analytics

**A public demonstration of delivery cost, demand, performance, and vendor service-area analysis.**

This project grew out of a CPO Dashboard built for operational analysis at SnappMarket. The business question is practical: **where should a vendor’s service area be expanded, reduced, or revised when order demand, delivery cost, performance, and overlapping coverage are considered together?**

This repository contains an independently implemented demonstration of those analytical concepts. Its runnable application uses entirely synthetic orders, fictional vendors, and newly generated service polygons. Costs are expressed in arbitrary **demo units**.

![CPO Dashboard case-study cover](docs/images/cpo-dashboard-cover.png)

*Case-study image: the map comes from the original dashboard, with numerical cost values hidden. The scatter plot uses synthetic demo data. The runnable application generates its own fictional geography and data.*

## What the dashboard helps investigate

| View | Analytical question |
|---|---|
| H3 map at resolutions 7, 8, and 9 | How do cost, volume, and performance vary within a vendor’s service area? |
| Vendor service polygons | Where do service areas overlap? |
| Cost by ground distance | How does delivery cost vary across distance bands? |
| Order share and cost share | Which distance bands account for different shares of orders and delivery cost? |
| T1–T4 timing components | Which parts of the delivery process vary across distance bands? |
| Polygon cost versus delivery time | Which service areas warrant closer operational investigation? |

The dashboard supports human decisions. It does not automatically allocate orders, change vendor boundaries, or establish that a proposed coverage change will reduce cost.

## Run locally

**Python 3.12 is recommended** for the pinned dependencies. The package declares Python 3.10 as its minimum, and the demo was verified locally with **Python 3.12.16**; that check does not establish compatibility with every newer Python release. Dependency installation needs access to a Python package source; running the demo does not need company databases, credentials, or map-tile services.

### 1. Create an environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Or on macOS/Linux:

```bash
source .venv/bin/activate
```

### 2. Install and prepare the demonstration data

Run these commands from the repository root:

```bash
python -m pip install -e ".[dev]"
python -m cpo_demo.pipeline --rows 50000 --output data
```

The generator uses a reproducible seed and a fixed 14-day demonstration period, **January 1–14, 2026**. These dates and records are fictional examples, not current operational data.

### 3. Start the dashboard

```bash
python -m cpo_demo.app --data-dir data
```

Open [http://127.0.0.1:8050](http://127.0.0.1:8050).

To serve the same demo through Waitress:

```bash
python -m cpo_demo.app --data-dir data --production
```

Optional application arguments include `--host` and `--port`. The default binds to the local machine. The demonstration does not include the production application’s account-management layer.

## Why prepared Parquet and DuckDB?

Interactive filtering should query data that is already ready for analysis. In the original project, SQL Server and ClickHouse supply source information, and scheduled Python processing performs extraction, joins, business rules, validation, and aggregation. Prepared Parquet datasets serve the dashboard through DuckDB.

When a user changes a filter, DuckDB still executes an analytical query. The expensive source extraction and transformation process does not run again for that interaction.

The original analytical layer has held **8+ million aggregate records across seven datasets**. That count combines several analytical views of the same underlying orders; it is not a count of unique orders. This small public demo illustrates the design and does not reproduce the original workload or claim its performance.

## Original system and public demo

| Aspect | Original project | This repository |
|---|---|---|
| Sources | SQL Server and ClickHouse | Seeded synthetic-data generator |
| Data window | Daily rebuild of the latest 14 complete days | Fixed fictional 14-day period |
| Storage and queries | Prepared Parquet and DuckDB | Prepared Parquet and DuckDB |
| Geography | Operational H3 cells and vendor service polygons | H3 cells near a neutral origin and invented polygons |
| Presentation | Dash, Flask, and Waitress | Dash, Flask, and optional Waitress serving |
| Scheduling | Separate application-serving and daily-refresh jobs | Explicit local CLI commands |
| Publication | Validated staged data, backup, controlled restart | Validated versioned generation and `current.json` pointer |

## Data outputs

Each pipeline run creates a generation under `data/generations/`. The published generation is selected by `data/current.json`.

| File | Purpose |
|---|---|
| `fact_orders.parquet` | Synthetic order-level records |
| `dim_polygons.parquet` | Fictional service-area geometry and metadata |
| `agg_distance.parquet` | Additive metrics by distance and filter dimensions |
| `agg_hex7.parquet`, `agg_hex8.parquet`, `agg_hex9.parquet` | Additive metrics at three H3 resolutions |
| `agg_polygons.parquet` | Additive metrics by service polygon |
| `manifest.json` | Generation metadata and validation information |

The public demo has **five aggregate files**. Its file structure is intentionally smaller than the original seven-dataset analytical layer.

Rebuild with another reproducible sample:

```bash
python -m cpo_demo.pipeline --rows 100000 --seed 42 --output data
```

## Metric definitions and validation

For a filtered group:

```text
CPO = sum(delivery cost) / count(orders with known cost)
Cost availability = count(orders with known cost) / count(orders)
Average delivery time = sum(valid delivery time) / count(valid delivery time)
```

Missing delivery cost remains missing in the order-level data. Averages are calculated from additive numerators and denominators, so filtering and regrouping do not require averaging precomputed averages.

Before publishing a new generation, the pipeline checks order uniqueness, H3 validity and parent consistency, and reconciliation of order counts, known-cost counts, and delivery-cost totals. A validation failure prevents that generation from becoming current.

Run the automated checks:

```bash
python -m pytest
```

The application exposes `/health` for a basic readiness response, including generation information. This is separate from measuring query latency or sustained user capacity.

## Documentation

- [Architecture](docs/architecture.md)
- [Metric and geospatial methodology](docs/methodology.md)
- [LinkedIn post](docs/linkedin-post.md)
- [Publishing notes and image provenance](docs/publishing-notes.md)

## Scope

This is a portfolio demonstration, with independent sample data and implementation. It does not contain production database connectors, internal SQL, company credentials, operational Parquet files, or a claim of measured business savings. No license for the original company application or its assets is implied by this repository.
