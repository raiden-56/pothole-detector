"""Convert RDD2022 (Pascal VOC XML) into a YOLO dataset with a deterministic train/val/test split.

Download RDD2022 yourself from the official release (see docs/TRAINING.md), unzip it, then:

    python training/prepare_rdd2022.py --rdd-root /data/RDD2022 --out datasets/smartroad \
        --countries India Japan Czech --val 0.1 --test 0.1

Only the official `train` folders carry labels, so val/test are carved out of them by a stable
hash of the file name (re-running never moves an image between splits). The test split is the
held-out set used for model evaluation — never train on it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from classes import CLASSES, RDD2022_MAP  # noqa: E402


def split_for(name: str, val: float, test: float) -> str:
    h = int(hashlib.sha1(name.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "test" if h < test else "val" if h < test + val else "train"


def voc_to_yolo(xml_path: Path, keep_empty: bool) -> tuple[list[str], Counter, Counter] | None:
    root = ET.parse(xml_path).getroot()
    size = root.find("size")
    w, h = float(size.findtext("width")), float(size.findtext("height"))
    if w <= 0 or h <= 0:
        return None
    lines, used, dropped = [], Counter(), Counter()
    for obj in root.iter("object"):
        raw = (obj.findtext("name") or "").strip()
        target = RDD2022_MAP.get(raw)
        if target is None:
            dropped[raw] += 1
            continue
        bb = obj.find("bndbox")
        x1, y1, x2, y2 = (float(bb.findtext(k)) for k in ("xmin", "ymin", "xmax", "ymax"))
        x1, x2 = max(0.0, min(x1, x2)), min(w, max(x1, x2))
        y1, y2 = max(0.0, min(y1, y2)), min(h, max(y1, y2))
        if x2 - x1 < 2 or y2 - y1 < 2:
            continue
        cls = CLASSES.index(target)
        lines.append(f"{cls} {(x1 + x2) / 2 / w:.6f} {(y1 + y2) / 2 / h:.6f} {(x2 - x1) / w:.6f} {(y2 - y1) / h:.6f}")
        used[target] += 1
    if not lines and not keep_empty:
        return None
    return lines, used, dropped


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rdd-root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--countries", nargs="*", default=None, help="subset, e.g. India Japan (default: all)")
    p.add_argument("--val", type=float, default=0.1)
    p.add_argument("--test", type=float, default=0.1)
    p.add_argument("--keep-empty", action="store_true", help="keep images with no mapped damage (background)")
    p.add_argument("--max-background-ratio", type=float, default=0.1,
                   help="cap background images to this share of the dataset")
    args = p.parse_args()

    countries = args.countries or [d.name for d in args.rdd_root.iterdir() if d.is_dir()]
    stats = {"images": Counter(), "instances": Counter(), "dropped_labels": Counter(), "countries": {}}
    positives = backgrounds = 0
    for country in countries:
        ann_dir = args.rdd_root / country / "train" / "annotations" / "xmls"
        img_dir = args.rdd_root / country / "train" / "images"
        if not ann_dir.exists():
            print(f"[skip] {country}: {ann_dir} not found")
            continue
        n = 0
        for xml_path in sorted(ann_dir.glob("*.xml")):
            img = img_dir / (xml_path.stem + ".jpg")
            if not img.exists():
                continue
            res = voc_to_yolo(xml_path, args.keep_empty)
            if res is None:
                continue
            lines, used, dropped = res
            if not lines:  # background image: cap at max_background_ratio of positive images
                if backgrounds >= args.max_background_ratio * max(positives, 1):
                    continue
                backgrounds += 1
            else:
                positives += 1
            split = split_for(f"{country}/{img.name}", args.val, args.test)
            stem = f"{country}_{img.stem}"
            (args.out / split / "images").mkdir(parents=True, exist_ok=True)
            (args.out / split / "labels").mkdir(parents=True, exist_ok=True)
            shutil.copy2(img, args.out / split / "images" / f"{stem}.jpg")
            (args.out / split / "labels" / f"{stem}.txt").write_text("\n".join(lines) + ("\n" if lines else ""))
            stats["images"][split] += 1
            stats["instances"].update(used)
            stats["dropped_labels"].update(dropped)
            n += 1
        stats["countries"][country] = n
        print(f"[ok] {country}: {n} images")

    data_yaml = args.out / "data.yaml"
    data_yaml.write_text(
        f"path: {args.out.resolve().as_posix()}\ntrain: train/images\nval: val/images\ntest: test/images\n"
        "names:\n" + "".join(f"  {i}: {c}\n" for i, c in enumerate(CLASSES)))
    (args.out / "prepare_stats.json").write_text(json.dumps(stats, indent=2, default=dict))
    print(json.dumps(stats, indent=2, default=dict))
    missing = [c for c in CLASSES if stats["instances"][c] == 0]
    if missing:
        print(f"\nNOTE: no training examples for {missing}. Annotate your own images (annotation/README.md) and "
              "merge them with training/merge_datasets.py, or the model will never predict these classes.")
    print(f"\nWrote {data_yaml}")


if __name__ == "__main__":
    main()
