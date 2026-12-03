from app.services.duplicates import score_pair
from app.services.media import hamming_hex, phash_hex
from tests.conftest import API, jpeg_bytes, submit


def test_score_pair_weights_and_missing_signals():
    s_full, r = score_pair(5, 30, 2, {"pothole"}, {"pothole"}, {"distance": 0.45, "image": 0.35, "category": 0.2})
    assert s_full > 0.85 and r["shared_categories"] == ["pothole"]
    s_noimg, r2 = score_pair(5, 30, None, {"pothole"}, {"pothole"}, {})
    assert r2["image_similarity"] is None and 0 < s_noimg <= 1
    s_far, _ = score_pair(29, 30, 30, {"pothole"}, {"longitudinal_crack"}, {})
    assert s_far < 0.3


def test_phash_is_stable_and_discriminative():
    import io

    from PIL import Image
    a = Image.open(io.BytesIO(jpeg_bytes(seed_shape=1)))
    a2 = a.resize((800, 600))  # same scene, different resolution / re-encode
    b = Image.open(io.BytesIO(jpeg_bytes(color=(220, 220, 220), seed_shape=7)))
    assert hamming_hex(phash_hex(a), phash_hex(a2)) <= 8
    assert hamming_hex(phash_hex(a), phash_hex(b)) > 8


def test_duplicate_suggested_and_confirmed(client, citizen, citizen2, admin_a):
    img = jpeg_bytes(seed_shape=3)
    first = submit(client, citizen, images=[img])
    second = submit(client, citizen2, lat=12.97162, lon=77.59462, images=[img])  # ~3 m away, same photo
    far = submit(client, citizen2, lat=12.99, lon=77.62, images=[jpeg_bytes(seed_shape=9)])

    dups = client.get(f"{API}/reports/{second['id']}/duplicates", headers=admin_a).json()
    assert len(dups) == 1
    d = dups[0]
    assert d["duplicate_of_id"] == first["id"]
    assert d["distance_m"] < 10 and d["hash_distance"] == 0
    assert d["reasons"]["near_identical_image"] is True
    assert client.get(f"{API}/reports/{far['id']}/duplicates", headers=admin_a).json() == []
    assert client.get(f"{API}/reports/{first['id']}/duplicates", headers=admin_a).json() == []

    r = client.post(f"{API}/reports/{second['id']}/duplicates/{d['id']}", headers=admin_a,
                    json={"action": "confirm"})
    assert r.status_code == 200
    rep = client.get(f"{API}/reports/{second['id']}", headers=admin_a).json()
    assert rep["status"] == "rejected" and rep["duplicate_of_id"] == first["id"]
    again = client.post(f"{API}/reports/{second['id']}/duplicates/{d['id']}", headers=admin_a,
                        json={"action": "dismiss"})
    assert again.status_code == 400
