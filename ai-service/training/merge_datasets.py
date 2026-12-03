"""Merge an extra YOLO-format dataset (e.g. Label Studio / CVAT export, or the SmartRoad
admin-verified export) into the prepared dataset, remapping class names to our class ids.

    python training/merge_datasets.py --src exports/smartroad-verified --src-names exports/smartroad-verified/data.yaml \
        --dst datasets/smartroad --prefix verified

Images are split with the same stable hash as prepare_rdd2022.py. Check the licence of every extra
dataset before merging (docs/LICENSES.md) and record it in datasets/<name>/SOURCES.md.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from classes import CLASSES  # noqa: E402
from prepare_rdd2022 import split_for  # noqa: E402

ALIASES = {"potholes": "pothole", "d40": "pothole", "d00": "longitudinal_crack", "d10": "transverse_crack",
           "d20": "alligator_crack", "patch": "damaged_patch", "ravelling": "surface_deterioration"}


def read_names(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    names: dict[int, str] = {}
    in_names = False
    for line in text.splitlines():
        if line.strip().startswith("names:"):
            in_names = True
            inline = line.split(":", 1)[1].strip()
            if inline.startswith("["):
                return [n.strip().strip("'\"") for n in inline.strip("[]").split(",")]
            continue
        if in_names:
            if not line.startswith((" ", "\t")):
                break
            k, v = line.strip().split(":", 1)
            names[int(k)] = v.strip().strip("'\"")
    return [names[i] for i in sorted(names)]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--src", required=True, type=Path, help="folder with images/ and labels/")
    p.add_argument("--src-names", required=True, type=Path, help="data.yaml or classes.txt of the source")
    p.add_argument("--dst", required=True, type=Path)
    p.add_argument("--prefix", required=True)
    p.add_argument("--val", type=float, default=0.1)
    p.add_argument("--test", type=float, default=0.1)
    args = p.parse_args()

    src_names = (read_names(args.src_names) if args.src_names.suffix in (".yaml", ".yml")
                 else [line.strip() for line in args.src_names.read_text().splitlines() if line.strip()])
    remap = {}
    for i, name in enumerate(src_names):
        target = ALIASES.get(name.lower(), name.lower())
        if target in CLASSES:
            remap[i] = CLASSES.index(target)
        else:
            print(f"[drop] source class '{name}' has no SmartRoad equivalent")
    counts = Counter()
    for img in sorted((args.src / "images").glob("*")):
        lbl = args.src / "labels" / f"{img.stem}.txt"
        lines = []
        if lbl.exists():
            for line in lbl.read_text().splitlines():
                parts = line.split()
                if parts and int(parts[0]) in remap:
                    lines.append(" ".join([str(remap[int(parts[0])]), *parts[1:5]]))
                    counts[CLASSES[remap[int(parts[0])]]] += 1
        if not lines:
            continue
        split = split_for(f"{args.prefix}/{img.name}", args.val, args.test)
        for sub in ("images", "labels"):
            (args.dst / split / sub).mkdir(parents=True, exist_ok=True)
        shutil.copy2(img, args.dst / split / "images" / f"{args.prefix}_{img.name}")
        (args.dst / split / "labels" / f"{args.prefix}_{img.stem}.txt").write_text("\n".join(lines) + "\n")
        counts["_images"] += 1
    print(dict(counts))


if __name__ == "__main__":
    main()
