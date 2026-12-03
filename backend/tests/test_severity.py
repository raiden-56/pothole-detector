from app.core.constants import DEFAULT_SEVERITY_CONFIG
from app.services.severity import DetectionInput, assess


def det(code="pothole", weight=1.0, conf=0.9, area=0.1, visual=None):
    return DetectionInput(code, code.title(), weight, conf, area, visual)


def test_no_detections_gives_no_level():
    res = assess([], DEFAULT_SEVERITY_CONFIG)
    assert res.level is None and res.score is None
    assert "manual review" in res.explanation["summary"]


def test_low_confidence_ignored():
    res = assess([det(conf=0.1)], DEFAULT_SEVERITY_CONFIG)
    assert res.level is None
    assert res.explanation["ignored_low_confidence"] == 1


def test_large_confident_pothole_is_critical():
    res = assess([det(area=0.2, conf=0.95, visual={"dark_ratio": 0.6, "edge_density": 0.4})],
                 DEFAULT_SEVERITY_CONFIG)
    assert res.level == "critical"
    assert res.explanation["factors"][0]["area_factor"] == 1.0


def test_small_crack_is_low():
    res = assess([det("longitudinal_crack", weight=0.55, conf=0.5, area=0.005)], DEFAULT_SEVERITY_CONFIG)
    assert res.level == "low"


def test_count_bonus_raises_score_and_is_capped():
    one = assess([det("transverse_crack", 0.55, 0.7, 0.05)], DEFAULT_SEVERITY_CONFIG)
    many = assess([det("transverse_crack", 0.55, 0.7, 0.05)] * 10, DEFAULT_SEVERITY_CONFIG)
    assert many.score > one.score
    assert many.explanation["count_bonus"] == DEFAULT_SEVERITY_CONFIG["count_bonus_cap"]


def test_config_overrides_are_respected():
    cfg = {**DEFAULT_SEVERITY_CONFIG, "category_weights": {"pothole": 0.1}}
    base = assess([det()], DEFAULT_SEVERITY_CONFIG)
    low = assess([det()], cfg)
    assert low.score < base.score
    cfg2 = {**DEFAULT_SEVERITY_CONFIG, "thresholds": {"critical": 99, "high": 98, "medium": 97}}
    assert assess([det()], cfg2).level == "low"


def test_explanation_is_human_readable():
    res = assess([det(), det("alligator_crack", 0.8, 0.6, 0.02)], DEFAULT_SEVERITY_CONFIG)
    text = res.explanation["summary"]
    assert "Pothole" in text and "count bonus" in text and res.level in text
