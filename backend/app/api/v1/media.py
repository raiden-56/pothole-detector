import mimetypes

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from app.core.errors import AppError
from app.core.security import verify_media_signature
from app.services.storage import LocalStorage, get_storage

router = APIRouter(prefix="/media", tags=["media"])


@router.get("/file", summary="Serve a locally stored file via a short-lived signed URL")
def serve_file(key: str = Query(..., max_length=300), exp: int = Query(...), sig: str = Query(..., max_length=128)):
    storage = get_storage()
    if not isinstance(storage, LocalStorage):
        raise AppError(404, "not_found", "Not available for this storage backend")
    if not verify_media_signature(key, exp, sig):
        raise AppError(403, "invalid_signature", "Link expired or invalid")
    try:
        path = storage.path_for(key)
    except ValueError as exc:
        raise AppError(400, "invalid_key", "Invalid key") from exc
    if not path.is_file():
        raise AppError(404, "not_found", "File not found")
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(path, media_type=ctype, headers={"Cache-Control": "private, max-age=600",
                                                         "X-Content-Type-Options": "nosniff"})
