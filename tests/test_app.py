"""Exercise the full prepared-data -> callback -> JSON rendering path."""
import pytest

from cpo_demo.app import create_app
from cpo_demo.pipeline import build_dataset


@pytest.fixture()
def demo_app(tmp_path):
    data_dir = tmp_path / "demo-data"
    build_dataset(data_dir, rows=800, seed=7)
    return create_app(data_dir), data_dir


def test_dash_filter_callback_serializes_synthetic_figures(demo_app):
    app, _ = demo_app
    client = app.server.test_client()
    assert client.get("/").status_code == 200
    assert client.get("/_dash-layout").status_code == 200
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json["synthetic"] is True
    assert health.json["generation_id"]

    output_key = next(iter(app.callback_map))
    output_names = [
        ("kpis", "children"), ("map-chart", "figure"),
        ("distance-chart", "figure"), ("share-chart", "figure"),
        ("timing-chart", "figure"), ("polygon-chart", "figure"),
        ("status", "children"),
    ]
    response = client.post("/_dash-update-component", json={
        "output": output_key,
        "outputs": [{"id": component, "property": prop} for component, prop in output_names],
        "inputs": [
            {"id": "date-range", "property": "start_date", "value": "2026-01-03"},
            {"id": "date-range", "property": "end_date", "value": "2026-01-08"},
            {"id": "vendor-filter", "property": "value", "value": []},
            {"id": "business-filter", "property": "value", "value": ["Demo Standard"]},
            {"id": "resolution", "property": "value", "value": 9},
        ],
        "state": [], "changedPropIds": ["business-filter.value"],
    })
    assert response.status_code == 200, response.data.decode()
    output = response.json["response"]
    assert len(output["kpis"]["children"]) == 6
    assert output["map-chart"]["figure"]["layout"]["map"]["style"] == "white-bg"
    assert output["map-chart"]["figure"]["data"][0]["type"] == "choroplethmap"
    assert len(output["timing-chart"]["figure"]["data"]) == 4
    assert output["distance-chart"]["figure"]["data"][0]["name"] == "Demo Standard"


def test_no_matching_orders_and_missing_generation_fail_gracefully(demo_app):
    app, data_dir = demo_app
    result = app.cpo_update_dashboard("2026-01-01", "2026-01-14", ["not-a-demo-vendor"], [], 8)
    assert "0 synthetic orders" in result[-1]
    assert not result[1].data
    (data_dir / "current.json").unlink()
    health = app.server.test_client().get("/health")
    assert health.status_code == 503
    assert health.json == {"status": "unavailable"}
