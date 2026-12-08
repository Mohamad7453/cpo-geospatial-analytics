# Architecture

## The analytical problem

A vendor’s overall cost per order can conceal differences inside its delivery area. The dashboard brings geographical order demand, delivery cost, performance, and service-area overlap into one analytical workflow. Teams can investigate a costly or slow area, compare its order volume, and examine neighboring vendor coverage before deciding whether to revise a boundary.

The architecture separates **preparation of analysis-ready data** from **queries triggered by user interaction**.

## Original project

The original project combines SQL Server order, cost, and performance information with ClickHouse spatial information. Python prepares an enriched order dataset, derives H3 views, builds aggregates with DuckDB, and stores the results in Parquet.

```mermaid
flowchart TD
    S["SQL Server"] --> E["Python extraction and enrichment"]
    C["ClickHouse"] --> E
    E --> F["Staged order-level Parquet"]
    F --> A["DuckDB aggregates"]
    A --> V{"Validation passes?"}
    V -->|Yes| P["Publish prepared datasets"]
    V -->|No| K["Keep existing live dataset"]
    P --> Q["DuckDB analytical queries"]
    K --> Q
    U["Dashboard filters"] --> Q
    Q --> D["Dash visualizations"]
```

### The two scheduled jobs

The application-serving job runs the Dash/Flask application through Waitress. The daily-refresh job rebuilds the latest 14 complete days, allowing previously incomplete cost data to be reconsidered.

The new dataset is built and validated while the existing dataset is available. The refresh job then stops the application for publication and restarts it afterward. The previous dataset is retained as a backup, with recovery logic for publication failures. This is a controlled interruption; the design is not presented as zero downtime.

### What a filter interaction does

A filter change produces an analytical query against prepared Parquet datasets. DuckDB applies the selected dimensions and computes the required aggregate sums. The application calculates ratios such as CPO from those sums and renders the result.

Source extraction, large operational joins, and the complete ETL process are outside that request path. This is the central performance design choice. It does not mean that no query runs when a filter changes.

## Public demonstration

The runnable repository is an independent implementation. It replaces the source databases with a reproducible synthetic-data generator and demonstrates the same preparation-and-query separation.

```mermaid
flowchart TD
    G["Seeded synthetic orders and polygons"] --> B["Build a new generation"]
    B --> F["Order facts and aggregate Parquet"]
    F --> V{"Validation passes?"}
    V -->|Yes| P["Replace current.json pointer"]
    V -->|No| K["Keep current generation"]
    P --> R["Resolve published generation"]
    K --> R
    R --> Q["DuckDB filtered queries"]
    U["Date, vendor, business line, H3 filters"] --> Q
    Q --> D["Dash charts and KPIs"]
```

### Dataset generations

The pipeline writes a new directory under `data/generations/`, validates its contents, and then replaces `data/current.json` using a filesystem replacement operation. Readers resolve the selected generation from that pointer.

The pointer is the publication boundary. Building all files in a generation is not a single atomic operation; the generation is kept unpublished until validation completes. Previous generation directories are retained; there is no automatic cleanup policy.

Each dashboard callback and health response creates a `QueryService.snapshot()` that pins one published generation for all of its queries and metadata reads. A running callback finishes against its immutable generation even if new data is published; a later callback can observe the new generation without restarting the application. Standalone query-service calls resolve the published generation independently unless a snapshot is used. The demo does not claim to implement multi-host coordination or distributed transactional storage.

### Serving

The local command uses Dash’s development server with debug mode disabled. Adding `--production` uses Waitress. Flask is the underlying web application framework. The demo’s `/health` route reports readiness and generation metadata; it is not a throughput or uptime benchmark.

### Demonstration boundaries

- The dates, vendors, order records, costs, and operational timings are synthetic.
- The default data window is fixed for reproducibility, rather than driven by today’s date.
- The H3 cells are valid geographical cells near a neutral origin; their association with vendors and demand is fictional.
- The map uses a neutral background without live map tiles.
- The demo has five aggregate files and a smaller sample size than the original analytical layer.
- Production authentication, source connectors, scheduling, and organization-specific business rules are outside this repository.

The cover image documents the original project and has different provenance from the runnable demo. See [publishing notes](publishing-notes.md).
