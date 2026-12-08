"""Plot the public demo's prepared analytical data.

Every frame passed to these functions is synthetic. Costs are arbitrary demo
units and must not be interpreted as a company currency or operating result.
"""
from __future__ import annotations

import json
import math

import h3
import numpy as np
import pandas as pd
import plotly.graph_objects as go


PLOT_COLORS = ["#636efa", "#ef553b", "#00cc96", "#ab63fa", "#ffa15a"]


def _ratio(numerator, denominator):
    numerator = pd.to_numeric(numerator, errors="coerce")
    denominator = pd.to_numeric(denominator, errors="coerce")
    return numerator.div(denominator.where(denominator > 0))


def empty_figure(title: str, message: str = "No data for these filters.") -> go.Figure:
    figure = go.Figure()
    figure.add_annotation(text=message, x=.5, y=.5, xref="paper", yref="paper", showarrow=False)
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False)
    return _style(figure, title)


def _style(figure: go.Figure, title: str, *, height: int = 430) -> go.Figure:
    figure.update_layout(
        title=dict(text=title, x=.025, xanchor="left", font=dict(size=17)),
        template="plotly", height=height,
        font=dict(family="Arial, sans-serif", size=12, color="#2a3f5f"),
        paper_bgcolor="#ffffff", plot_bgcolor="#e5ecf6",
        margin=dict(l=65, r=32, t=74, b=100),
        colorway=PLOT_COLORS,
        legend=dict(orientation="h", x=0, y=1.10, yanchor="bottom"),
        hovermode="x unified",
        meta={"data_status": "synthetic", "cost_units": "arbitrary demo units"},
    )
    figure.update_xaxes(automargin=True, title_standoff=14)
    figure.update_yaxes(automargin=True, title_standoff=12)
    return figure


def distance_chart(frame: pd.DataFrame) -> go.Figure:
    title = "Cost / Order by Ground Distance"
    if frame.empty:
        return empty_figure(title)
    frame = frame.sort_values(["distance_bucket_order", "business_line"])
    figure = go.Figure()
    for business_line, subset in frame.groupby("business_line", sort=True):
        figure.add_scatter(
            x=subset["distance_bucket"], y=subset["cpo"],
            mode="lines+markers", name=str(business_line),
            hovertemplate="%{x}<br>CPO: %{y:.2f} demo units<extra>%{fullData.name}</extra>",
        )
    _style(figure, title)
    figure.update_xaxes(title_text="Ground distance bucket (m)", tickangle=-35, type="category")
    figure.update_yaxes(title_text="Cost / Order (demo units)")
    return figure


def share_chart(frame: pd.DataFrame) -> go.Figure:
    title = "Order Share vs Cost Share by Ground Distance"
    if frame.empty:
        return empty_figure(title)
    grouped = frame.groupby(["distance_bucket_order", "distance_bucket"], as_index=False)[["orders", "total_cost"]].sum()
    grouped = grouped.sort_values("distance_bucket_order")
    order_total = float(grouped["orders"].sum())
    cost_total = float(grouped["total_cost"].sum())
    order_share = grouped["orders"] / order_total * 100 if order_total > 0 else pd.Series(np.nan, index=grouped.index)
    cost_share = grouped["total_cost"] / cost_total * 100 if cost_total > 0 else pd.Series(np.nan, index=grouped.index)
    figure = go.Figure()
    figure.add_bar(x=grouped["distance_bucket"], y=order_share, name="Order share %")
    figure.add_bar(x=grouped["distance_bucket"], y=cost_share, name="Cost share %")
    _style(figure, title)
    figure.update_layout(barmode="group")
    figure.update_xaxes(title_text="Ground distance bucket (m)", tickangle=-35, type="category")
    figure.update_yaxes(title_text="Share %")
    return figure


def timing_chart(frame: pd.DataFrame) -> go.Figure:
    title = "T1 / T2 / T3 / T4 by Ground Distance"
    if frame.empty:
        return empty_figure(title)
    columns = [column for i in range(1, 5) for column in (f"sum_t{i}_minutes", f"t{i}_count")]
    grouped = frame.groupby(["distance_bucket_order", "distance_bucket"], as_index=False)[columns].sum()
    grouped = grouped.sort_values("distance_bucket_order")
    figure = go.Figure()
    for i in range(1, 5):
        figure.add_scatter(
            x=grouped["distance_bucket"],
            y=_ratio(grouped[f"sum_t{i}_minutes"], grouped[f"t{i}_count"]),
            name=f"T{i}", mode="lines+markers",
        )
    _style(figure, title)
    figure.update_xaxes(title_text="Ground distance bucket (m)", tickangle=-35, type="category")
    figure.update_yaxes(title_text="Minutes")
    return figure


def polygon_scatter(frame: pd.DataFrame) -> go.Figure:
    title = "Polygon Efficiency — CPO vs Delivery Time"
    if frame.empty:
        return empty_figure(title)
    data = frame.loc[(frame["orders"] > 0) & frame["cpo"].notna() & frame["delivery_minutes"].notna()].copy()
    if data.empty:
        return empty_figure(title, "No polygons have both cost and timing data.")
    sizes = 12 + np.sqrt(data["orders"] / max(float(data["orders"].max()), 1)) * 30
    figure = go.Figure(go.Scatter(
        x=data["cpo"], y=data["delivery_minutes"], mode="markers",
        customdata=data[["vendor_title", "polygon_id", "orders"]].to_numpy(),
        marker=dict(
            size=sizes, color=data["polygon_class"], colorscale="Viridis", opacity=.75,
            line=dict(width=.7, color="white"), showscale=True,
            colorbar=dict(title="Class", thickness=14),
        ),
        hovertemplate=("%{customdata[0]}<br>Polygon %{customdata[1]}"
                       "<br>Orders: %{customdata[2]:,.0f}<br>CPO: %{x:.2f} demo units"
                       "<br>Delivery: %{y:.1f} min<extra></extra>"),
    ))
    _style(figure, title)
    figure.update_layout(hovermode="closest", margin=dict(l=65, r=72, t=74, b=70))
    figure.update_xaxes(title_text="Cost / Order (demo units)")
    figure.update_yaxes(title_text="Delivery time (min)")
    return figure


def _geometry_rings(geometry):
    if isinstance(geometry, str):
        geometry = json.loads(geometry)
    if geometry.get("type") == "Feature":
        geometry = geometry["geometry"]
    kind, coordinates = geometry.get("type"), geometry.get("coordinates", [])
    if kind == "Polygon":
        yield from coordinates
    elif kind == "MultiPolygon":
        for polygon in coordinates:
            yield from polygon


def h3_map(frame: pd.DataFrame, polygons: pd.DataFrame, resolution: int) -> go.Figure:
    title = f"HEX{resolution} — Cost / Order (demo units)"
    if frame.empty:
        return empty_figure(title, "No spatial records for these filters.")
    frame = frame.loc[frame["hex_id"].notna() & frame["cpo"].notna()].copy()
    if frame.empty:
        return empty_figure(title, "No mapped cells have available cost data.")
    features, centers = [], []
    for cell in frame["hex_id"].astype(str):
        boundary = h3.cell_to_boundary(cell)
        ring = [[lon, lat] for lat, lon in boundary]
        ring.append(ring[0])
        features.append({"type": "Feature", "id": cell, "properties": {},
                         "geometry": {"type": "Polygon", "coordinates": [ring]}})
        centers.append(h3.cell_to_latlng(cell))
    center_array = np.array(centers)
    center = dict(lat=float(center_array[:, 0].mean()), lon=float(center_array[:, 1].mean()))
    span = max(float(np.ptp(center_array[:, 0])), float(np.ptp(center_array[:, 1])), .01)
    zoom = max(3, min(13, math.log2(360 / span) - 1.65))
    figure = go.Figure(go.Choroplethmap(
        geojson={"type": "FeatureCollection", "features": features},
        locations=frame["hex_id"], featureidkey="id", z=frame["cpo"],
        colorscale="RdYlGn_r", marker_opacity=.8, marker_line_width=.45,
        customdata=frame[["orders", "delivery_minutes"]].to_numpy(),
        colorbar=dict(title="Demo CPO", thickness=14),
        hovertemplate=("H3: %{location}<br>CPO: %{z:.2f} demo units"
                       "<br>Orders: %{customdata[0]:,.0f}<br>Delivery: %{customdata[1]:.1f} min<extra></extra>"),
        name="Synthetic H3 cells",
    ))
    for index, row in enumerate(polygons.itertuples(index=False)):
        for ring in _geometry_rings(row.geojson):
            figure.add_trace(go.Scattermap(
                lon=[point[0] for point in ring], lat=[point[1] for point in ring],
                mode="lines", line=dict(color=PLOT_COLORS[index % len(PLOT_COLORS)], width=2.2),
                hoverinfo="skip", showlegend=False,
                name=f"{row.vendor_title} / Class {row.polygon_class}",
            ))
    _style(figure, title, height=610)
    figure.update_layout(
        map=dict(style="white-bg", center=center, zoom=zoom),
        margin=dict(l=12, r=55, t=52, b=12),
        hovermode="closest", showlegend=False,
    )
    return figure
