"""Run the standalone synthetic CPO portfolio dashboard."""
from __future__ import annotations

import argparse
from pathlib import Path

from dash import Dash, Input, Output, dcc, html
from flask import jsonify

from .figures import distance_chart, h3_map, polygon_scatter, share_chart, timing_chart
from .queries import QueryService


GRAPH_CONFIG = {"displaylogo": False, "responsive": True, "scrollZoom": False}


def _format(value, *, decimals: int = 1, suffix: str = "") -> str:
    if value is None:
        return "—"
    try:
        import math
        if not math.isfinite(float(value)):
            return "—"
        return f"{float(value):,.{decimals}f}{suffix}"
    except (TypeError, ValueError):
        return "—"


def _cards(values: dict):
    specs = [
        ("Orders", "orders", 0, ""),
        ("Cost / Order", "cpo", 2, ""),
        ("Cost availability", "cost_availability_pct", 1, "%"),
        ("Delivery time", "delivery_minutes", 1, " min"),
        ("Ground distance", "ground_distance_m", 0, " m"),
        ("Vendors", "vendors", 0, ""),
    ]
    return [html.Div(className="kpi-card", children=[
        html.Div(label, className="kpi-label"),
        html.Div(_format(values.get(key), decimals=decimals, suffix=suffix), className="kpi-value"),
        html.Div("Arbitrary demo units" if key == "cpo" else "Synthetic data", className="kpi-note"),
    ]) for label, key, decimals, suffix in specs]


def create_app(data_dir: str | Path = "data") -> Dash:
    """Create a local demo app. Data must already be built by the pipeline."""
    service = QueryService(Path(data_dir))
    metadata = service.metadata()
    if metadata.get("synthetic") is not True:
        raise ValueError("This portfolio application requires a synthetic demo dataset.")
    app = Dash(__name__, title="CPO Dashboard | Synthetic Demo", assets_folder=str(Path(__file__).parent / "assets"))
    app.layout = html.Main(className="page", children=[
        html.Header(className="header card", children=[
            html.Div([
                html.Div("PORTFOLIO DEMONSTRATION", className="eyebrow"),
                html.H1("CPO Dashboard"),
                html.P("Geospatial delivery cost and performance analytics", className="subtitle"),
            ]),
            html.Div("SYNTHETIC DEMO DATA", className="demo-badge"),
        ]),
        html.Div(className="disclosure", children=(
            "All orders, vendors, metrics, and service areas in this application are fictional. "
            "Costs use arbitrary demo units. This is an independent portfolio demonstration, not a production system."
        )),
        html.Section(className="filters", children=[
            html.Div(className="card filter", children=[html.Label("Date range"), dcc.DatePickerRange(
                id="date-range", start_date=metadata["min_date"], end_date=metadata["max_date"],
                min_date_allowed=metadata["min_date"], max_date_allowed=metadata["max_date"],
                display_format="YYYY-MM-DD",
            )]),
            html.Div(className="card filter", children=[html.Label("Vendor"), dcc.Dropdown(
                id="vendor-filter", options=[{"label": row["vendor_title"], "value": row["vendor_id"]} for row in metadata["vendors"]],
                value=[], multi=True, placeholder="All demo vendors",
            )]),
            html.Div(className="card filter", children=[html.Label("Business line"), dcc.Dropdown(
                id="business-filter", options=[{"label": value, "value": value} for value in metadata["business_lines"]],
                value=[], multi=True, placeholder="All demo business lines",
            )]),
            html.Div(className="card filter", children=[html.Label("H3 resolution"), dcc.Dropdown(
                id="resolution", options=[{"label": f"HEX{value}", "value": value} for value in (7, 8, 9)],
                value=8, clearable=False,
            )]),
        ]),
        html.Section(id="kpis", className="kpis", children=_cards({})),
        html.Div(id="status", className="status", role="status"),
        dcc.Loading(type="circle", children=dcc.Tabs(value="geo", className="tabs", children=[
            dcc.Tab(label="Geo Overview", value="geo", children=[
                html.Section(className="geo-grid", children=[
                    html.Div(className="card", children=[
                        html.H2("H3 + Fictional Service Area Map"),
                        html.P("Colored cells summarize cost per order. Outlines show generated service areas. The neutral basemap avoids real operating geography.", className="help"),
                        dcc.Graph(id="map-chart", config=GRAPH_CONFIG),
                    ]),
                    html.Div(className="card", children=[
                        dcc.Graph(id="polygon-chart", config=GRAPH_CONFIG),
                        html.P("Bubble size represents synthetic order volume; color represents the fictional polygon class.", className="help"),
                    ]),
                ]),
            ]),
            dcc.Tab(label="Performance Deep Dive", value="performance", children=[
                html.Section(className="chart-grid", children=[
                    html.Div(className="card", children=dcc.Graph(id="distance-chart", config=GRAPH_CONFIG)),
                    html.Div(className="card", children=dcc.Graph(id="share-chart", config=GRAPH_CONFIG)),
                    html.Div(className="card chart-wide", children=dcc.Graph(id="timing-chart", config=GRAPH_CONFIG)),
                ]),
            ]),
        ])),
        html.Footer("Python · DuckDB · Parquet · H3 · Plotly Dash | Public demo with synthetic data", className="footer"),
    ])

    @app.callback(
        Output("kpis", "children"), Output("map-chart", "figure"),
        Output("distance-chart", "figure"), Output("share-chart", "figure"),
        Output("timing-chart", "figure"), Output("polygon-chart", "figure"),
        Output("status", "children"),
        Input("date-range", "start_date"), Input("date-range", "end_date"),
        Input("vendor-filter", "value"), Input("business-filter", "value"),
        Input("resolution", "value"),
    )
    def update_dashboard(date_from, date_to, vendors, business_lines, resolution):
        # A concurrent rebuild may switch current.json. Pin this response to one
        # immutable generation so its KPIs, maps, and charts remain consistent.
        snapshot = service.snapshot()
        filters = {"date_from": date_from, "date_to": date_to,
                   "vendor_id": vendors or [], "business_line": business_lines or []}
        values = snapshot.kpis(filters)
        distance = snapshot.distance(filters)
        polygons = snapshot.polygons(filters)
        cells = snapshot.hex_map(int(resolution), filters)
        current = snapshot.metadata()
        status = (f"Prepared dataset: {current['generation_id']} · "
                  f"{int(values.get('orders') or 0):,} synthetic orders in selection")
        return (_cards(values), h3_map(cells, polygons, int(resolution)), distance_chart(distance),
                share_chart(distance), timing_chart(distance), polygon_scatter(polygons), status)

    # A testable callback reference avoids reaching into Dash's private wrapper.
    app.cpo_update_dashboard = update_dashboard

    @app.server.get("/health")
    def health():
        try:
            snapshot = service.snapshot()
            current = snapshot.metadata()
            # Verify prepared data can actually be queried, not only that the
            # HTTP process and generation metadata are available.
            snapshot.kpis({})
            return jsonify(status="ready", generation_id=current["generation_id"], synthetic=bool(current["synthetic"]))
        except Exception as error:
            app.server.logger.warning("Demo data unavailable: %s", type(error).__name__)
            return jsonify(status="unavailable"), 503

    return app


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the synthetic CPO portfolio dashboard.")
    parser.add_argument("--data-dir", default="data", help="Pipeline output directory (default: data).")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address; default is local only.")
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--production", action="store_true", help="Use Waitress instead of the Dash development server.")
    args = parser.parse_args(argv)
    try:
        app = create_app(args.data_dir)
    except (FileNotFoundError, ValueError) as error:
        parser.exit(2, f"Unable to load prepared demo data: {error}\nRun: python -m cpo_demo.pipeline --rows 50000 --output {args.data_dir}\n")
    if args.production:
        from waitress import serve
        serve(app.server, host=args.host, port=args.port, threads=4)
    else:
        app.run_server(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
