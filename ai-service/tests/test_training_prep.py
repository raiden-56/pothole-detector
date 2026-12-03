"""Dataset preprocessing tests (no ultralytics needed)."""
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "training"))

from classes import CLASSES  # noqa: E402
from prepare_rdd2022 import split_for, voc_to_yolo  # noqa: E402

XML = """<annotation><size><width>600</width><height>600</height><depth>3</depth></size>
<object><name>D40</name><bndbox><xmin>100</xmin><ymin>200</ymin><xmax>300</xmax><ymax>260</ymax></bndbox></object>
<object><name>D00</name><bndbox><xmin>10</xmin><ymin>10</ymin><xmax>40</xmax><ymax>590</ymax></bndbox></object>
<object><name>D44</name><bndbox><xmin>1</xmin><ymin>1</ymin><xmax>50</xmax><ymax>50</ymax></bndbox></object>
</annotation>"""


def test_voc_to_yolo_maps_and_drops(tmp_path):
    xml = tmp_path / "a.xml"
    xml.write_text(XML)
    lines, used, dropped = voc_to_yolo(xml, keep_empty=False)
    assert len(lines) == 2
    cls, cx, cy, w, h = lines[0].split()
    assert CLASSES[int(cls)] == "pothole"
    assert abs(float(cx) - 200 / 600) < 1e-6 and abs(float(w) - 200 / 600) < 1e-6
    assert used["longitudinal_crack"] == 1 and dropped["D44"] == 1


def test_split_is_stable_and_roughly_proportional():
    names = [f"India/img_{i}.jpg" for i in range(5000)]
    splits = [split_for(n, 0.1, 0.1) for n in names]
    assert splits == [split_for(n, 0.1, 0.1) for n in names]
    share_test = splits.count("test") / len(splits)
    assert 0.08 < share_test < 0.12


def test_prepare_script_end_to_end(tmp_path):
    rdd = tmp_path / "RDD2022" / "India" / "train"
    (rdd / "annotations" / "xmls").mkdir(parents=True)
    (rdd / "images").mkdir(parents=True)
    for i in range(20):
        (rdd / "annotations" / "xmls" / f"India_{i:04d}.xml").write_text(XML)
        cv2.imwrite(str(rdd / "images" / f"India_{i:04d}.jpg"), np.zeros((600, 600, 3), np.uint8))
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(ROOT / "training" / "prepare_rdd2022.py"), "--rdd-root",
                        str(tmp_path / "RDD2022"), "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    total = sum(len(list((out / s / "images").glob("*.jpg"))) for s in ("train", "val", "test")
                if (out / s).exists())
    assert total == 20
    yaml = (out / "data.yaml").read_text()
    assert "0: pothole" in yaml and "test: test/images" in yaml
    assert "surface_deterioration" in r.stdout  # warns about classes without examples
