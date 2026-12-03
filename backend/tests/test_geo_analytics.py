from app.services.geo import bbox_for_radius, haversine_m
from tests.conftest import API, submit, verify_report


def test_haversine_known_distance():
    # Bengaluru MG Road → Koramangala ≈ 5 km
    d = haversine_m(12.9756, 77.6067, 12.9352, 77.6245)
    assert 4_500 < d < 5_200
    lat_min, lat_max, lon_min, lon_max = bbox_for_radius(12.97, 77.59, 1000)
    assert lat_min < 12.97 < lat_max and lon_min < 77.59 < lon_max


def test_nearby_returns_sorted_by_distance(client, citizen, citizen2):
    near = submit(client, citizen, lat=12.9720, lon=77.5950)
    farther = submit(client, citizen2, lat=12.9760, lon=77.5990)
    submit(client, citizen2, lat=13.10, lon=77.70)  # ~20 km away
    fc = client.get(f"{API}/map/nearby", headers=citizen, params={"lat": 12.9716, "lon": 77.5946,
                                                                  "radius_m": 1500}).json()
    ids = [f["properties"]["id"] for f in fc["features"]]
    assert ids == [near["id"], farther["id"]]
    assert fc["features"][0]["properties"]["distance_m"] < fc["features"][1]["properties"]["distance_m"]


def test_map_geojson_and_heatmap(client, citizen, admin_a):
    submit(client, citizen)
    fc = client.get(f"{API}/map/reports", headers=admin_a).json()
    assert fc["type"] == "FeatureCollection" and len(fc["features"]) == 1
    props = fc["features"][0]["properties"]
    assert props["severity"] and "pothole" in props["categories"]
    filtered = client.get(f"{API}/map/reports", headers=admin_a, params={"category": "alligator_crack"}).json()
    assert filtered["features"] == []
    heat = client.get(f"{API}/map/heatmap", headers=admin_a).json()
    assert len(heat["points"]) == 1 and len(heat["points"][0]) == 3
    roads = client.get(f"{API}/map/roads", headers=admin_a).json()
    from app.core.config import settings
    assert roads["postgis"] is (not settings.is_sqlite) and roads["roads"] == []


def test_analytics_overview_and_predictive(client, citizen, admin_a, superadmin):
    rep = submit(client, citizen)
    submit(client, citizen, lat=12.9717, lon=77.5947)
    verify_report(client, admin_a, rep["id"])
    ov = client.get(f"{API}/analytics/overview", headers=admin_a).json()
    assert ov["totals"]["reports"] == 2
    assert ov["by_status"]["verified"] == 1
    assert {c["code"] for c in ov["by_category"]} >= {"pothole"}
    assert sum(p["reported"] for p in ov["timeseries"]) == 2
    pred = client.get(f"{API}/analytics/predictive", headers=admin_a).json()
    assert pred["method"] == "heuristic"
    assert pred["data_sufficiency"]["trend_available"] is False
    assert pred["hotspots"][0]["reports"] == 2
    assert pred["hotspots"][0]["trend_per_month"] is None
    system = client.get(f"{API}/analytics/system", headers=superadmin).json()
    assert system["counts"]["users"] >= 4 and system["departments"]
    mine = client.get(f"{API}/analytics/me", headers=citizen).json()
    assert mine["total"] == 2
