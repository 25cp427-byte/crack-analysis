import re
import uuid
from pathlib import Path
from fastapi import HTTPException, status

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp"}


def sanitize_filename(filename: str) -> str:
    """Return a safe generated filename preserving only a validated image extension."""
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        ext = ".png"
    stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(filename or "upload").stem)[:40] or "image"
    return f"{stem}_{uuid.uuid4().hex[:12]}{ext}"


def safe_resolve_path(base_dir: Path, target_path: str | Path) -> Path:
    """Prevent path traversal outside base_dir."""
    base = base_dir.resolve()
    target = Path(target_path)
    if not target.is_absolute():
        target = (base / target).resolve()
    else:
        target = target.resolve()
    if base != target and base not in target.parents:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: path resolves outside authorized storage directory.",
        )
    return target
