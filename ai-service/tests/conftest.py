import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app, set_detector
from app.postprocess import Detection


def build_constant_yolo_onnx(path, output: np.ndarray, names: dict, input_size: int = 640) -> None:
    """A real ONNX graph with a YOLOv8-shaped output (constant) — exercises onnxruntime + our decoder."""
    import onnx
    from onnx import TensorProto, helper, numpy_helper

    inp = helper.make_tensor_value_info("images", TensorProto.FLOAT, [1, 3, input_size, input_size])
    out = helper.make_tensor_value_info("output0", TensorProto.FLOAT, list(output.shape))
    const = numpy_helper.from_array(output.astype(np.float32), name="pred")
    zero = numpy_helper.from_array(np.array(0.0, dtype=np.float32), name="zero")
    nodes = [
        helper.make_node("ReduceMean", ["images"], ["m"], keepdims=0),
        helper.make_node("Mul", ["m", "zero"], ["z"]),
        helper.make_node("Add", ["pred", "z"], ["output0"]),
    ]
    graph = helper.make_graph(nodes, "tiny_yolo", [inp], [out], initializer=[const, zero])
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
    model.ir_version = 8
    meta = model.metadata_props.add()
    meta.key, meta.value = "names", str(names)
    onnx.checker.check_model(model)
    onnx.save(model, str(path))


class SquareDetector:
    """Test double: 'detects' bright squares by thresholding, so video tests have real signal."""

    mode = "model"
    message = None

    def info(self):
        return {"mode": "model", "model": {"name": "square", "version": "t", "classes": ["pothole"]}}

    def detect(self, img):
        import cv2

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, th = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        out = []
        for c in contours:
            x, y, w, h = cv2.boundingRect(c)
            if w * h > 100:
                out.append(Detection("pothole", 0, 0.8, (float(x), float(y), float(x + w), float(y + h))))
        return out


@pytest.fixture
def square_detector():
    det = SquareDetector()
    set_detector(det)
    yield det
    set_detector(None)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
