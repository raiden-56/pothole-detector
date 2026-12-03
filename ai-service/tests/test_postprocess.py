import numpy as np

from app.postprocess import decode_yolo, iou_matrix, letterbox, nms, scale_boxes


def test_letterbox_geometry_and_inverse():
    img = np.zeros((480, 1280, 3), dtype=np.uint8)
    out, info = letterbox(img, 640)
    assert out.shape == (640, 640, 3)
    assert info.ratio == 0.5 and info.pad_w == 0 and info.pad_h == 200
    # a box in original coords → letterbox coords → back
    orig = np.array([[100, 50, 300, 200]], dtype=np.float32)
    lb = orig * info.ratio
    lb[:, [1, 3]] += info.pad_h
    back = scale_boxes(lb, info)
    np.testing.assert_allclose(back, orig, atol=1e-4)


def test_iou_and_nms():
    boxes = np.array([[0, 0, 10, 10], [1, 1, 10, 10], [20, 20, 30, 30]], dtype=np.float32)
    ious = iou_matrix(boxes, boxes)
    assert ious[0, 0] == 1 and ious[0, 2] == 0 and 0.8 < ious[0, 1] < 0.82
    keep = nms(boxes, np.array([0.9, 0.8, 0.7]), 0.5)
    assert keep.tolist() == [0, 2]


def _yolo_output(rows):
    """rows: list of (cx, cy, w, h, *class_scores) → (1, 4+nc, N)"""
    return np.array(rows, dtype=np.float32).T[None]


def test_decode_filters_and_class_aware_nms():
    out = _yolo_output([
        (100, 100, 40, 40, 0.90, 0.05),  # class 0
        (101, 101, 40, 40, 0.70, 0.05),  # overlaps → suppressed
        (100, 100, 40, 40, 0.05, 0.60),  # same place, class 1 → kept (class-aware)
        (300, 300, 20, 20, 0.10, 0.10),  # below threshold
    ])
    boxes, scores, cls = decode_yolo(out, num_classes=2, conf_thres=0.25, iou_thres=0.45)
    assert sorted(cls.tolist()) == [0, 1]
    assert np.isclose(scores.max(), 0.9)
    np.testing.assert_allclose(boxes[0], [80, 80, 120, 120])


def test_decode_accepts_transposed_and_empty():
    out = _yolo_output([(50, 50, 10, 10, 0.9)])
    b1, *_ = decode_yolo(out, 1, 0.25, 0.45)
    b2, *_ = decode_yolo(out.transpose(0, 2, 1), 1, 0.25, 0.45)
    np.testing.assert_allclose(b1, b2)
    empty, s, c = decode_yolo(_yolo_output([(50, 50, 10, 10, 0.1)]), 1, 0.25, 0.45)
    assert empty.shape == (0, 4) and len(s) == 0


def test_decode_rejects_wrong_class_count():
    import pytest

    with pytest.raises(ValueError):
        decode_yolo(_yolo_output([(1, 1, 1, 1, 0.5, 0.5)]), num_classes=5, conf_thres=0.1, iou_thres=0.5)
