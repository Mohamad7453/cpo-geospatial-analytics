"""Read prepared local Parquet with parameterized DuckDB filters."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import re

import duckdb
import numpy as np
import pandas as pd

ADDITIVE_COLUMNS = [
    "orders", "total_cost", "costed_orders", "sum_delivery_minutes", "delivery_count",
    "sum_trip_minutes", "trip_count", "sum_ground_distance_m", "ground_distance_count",
    *[name for i in range(1, 5) for name in (f"sum_t{i}_minutes", f"t{i}_count")],
]


def add_metrics(frame: pd.DataFrame) -> pd.DataFrame:
    """Calculate ratios after summing additive measures; unknown costs stay unknown."""
    frame = frame.copy()
    pairs = {"cpo": ("total_cost", "costed_orders"),
             "delivery_minutes": ("sum_delivery_minutes", "delivery_count"),
             "trip_minutes": ("sum_trip_minutes", "trip_count"),
             "ground_distance_m": ("sum_ground_distance_m", "ground_distance_count"),
             **{f"t{i}_minutes": (f"sum_t{i}_minutes", f"t{i}_count") for i in range(1, 5)}}
    for name, (numerator, denominator) in pairs.items():
        frame[name] = pd.to_numeric(frame[numerator], errors="coerce") / pd.to_numeric(frame[denominator], errors="coerce").replace(0, np.nan)
    frame["cost_availability_pct"] = frame["costed_orders"] / frame["orders"].replace(0, np.nan) * 100.0
    return frame


def _where(filters: dict | None) -> tuple[str, list]:
    filters = filters or {}
    allowed = {"date_from", "date_to", "vendor_id", "business_line"}
    if set(filters) - allowed:
        raise ValueError(f"Unsupported filter fields: {sorted(set(filters) - allowed)}")
    clauses, parameters = [], []
    dates = {}
    for field, operator in (("date_from", ">="), ("date_to", "<=")):
        value = filters.get(field)
        if value:
            parsed = date.fromisoformat(str(value)[:10])
            dates[field] = parsed
            clauses.append(f'CAST("date" AS DATE) {operator} ?')
            parameters.append(parsed)
    if dates.get("date_from", date.min) > dates.get("date_to", date.max):
        raise ValueError("The start date must not be later than the end date.")
    for field in ("vendor_id", "business_line"):
        values = filters.get(field)
        if values:
            if isinstance(values, str):
                values = [values]
            values = list(dict.fromkeys(str(value) for value in values))
            clauses.append(f'"{field}" IN ({", ".join("?" for _ in values)})')
            parameters.extend(values)
    return (" WHERE " + " AND ".join(clauses) if clauses else ""), parameters


class QueryService:
    """Read published generations, with an optional snapshot for a whole request.

    A normal service checks the pointer for each method call. Use ``snapshot()``
    once per dashboard callback to keep all its queries and metadata on the
    same immutable generation, even if a refresh publishes during that callback.
    No request queries an operational database.
    """

    def __init__(self, data_dir: str | Path = "data"):
        self.data_dir = Path(data_dir).resolve()
        self._pinned_generation: Path | None = None

    def snapshot(self) -> QueryService:
        """Capture the published generation once; the next request can use a new one."""
        reader = QueryService(self.data_dir)
        reader._pinned_generation = self._generation()
        return reader

    def _generation(self) -> Path:
        if self._pinned_generation is not None:
            return self._pinned_generation
        pointer_path = self.data_dir / "current.json"
        if not pointer_path.is_file():
            raise FileNotFoundError("Demo data are missing. Run: python -m cpo_demo.pipeline --output data")
        pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
        generation_id = pointer.get("generation_id", "")
        if not pointer.get("synthetic") or not re.fullmatch(r"\d{8}T\d{6}Z-[0-9a-f]{12}", generation_id):
            raise ValueError("Invalid synthetic generation pointer.")
        return self.data_dir / "generations" / generation_id

    def metadata(self) -> dict:
        return json.loads((self._generation() / "manifest.json").read_text(encoding="utf-8"))

    def _query(self, filename: str, dimensions: list[str], filters: dict | None, directory: Path | None = None) -> pd.DataFrame:
        directory = directory or self._generation()
        where, parameters = _where(filters)
        grouped = ", ".join(f'"{column}"' for column in dimensions)
        metrics = ", ".join(f'COALESCE(SUM("{column}"), 0) AS "{column}"' for column in ADDITIVE_COLUMNS)
        query = f"SELECT {grouped + ', ' if grouped else ''}{metrics} FROM read_parquet(?) {where}"
        if grouped:
            query += f" GROUP BY {grouped} ORDER BY {grouped}"
        with duckdb.connect(":memory:") as connection:
            frame = connection.execute(query, [str(directory / filename), *parameters]).df()
        return add_metrics(frame)

    def kpis(self, filters: dict | None = None) -> dict:
        directory = self._generation()
        result = self._query("agg_distance.parquet", [], filters, directory).iloc[0].to_dict()
        where, parameters = _where(filters)
        with duckdb.connect(":memory:") as connection:
            result["vendors"] = connection.execute(
                f"SELECT COUNT(DISTINCT vendor_id) FROM read_parquet(?) {where}",
                [str(directory / "agg_distance.parquet"), *parameters],
            ).fetchone()[0]
        return result

    def distance(self, filters: dict | None = None) -> pd.DataFrame:
        return self._query("agg_distance.parquet", ["distance_bucket_order", "distance_bucket", "business_line"], filters)

    def hex_map(self, resolution: int, filters: dict | None = None) -> pd.DataFrame:
        if resolution not in (7, 8, 9):
            raise ValueError("H3 resolution must be 7, 8, or 9.")
        return self._query(f"agg_hex{resolution}.parquet", [f"hex{resolution}"], filters).rename(columns={f"hex{resolution}": "hex_id"})

    def polygons(self, filters: dict | None = None) -> pd.DataFrame:
        directory = self._generation()
        metrics = self._query("agg_polygons.parquet", ["polygon_id", "vendor_id", "vendor_title", "polygon_class"], filters, directory)
        with duckdb.connect(":memory:") as connection:
            geometry = connection.execute("SELECT polygon_id, geojson FROM read_parquet(?)", [str(directory / "dim_polygons.parquet")]).df()
        return metrics.merge(geometry, how="left", on="polygon_id", validate="one_to_one")
