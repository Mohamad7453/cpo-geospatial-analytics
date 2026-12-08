# LinkedIn post — CPO Dashboard

A vendor’s average Cost per Order can hide large differences across its service area.

At SnappMarket, I built a CPO Dashboard to help teams examine those differences and make better-informed decisions about vendor coverage.

The dashboard brings together order volume, delivery cost, operational performance, and overlapping service areas on an interactive H3 map.

It helps business teams:

• Compare cost and delivery performance across H3 resolutions 7, 8, and 9.

• Examine how ground distance affects delivery economics.

• Compare each distance band’s share of orders and delivery cost.

• Review vendor coverage and overlaps when considering which service areas to expand, reduce, or revise.

One of the main engineering challenges was making this analysis interactive. The prepared analytical layer contains 8+ million aggregate records across seven datasets. This count combines several analytical views of the same underlying orders.

I used Python to prepare the data from SQL Server and ClickHouse, then stored the results in Parquet. DuckDB handles pre-aggregation and the analytical queries behind the dashboard.

When a user changes a filter, the application queries these prepared datasets. It does not repeat the expensive extraction, joins, and transformations against the source databases. That separation keeps interactive filtering responsive while the data preparation runs on a daily schedule.

Plotly Dash, Flask, and Waitress bring the analytical layer into an application that business teams can use.

What I enjoyed most was connecting the engineering decisions to the business question: how can we evaluate service coverage using demand, cost, and delivery performance together?

I’ve also prepared a public demonstration with fictional data so others can explore the approach.

Visual note: the map comes from the dashboard, with numerical cost values hidden; the scatter uses synthetic demo data.

#DataAnalytics #AnalyticsEngineering #GeospatialAnalytics #DuckDB
