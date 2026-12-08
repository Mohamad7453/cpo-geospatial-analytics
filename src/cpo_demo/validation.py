"""Small validation gate before making a generated dataset visible."""
from __future__ import annotations

from pathlib import Path
import math

import duckdb
import h3
import pandas as pd

AGGREGATE_FILES = ["agg_distance.parquet", "agg_hex7.parquet", "agg_hex8.parquet", "agg_hex9.parquet", "agg_polygons.parquet"]


def validate_orders(orders: pd.DataFrame) -> None:
    if orders.empty:
        raise ValueError("The order dataset must not be empty.")
    if orders["order_id"].isna().any() or orders["order_id"].duplicated().any():
        raise ValueError("Order IDs must be present and unique.")
    if orders[["date", "vendor_id", "polygon_id", "hex9"]].isna().any().any():
        raise ValueError("Required analytical dimensions are missing.")
    cost = orders["total_delivery_cost"].dropna()
    if (cost < 0).any() or not all(math.isfinite(float(value)) for value in cost):
        raise ValueError("Known costs must be finite and nonnegative.")
    for row in orders[["hex7", "hex8", "hex9"]].drop_duplicates().itertuples(index=False):
        if not h3.is_valid_cell(row.hex9):
            raise ValueError("Invalid H3 source cell.")
        if row.hex7 != h3.cell_to_parent(row.hex9, 7) or row.hex8 != h3.cell_to_parent(row.hex9, 8):
            raise ValueError("H3 parent resolutions do not reconcile.")


def validate_generation(directory: Path) -> dict:
    """Reconcile fact totals against every aggregate before publication."""
    required = ["fact_orders.parquet", "dim_polygons.parquet", *AGGREGATE_FILES]
    for name in required:
        if not (directory / name).is_file():
            raise ValueError(f"Missing dataset: {name}")
    with duckdb.connect(":memory:") as connection:
        fact = connection.execute(
            "SELECT COUNT(*), COUNT(DISTINCT order_id), COUNT(total_delivery_cost), "
            "COALESCE(SUM(total_delivery_cost), 0) FROM read_parquet(?)",
            [str(directory / "fact_orders.parquet")],
        ).fetchone()
        if fact[0] == 0 or fact[0] != fact[1]:
            raise ValueError("Fact order IDs are not unique or the fact is empty.")
        output_counts = {}
        for name in AGGREGATE_FILES:
            result = connection.execute(
                "SELECT SUM(orders), SUM(costed_orders), SUM(total_cost), COUNT(*) FROM read_parquet(?)",
                [str(directory / name)],
            ).fetchone()
            if result[0] != fact[0] or result[1] != fact[2] or not math.isclose(result[2], fact[3], rel_tol=1e-10, abs_tol=1e-7):
                raise ValueError(f"Aggregate reconciliation failed: {name}")
            output_counts[name] = result[3]
        unmatched = connection.execute(
            "SELECT COUNT(*) FROM read_parquet(?) f LEFT JOIN read_parquet(?) p "
            "ON f.polygon_id=p.polygon_id WHERE p.polygon_id IS NULL",
            [str(directory / "fact_orders.parquet"), str(directory / "dim_polygons.parquet")],
        ).fetchone()[0]
        if unmatched:
            raise ValueError("Some orders have no fictional polygon metadata.")
    return {"orders": fact[0], "costed_orders": fact[2], "total_cost": fact[3],
            "aggregate_rows": output_counts, "validation_passed": True}
