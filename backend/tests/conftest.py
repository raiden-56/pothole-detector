"""Test setup: a throw-away SQLite database built with the real Alembic migration, local media
storage in a temp dir, and a fake AI client that speaks the AI service's JSON contract."""
from __future__ import annotations

import base64
import io
import os
import shutil
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="smartroad-tests-"))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{(_TMP / 'test.db').as_posix()}")
os.environ["LOCAL_MEDIA_DIR"] = str(_TMP / "media")
os.environ["ENVIRONMENT"] = "test"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["STORAGE_BACKEND"] = "local"
os.environ["SEED_SUPER_ADMIN_PASSWORD"] = "SuperAdmin123"
os.environ["LLM_BASE_URL"] = ""

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from sqlalchemy import delete  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.constants import RoleName  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import City, Department, MaintenanceTeam  # noqa: E402
from app.scripts.seed import ensure_user, seed_reference, seed_super_admin  # noqa: E402
from app.services.ai_client import AIServiceError, set_ai_client  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]


def alembic_config(url: str | None = None) -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    if url:
        cfg.attributes["database_url"] = url
    return cfg


@pytest.fixture(scope="session", autouse=True)
def _schema():
    command.upgrade(alembic_config(), "head")
    yield
    engine.dispose()
    shutil.rmtree(_TMP, ignore_errors=True)


@pytest.fixture(autouse=True)
def _clean_db():
    with SessionLocal() as db:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(delete(table))
        seed_reference(db)
        seed_super_admin(db)
        db.commit()
    limiter.reset()
    yield


# ---------------------------------------------------------------- fake AI service

def jpeg_bytes(color=(90, 90, 90), size=(640, 480), seed_shape: int = 0, exif_gps: tuple | None = None) -> bytes:
    img = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(img)
    # deterministic structure so perceptual hashes differ between "scenes"
    for i in range(6):
        x = (seed_shape * 97 + i * 83) % (size[0] - 60)
        y = (seed_shape * 53 + i * 61) % (size[1] - 60)
        draw.ellipse([x, y, x + 50 + i * 5, y + 40], fill=(20 + i * 30, 20, 20))
    buf = io.BytesIO()
    if exif_gps:
        exif = Image.Exif()
        lat, lon = exif_gps

        from PIL import ExifTags
        from PIL.TiffImagePlugin import IFDRational

        def dms(v):
            v = abs(v)
            d = int(v)
            m = int((v - d) * 60)
            s = round(((v - d) * 60 - m) * 60 * 100)
            return (IFDRational(d, 1), IFDRational(m, 1), IFDRational(s, 100))

        exif[ExifTags.IFD.GPSInfo] = {1: "N" if lat >= 0 else "S", 2: dms(lat), 3: "E" if lon >= 0 else "W",
                                      4: dms(lon)}
        img.save(buf, "JPEG", exif=exif)
    else:
        img.save(buf, "JPEG")
    return buf.getvalue()


class FakeAI:
    """Mimics ai-service responses. mode: model | demo | down."""

    def __init__(self) -> None:
        self.mode = "model"
        self.detections = [
            {"label": "pothole", "class_id": 0, "confidence": 0.91, "box": [100, 120, 300, 260],
             "area_ratio": 0.091, "visual": {"dark_ratio": 0.4, "edge_density": 0.2}},
            {"label": "D00", "class_id": 1, "confidence": 0.62, "box": [350, 50, 380, 400], "area_ratio": 0.034,
             "visual": {"dark_ratio": 0.1, "edge_density": 0.3}},
        ]
        self.calls = 0

    def _annotated(self) -> str:
        return base64.b64encode(jpeg_bytes((200, 50, 50))).decode()

    def detect_image(self, data, filename, annotate=True):
        self.calls += 1
        if self.mode == "down":
            raise AIServiceError("AI service unreachable: connection refused")
        if self.mode == "demo":
            return {"mode": "demo", "message": "No trained model configured (demo mode). No detections produced.",
                    "model": {"name": None}, "image": {"width": 640, "height": 480}, "detections": [],
                    "annotated_image_b64": None}
        return {"mode": "model", "message": None, "model": {"name": "smartroad-yolo", "version": "test"},
                "image": {"width": 640, "height": 480}, "detections": list(self.detections),
                "annotated_image_b64": self._annotated() if annotate else None, "inference_ms": 12.0}

    def detect_video(self, data, filename, gps_track=None):
        self.calls += 1
        if self.mode == "down":
            raise AIServiceError("AI service unreachable")
        return {"mode": "model", "model": {"name": "smartroad-yolo", "version": "test"},
                "video": {"fps": 30, "duration_s": 4.0, "frames_sampled": 8, "frames_skipped_duplicate": 2},
                "damages": [{"track_id": 1, "label": "pothole", "confidence": 0.88, "box": [10, 10, 200, 200],
                             "area_ratio": 0.1, "frame_index": 30, "timestamp_s": 1.0, "hits": 4,
                             "latitude": 12.9717, "longitude": 77.5947}],
                "keyframes": [{"frame_index": 30, "timestamp_s": 1.0, "track_ids": [1],
                               "image_b64": self._annotated()}]}

    def model_info(self):
        if self.mode == "down":
            raise AIServiceError("down")
        return {"mode": self.mode, "model": {"name": "smartroad-yolo", "version": "test"}}


@pytest.fixture
def fake_ai():
    fake = FakeAI()
    set_ai_client(fake)
    yield fake
    set_ai_client(None)


# ---------------------------------------------------------------- clients & users

@pytest.fixture
def client(fake_ai):
    with TestClient(app) as c:
        yield c


def login(client, email, password) -> dict:
    r = client.post(f"{settings.api_prefix}/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def org():
    """A city (Bengaluru) with two departments and a team in department A."""
    with SessionLocal() as db:
        city = City(name="Bengaluru", center_lat=12.9716, center_lon=77.5946, radius_km=30)
        other_city = City(name="Pune", center_lat=18.5204, center_lon=73.8567, radius_km=30)
        db.add_all([city, other_city])
        db.flush()
        dept_a = Department(name="Roads A", city_id=city.id)
        dept_b = Department(name="Roads Pune", city_id=other_city.id)
        db.add_all([dept_a, dept_b])
        db.flush()
        team = MaintenanceTeam(name="Team A", department_id=dept_a.id)
        db.add(team)
        ensure_user(db, "admin.a@test.local", "AdminPass123", "Admin A", RoleName.DEPT_ADMIN,
                    department_id=dept_a.id, city_id=city.id)
        ensure_user(db, "admin.b@test.local", "AdminPass123", "Admin B", RoleName.DEPT_ADMIN,
                    department_id=dept_b.id, city_id=other_city.id)
        ensure_user(db, "citizen@test.local", "CitizenPass123", "Citizen One", RoleName.CITIZEN)
        ensure_user(db, "citizen2@test.local", "CitizenPass123", "Citizen Two", RoleName.CITIZEN)
        db.commit()
        return {"city_id": city.id, "pune_id": other_city.id, "dept_a": dept_a.id, "dept_b": dept_b.id,
                "team_id": team.id}


@pytest.fixture
def citizen(client, org):
    return login(client, "citizen@test.local", "CitizenPass123")


@pytest.fixture
def citizen2(client, org):
    return login(client, "citizen2@test.local", "CitizenPass123")


@pytest.fixture
def admin_a(client, org):
    return login(client, "admin.a@test.local", "AdminPass123")


@pytest.fixture
def admin_b(client, org):
    return login(client, "admin.b@test.local", "AdminPass123")


@pytest.fixture
def superadmin(client):
    return login(client, settings.seed_super_admin_email, "SuperAdmin123")


API = settings.api_prefix
BLR = (12.9716, 77.5946)


def submit(client, headers, *, lat=BLR[0], lon=BLR[1], images=None, **form) -> dict:
    images = images or [jpeg_bytes()]
    files = [("files", (f"img{i}.jpg", data, "image/jpeg")) for i, data in enumerate(images)]
    data = {k: str(v) for k, v in form.items()}
    if lat is not None:
        data["latitude"], data["longitude"] = str(lat), str(lon)
    r = client.post(f"{API}/reports", headers=headers, files=files, data=data)
    assert r.status_code == 201, r.text
    return r.json()


def verify_report(client, headers, report_id):
    r = client.post(f"{API}/reports/{report_id}/status", headers=headers, json={"status": "verified"})
    assert r.status_code == 200, r.text
    return r.json()
