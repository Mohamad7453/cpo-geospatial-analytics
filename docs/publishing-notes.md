# Publishing notes

## What this repository represents

This repository is an independently implemented public demonstration of a delivery-analytics approach used in the original CPO Dashboard project. Its runtime data, vendors, service polygons, and costs are fictional. It contains no production connectors or operational datasets.

The project description explains implemented analytical capabilities and architecture. It does not claim measured cost savings, an automatic coverage optimizer, or benchmarked response times.

## Cover-image provenance

The final case-study cover intentionally mixes an original dashboard view with a synthetic demonstration chart:

| Element | Provenance and disclosure |
|---|---|
| Geospatial map | Original dashboard screenshot; numerical cost values and identifying hover content are hidden or excluded |
| Cost-by-distance view | Cost values are hidden; the visual trend remains part of the project presentation |
| Bottom-right scatter | Synthetic demo data, retained as approved |
| External frame and headings | Portfolio presentation around the dashboard visuals |

Use this caption wherever the cover appears:

> Map from the dashboard, numerical cost values hidden; scatter uses synthetic demo data.

Do not label the whole image “synthetic data” or describe it as a screenshot of the runnable public app. The original map and visible relative patterns remain real. Removing numeric labels does not remove the information in a geographical boundary or the shape of a trend.

Where an OpenStreetMap basemap is shown, retain its attribution, including **© OpenStreetMap contributors**.

## Claims used in the post

| Claim | Intended meaning |
|---|---|
| “8+ million aggregate records across seven datasets” | Scale of an original prepared analytical layer, with several views of the same orders; not unique orders and not the sample size of this repository |
| “Prepared Parquet and DuckDB” | Heavy preparation is scheduled; filter interactions still execute analytical queries against prepared data |
| “Responsive interactive filtering” | Describes the reported user experience; no numerical latency or concurrency benchmark is asserted |
| “Supports service-area decisions” | Provides evidence for business review; it does not prove a specific saving or automatically change coverage |

The public post omits exact CPO values, vendor counts, order volumes, internal locations, and source-system identifiers.

## Repository contents

Include the independent demonstration code, synthetic-data generator, small generated example only if useful, tests, documentation, and the selected case-study image.

Keep production archives, original company source code, raw SQL, credential files, authentication databases, operational Parquet files, and execution logs out of the public repository. Runtime data and local environments should stay ignored by Git.

No license choice for the public implementation is made by this document. Do not copy a company license or attach one to company-owned assets by assumption. Choose a repository license intentionally when preparing the remote repository.

## Link and publication

The post says a public demonstration has been prepared. Add the actual repository link once it exists; do not use a placeholder URL as a live link. Publishing the repository or posting on LinkedIn is a separate action from preparing these files.
