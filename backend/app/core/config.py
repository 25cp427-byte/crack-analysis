from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CrackSHM — Structural Inspection System"
    APP_ENV: str = "development"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    CORS_ORIGINS: str = (
        "http://localhost:5173,https://localhost:5173,"
        "http://127.0.0.1:5173,https://127.0.0.1:5173"
    )

    DATABASE_URL: str = f"sqlite:///{(PROJECT_ROOT / 'storage' / 'crackshm.db').as_posix()}"
    STORAGE_DIR: str = str(PROJECT_ROOT / "storage")
    MODELS_DIR: str = str(PROJECT_ROOT / "models")

    DEFAULT_MODEL: str = "segformer_b0"
    DEFAULT_DEVICE: str = "auto"
    SEGFORMER_WEIGHTS_PATH: str = str(
        PROJECT_ROOT / "models" / "segformer" / "20230407-024559-best_model.pth"
    )
    YOLOV8_WEIGHTS_PATH: str = str(PROJECT_ROOT / "models" / "yolov8" / "best.pt")

    MAX_UPLOAD_MB: int = 50
    DEFAULT_REFERENCE_SIZE_MM: float = 50.0
    DEFAULT_PATCH_SIZE: int = 512
    DEFAULT_PATCH_OVERLAP: float = 0.25

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def storage_root(self) -> Path:
        p = Path(self.STORAGE_DIR)
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()

    @property
    def models_root(self) -> Path:
        p = Path(self.MODELS_DIR)
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()

    def ensure_directories(self) -> None:
        for sub in ("originals", "processed", "masks", "skeletons", "reports", "thumbnails"):
            (self.storage_root / sub).mkdir(parents=True, exist_ok=True)
        (self.models_root / "segformer").mkdir(parents=True, exist_ok=True)
        (self.models_root / "yolov8").mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
