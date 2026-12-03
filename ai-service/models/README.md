Place trained model files here (they are git-ignored), e.g. `smartroad.onnx`, then set
`MODEL_PATH=models/smartroad.onnx`. See `docs/TRAINING.md` to produce one.

No model is bundled: a COCO-pretrained YOLO does not know road damage, and shipping one would
produce meaningless "detections". Without a model the service runs in clearly-labelled demo mode.
