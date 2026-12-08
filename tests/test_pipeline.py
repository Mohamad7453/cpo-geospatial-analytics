"""Protect metric semantics and the publish boundary used in the public demo."""
import json

import numpy as np
import pandas as pd
import pytest

from cpo_demo import pipeline
from cpo_demo.queries import QueryService, add_metrics, ADDITIVE_COLUMNS
from cpo_demo.synthetic import generate_orders
from cpo_demo.validation import validate_generation, validate_orders


def test_weighted_cpo_excludes_unknown_costs():
    # Group means are 10 and 30; the combined CPO is 28, not their mean20.
    first = {column: 0.0 for column in ADDITIVE_COLUMNS}
    second = first.copy()
    first.update(orders=2, costed_orders=1, total_cost=10)
    second.update(orders=9, costed_orders=9, total_cost=270)
    combined = pd.DataFrame([first, second])[ADDITIVE_COLUMNS].sum().to_frame().T
    result = add_metrics(combined).iloc[0]
    assert result.cpo == pytest.approx(28)
    assert result.cost_availability_pct == pytest.approx(1000 / 11)
    first.update(costed_orders=0, total_cost=0)
    assert np.isnan(add_metrics(pd.DataFrame([first])).iloc[0].cpo)


def test_synthetic_generation_is_reproducible_and_unique():
    first, first_geometry = generate_orders(300, seed=7)
    second, second_geometry = generate_orders(300, seed=7)
    pd.testing.assert_frame_equal(first, second)
    pd.testing.assert_frame_equal(first_geometry, second_geometry)
    validate_orders(first)
    assert len(first_geometry) == 15
    invalid = first.copy()
    invalid.loc[1, "order_id"] = invalid.loc[0, "order_id"]
    with pytest.raises(ValueError, match="unique"):
        validate_orders(invalid)


def test_queries_reconcile_and_parameterize_filters(tmp_path):
    manifest = pipeline.build_dataset(tmp_path, rows=1200, seed=3)
    service = QueryService(tmp_path)
    assert service.kpis()["orders"] == 1200
    assert sum(service.hex_map(8)["orders"]) == 1200
    assert sum(service.polygons()["orders"]) == 1200
    folder = tmp_path / "generations" / manifest["generation_id"]
    fact = pd.read_parquet(folder / "fact_orders.parquet")
    assert service.kpis()["cpo"] == pytest.approx(fact.total_delivery_cost.mean())
    filters = {"vendor_id": ["DEMO-A"], "date_from": "2026-01-04", "date_to": "2026-01-07"}
    selected = fact[(fact.vendor_id == "DEMO-A") & fact.date.between("2026-01-04", "2026-01-07")]
    assert service.kpis(filters)["orders"] == len(selected)
    assert service.kpis(filters)["cpo"] == pytest.approx(selected.total_delivery_cost.mean())
    assert service.kpis({"vendor_id": ["DEMO-A' OR 1=1 --"]})["orders"] == 0
    assert validate_generation(folder)["validation_passed"]
    with pytest.raises(ValueError):
        service.hex_map(11)


def test_failed_build_keeps_previous_generation(tmp_path, monkeypatch):
    first = pipeline.build_dataset(tmp_path, rows=300, seed=9)
    previous_pointer = (tmp_path / "current.json").read_bytes()
    def invalid_generator(rows, seed):
        fact, polygons = generate_orders(rows, seed)
        fact.loc[1, "order_id"] = fact.loc[0, "order_id"]
        return fact, polygons
    monkeypatch.setattr(pipeline, "generate_orders", invalid_generator)
    with pytest.raises(ValueError, match="unique"):
        pipeline.build_dataset(tmp_path, rows=300, seed=10)
    assert (tmp_path / "current.json").read_bytes() == previous_pointer
    assert QueryService(tmp_path).metadata()["generation_id"] == first["generation_id"]
    assert len(list((tmp_path / "generations").iterdir())) == 1


def test_reconciliation_blocks_corrupted_aggregate(tmp_path):
    manifest = pipeline.build_dataset(tmp_path, rows=300, seed=11)
    folder = tmp_path / "generations" / manifest["generation_id"]
    path = folder / "agg_hex8.parquet"
    aggregate = pd.read_parquet(path)
    aggregate.loc[0, "orders"] += 1
    aggregate.to_parquet(path, index=False)
    with pytest.raises(ValueError, match="reconciliation"):
        validate_generation(folder)


def test_snapshot_keeps_a_callback_on_one_generation(tmp_path):
    first = pipeline.build_dataset(tmp_path, rows=300, seed=12)
    service = QueryService(tmp_path)
    snapshot = service.snapshot()
    first_kpis = snapshot.kpis()

    # A refresh publishes between the callback's first and subsequent queries.
    second = pipeline.build_dataset(tmp_path, rows=600, seed=13)

    assert first_kpis["orders"] == 300
    assert snapshot.metadata()["generation_id"] == first["generation_id"]
    assert snapshot.distance()["orders"].sum() == 300
    assert snapshot.hex_map(8)["orders"].sum() == 300
    assert snapshot.polygons()["orders"].sum() == 300
    assert snapshot.kpis() == first_kpis

    # A fresh callback sees the newly published generation without a restart.
    next_snapshot = service.snapshot()
    assert next_snapshot.metadata()["generation_id"] == second["generation_id"]
    assert next_snapshot.kpis()["orders"] == 600
