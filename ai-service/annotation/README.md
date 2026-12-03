# Annotation workflow

RDD2022 covers potholes and three crack types. **Surface deterioration** and **damaged patches**
have no RDD2022 labels, and Indian roads look different from Japanese ones — so own annotations matter.

## Sources of images

1. **SmartRoad itself (recommended loop)** — admins verify, relabel or reject AI detections and add
   manual boxes on the report page. *Super admin → AI models → Export verified annotations*
   downloads a YOLO zip of exactly those admin-verified boxes.
2. Your own dash-cam / phone captures (with permission).
3. Other datasets — **only after checking their licence** (record it in `datasets/<name>/SOURCES.md`).

## Labeling with Label Studio (open source, Apache-2.0)

```bash
pip install label-studio
label-studio start            # http://localhost:8080
```

1. Create a project, paste `label_studio_config.xml` into *Labeling Interface → Code*.
2. Import images. Optionally pre-annotate with the current model (ML backend) and only correct boxes.
3. Export → **YOLO** format, unzip.
4. Merge: `python training/merge_datasets.py --src export/ --src-names export/classes.txt --dst datasets/smartroad --prefix ls`

CVAT (MIT) works the same way: export "YOLO 1.1" and merge.

## Guidelines

| Class | Box it when… | Don't box |
|---|---|---|
| pothole | a bowl-shaped hole with visible depth / broken edge | water puddles without a hole, shadows |
| alligator_crack | interconnected cracks forming polygons | a single crack |
| longitudinal_crack | crack roughly parallel to traffic | lane markings, joints in concrete |
| transverse_crack | crack roughly across the lane | expansion joints |
| surface_deterioration | ravelling, loss of aggregate, rough worn surface | dirt, sand on an intact surface |
| damaged_patch | an earlier repair that is broken, raised or sunken | an intact, smooth repair |

* One box per defect; for long cracks box the visible extent.
* Two annotators on 10 % of images; measure agreement (IoU ≥ 0.5 and same class) before scaling up.
* Blur faces and number plates before sharing images outside your organisation.
