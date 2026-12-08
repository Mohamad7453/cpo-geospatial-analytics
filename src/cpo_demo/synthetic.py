"""Generate invented orders and service areas without production inputs.

Costs are arbitrary demonstration units. The coordinates near 0°, 0° only
provide valid H3 geometry; they do not represent a delivery business.
"""
from __future__ import annotations

import json

import h3
import numpy as np
import pandas as pd

DEMO_START = "2026-01-01"
DEMO_END = "2026-01-14"
DEFAULT_SEED = 20261207
DISTANCE_LABELS = [
    "0-250", "250-500", "500-750", "750-1000", "1000-1250",
    "1250-1500", "1500-1750", "1750-2000", "2000-2500",
    "2500-3000", "3000-4000", "4000-5000", "5000+",
]
DISTANCE_EDGES = [250, 500, 750, 1000, 1250, 1500, 1750, 2000, 2500, 3000, 4000, 5000]
VENDOR_CENTERS = [(-0.013, -0.015), (0.014, -0.010), (0.0, 0.008), (-0.014, 0.022), (0.019, 0.026)]


def generate_orders(rows: int = 50_000, seed: int = DEFAULT_SEED) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return reproducible orders and fictional polygon geometries."""
    if rows < 100:
        raise ValueError("Use at least 100 synthetic rows for a useful demonstration.")
    rng = np.random.default_rng(seed)
    vendors = rng.integers(0, len(VENDOR_CENTERS), rows)
    vendors[:len(VENDOR_CENTERS)] = np.arange(len(VENDOR_CENTERS))
    hex9 = np.empty(rows, dtype=object)
    classes = np.empty(rows, dtype=np.int16)
    ground = np.empty(rows, dtype=float)
    geometries = []

    for vendor_index, (lat, lon) in enumerate(VENDOR_CENTERS):
        center = h3.latlng_to_cell(lat, lon, 9)
        candidates = sorted(h3.grid_disk(center, 18))
        positions = np.flatnonzero(vendors == vendor_index)
        chosen = rng.choice(candidates, len(positions))
        hex9[positions] = chosen
        distances = np.array([h3.grid_distance(center, cell) for cell in chosen])
        classes[positions] = np.where(distances <= 6, 1, np.where(distances <= 12, 2, 3))
        coordinates = np.array([h3.cell_to_latlng(cell) for cell in chosen])
        direct_m = np.hypot((coordinates[:, 0] - lat) * 111_320,
                            (coordinates[:, 1] - lon) * 111_320 * np.cos(np.radians(lat)))
        ground[positions] = direct_m * rng.uniform(1.05, 1.65, len(positions)) + rng.uniform(20, 200, len(positions))
        previous: set[str] = set()
        for polygon_class, radius in enumerate((6, 12, 18), start=1):
            disk = set(h3.grid_disk(center, radius))
            band = disk - previous
            previous = disk
            geometry = h3.h3shape_to_geo(h3.cells_to_h3shape(band))
            letter = chr(ord("A") + vendor_index)
            geometries.append({
                "polygon_id": f"DEMO-{letter}-{polygon_class}",
                "vendor_id": f"DEMO-{letter}",
                "vendor_title": f"Demo Vendor {letter}",
                "polygon_class": polygon_class,
                "geojson": json.dumps(geometry, separators=(",", ":")),
            })

    letters = np.array([chr(ord("A") + int(i)) for i in vendors])
    express = rng.random(rows) < 0.35
    components = np.column_stack([
        rng.gamma(2.2, 1.5, rows),
        rng.gamma(2.0, 1.2, rows),
        rng.gamma(2.4, 1.0, rows),
        3.0 + ground / 600.0 + rng.gamma(2.0, 1.3, rows),
    ])
    trip = components.sum(axis=1)
    delivery = trip + rng.gamma(2.0, 2.0, rows) + np.where(express, 0.5, 2.0)
    costs = np.maximum(0.5, 4.0 + ground / 950.0 + np.where(express, 1.1, 0.0) + rng.normal(0, 0.9, rows))
    costs[rng.random(rows) < 0.04] = np.nan
    bucket_order = np.searchsorted(DISTANCE_EDGES, ground, side="right") + 1
    day_offsets = rng.integers(0, 14, rows)
    # Keep the published demo window stable even for small examples.
    day_offsets[0], day_offsets[1] = 0, 13
    orders = pd.DataFrame({
        "order_id": [f"DEMO-ORDER-{i + 1:08d}" for i in range(rows)],
        "date": pd.Timestamp(DEMO_START) + pd.to_timedelta(day_offsets, unit="D"),
        "vendor_id": [f"DEMO-{letter}" for letter in letters],
        "vendor_title": [f"Demo Vendor {letter}" for letter in letters],
        "business_line": np.where(express, "Demo Express", "Demo Standard"),
        "polygon_id": [f"DEMO-{letter}-{cls}" for letter, cls in zip(letters, classes)],
        "polygon_class": classes,
        "ground_distance_m": ground.round(2),
        "distance_bucket": [DISTANCE_LABELS[i - 1] for i in bucket_order],
        "distance_bucket_order": bucket_order.astype(np.int16),
        "total_delivery_cost": costs.round(4),
        "delivery_minutes": delivery.round(4),
        "trip_minutes": trip.round(4),
        "hex9": hex9,
    })
    for i in range(4):
        orders[f"t{i + 1}_minutes"] = components[:, i].round(4)
    for resolution in (7, 8):
        parents = {cell: h3.cell_to_parent(cell, resolution) for cell in set(hex9)}
        orders[f"hex{resolution}"] = orders["hex9"].map(parents)
    return orders, pd.DataFrame(geometries)
