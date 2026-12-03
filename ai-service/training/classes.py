"""Single source of truth for model class ids. Keep in sync with backend DEFAULT_CATEGORIES codes —
the backend maps model class names to categories by code / alias, so names matter, ids don't."""

CLASSES = [
    "pothole",               # 0  RDD2022 D40
    "longitudinal_crack",    # 1  RDD2022 D00
    "transverse_crack",      # 2  RDD2022 D10
    "alligator_crack",       # 3  RDD2022 D20
    "surface_deterioration", # 4  not in RDD2022 → needs own annotations
    "damaged_patch",         # 5  not in RDD2022 → needs own annotations
]

RDD2022_MAP = {
    "D00": "longitudinal_crack",
    "D10": "transverse_crack",
    "D20": "alligator_crack",
    "D40": "pothole",
    # Deliberately NOT mapped: D43/D44 (faded markings), D50 (manhole), "Repair" (a repair is not damage),
    # "Block crack" etc. Map them only with a documented decision.
}
