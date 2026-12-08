"""Build and validate Parquet generations, then publish an atomic pointer."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import uuid

import duckdb

from .synthetic import DEFAULT_SEED, DEMO_START, DEMO_END, generate_orders
from .validation import validate_generation, validate_orders

BASE_DIMENSIONS = ["date", "vendor_id", "vendor_title", "business_line", "distance_bucket", "distance_bucket_order"]
AGGREGATE_EXPRESSIONS = [
    "COUNT(*) AS orders",
    "COALESCE(SUM(total_delivery_cost), 0.0) AS total_cost",
    "COUNT(total_delivery_cost) AS costed_orders",
    "SUM(delivery_minutes) AS sum_delivery_minutes",
    "COUNT(delivery_minutes) AS delivery_count",
    "SUM(trip_minutes) AS sum_trip_minutes",
    "COUNT(trip_minutes) AS trip_count",
    "SUM(ground_distance_m) AS sum_ground_distance_m",
    "COUNT(ground_distance_m) AS ground_distance_count",
    *[expression for i in range(1, 5) for expression in (
        f"SUM(t{i}_minutes) AS sum_t{i}_minutes", f"COUNT(t{i}_minutes) AS t{i}_count")],
]


def build_dataset(output: str | Path = "data", rows: int = 50_000, seed: int = DEFAULT_SEED) -> dict:
    """Build an independent generation; a failure leaves current.json untouched."""
    output = Path(output).resolve()
    generation_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:12]
    directory = output / "generations" / generation_id
    directory.mkdir(parents=True, exist_ok=False)
    pointer_temp = output / f".current-{generation_id}.tmp"
    try:
        orders, polygons = generate_orders(rows, seed)
        validate_orders(orders)
        orders.to_parquet(directory / "fact_orders.parquet", index=False, compression="zstd")
        polygons.to_parquet(directory / "dim_polygons.parquet", index=False, compression="zstd")
        definitions = {"agg_distance.parquet": [],
                       "agg_hex7.parquet": ["hex7"], "agg_hex8.parquet": ["hex8"], "agg_hex9.parquet": ["hex9"],
                       "agg_polygons.parquet": ["polygon_id", "polygon_class"]}
        with duckdb.connect(":memory:") as connection:
            for name, extra_dimensions in definitions.items():
                dimensions = BASE_DIMENSIONS + extra_dimensions
                columns = ", ".join(f'"{column}"' for column in dimensions)
                query = f"SELECT {columns}, {', '.join(AGGREGATE_EXPRESSIONS)} FROM read_parquet(?) GROUP BY {columns}"
                frame = connection.execute(query, [str(directory / "fact_orders.parquet")]).df()
                frame.to_parquet(directory / name, index=False, compression="zstd")
        validation = validate_generation(directory)
        metadata = {
            "generation_id": generation_id, "synthetic": True,
            "cost_units": "arbitrary demo units", "seed": seed,
            "min_date": DEMO_START, "max_date": DEMO_END,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "vendors": orders[["vendor_id", "vendor_title"]].drop_duplicates().sort_values("vendor_id").to_dict("records"),
            "business_lines": sorted(orders["business_line"].unique().tolist()),
            **validation,
        }
        (directory / "manifest.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        pointer = {"generation_id": generation_id, "synthetic": True}
        with pointer_temp.open("w", encoding="utf-8") as handle:
            json.dump(pointer, handle)
            handle.flush()
            os.fsync(handle.fileno())
        # Readers see either the previous valid generation or this complete one.
        os.replace(pointer_temp, output / "current.json")
        return metadata
    except Exception:
        pointer_temp.unlink(missing_ok=True)
        shutil.rmtree(directory, ignore_errors=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description="Build entirely fictional CPO data and prepared Parquet aggregates.")
    parser.add_argument("--rows", type=int, default=50_000)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output", type=Path, default=Path("data"))
    args = parser.parse_args()
    result = build_dataset(args.output, args.rows, args.seed)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
