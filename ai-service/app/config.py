from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", protected_namespaces=())

    # Path to a trained model (.onnx preferred, .pt needs `pip install ultralytics`).
    # Empty / missing file → demo mode: the service answers but produces NO detections.
    model_path: str = ""
    model_backend: str = "auto"  # auto | onnx | ultralytics
    model_name: str = "smartroad-yolo"
    model_version: str = "unversioned"
    # Optional comma-separated class names if the model file carries no metadata
    model_classes: str = ""
    input_size: int = 640
    conf_threshold: float = 0.25
    iou_threshold: float = 0.45
    max_detections: int = 100

    api_key: str | None = None  # if set, callers must send X-API-Key
    max_image_mb: int = 15
    max_image_pixels: int = 40_000_000
    max_video_mb: int = 200
    max_video_seconds: int = 600
    video_sample_fps: float = 4.0
    video_max_frames: int = 600
    video_dedupe_hamming: int = 3
    video_max_keyframes: int = 20
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
