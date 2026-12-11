
"""
Application configuration.

Paths are resolved relative to the repository root so running from either
the root directory or backend/ opens the same persistent store.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    relate_store_path: Path = PROJECT_ROOT / "data" / "relate_store"
    upload_dir: Path = PROJECT_ROOT / "data" / "uploads"
    sample_docs_dir: Path = PROJECT_ROOT / "data" / "sample_documents"

    workspace_name: str = Field(
        default="KnowBefore Workspace", min_length=1, max_length=120
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )

    # ---------------- LLM ----------------
    # Free-form label. Any OpenAI-compatible provider (openai, groq, together,
    # fireworks, azure, ollama, ...) works; the answer pipeline is driven by
    # LLM_API_KEY / LLM_MODEL / LLM_BASE_URL. This field is preserved for
    # introspection and future per-provider branching.
    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: int = Field(default=60, ge=5, le=600)

    @property
    def llm_configured(self) -> bool:
        """An LLM is only considered configured when both key and model are set."""
        return bool(self.llm_provider and self.llm_api_key and self.llm_model)

    @property
    def llm_effective_base_url(self) -> str:
        if self.llm_base_url.strip():
            return self.llm_base_url.rstrip("/")
        if self.llm_provider == "ollama":
            return "http://localhost:11434/v1"
        return "https://api.openai.com/v1"

    @field_validator(
        "relate_store_path",
        "upload_dir",
        "sample_docs_dir",
        mode="before",
    )
    @classmethod
    def resolve_storage_path(cls, value: object) -> Path:
        if not isinstance(value, (str, Path)):
            raise ValueError("Storage paths must be strings or pathlib Paths.")

        text = str(value).strip()
        if not text:
            raise ValueError("Storage paths must not be empty.")

        if text == ":memory:":
            raise ValueError("KnowBefore requires persistent storage, not :memory:.")

        path = Path(text).expanduser()
        if not path.is_absolute():
            path = PROJECT_ROOT / path

        return path.resolve()

    @field_validator("cors_origins")
    @classmethod
    def validate_local_origins(cls, origins: list[str]) -> list[str]:
        validated: list[str] = []

        for origin in origins:
            parsed = urlsplit(origin)
            _ = parsed.port

            if (
                parsed.scheme not in {"http", "https"}
                or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError(
                    "CORS origins must be explicit local HTTP(S) origins."
                )

            validated.append(origin.rstrip("/"))

        return list(dict.fromkeys(validated))

    @model_validator(mode="after")
    def separate_storage_directories(self) -> Self:
        graph = self.relate_store_path
        uploads = self.upload_dir
        sample_docs = self.sample_docs_dir

        if (
            graph == uploads
            or graph in uploads.parents
            or uploads in graph.parents
        ):
            raise ValueError(
                "The graph store and uploads directory must be separate, "
                "non-nested directories."
            )

        if (
            graph == sample_docs
            or graph in sample_docs.parents
            or sample_docs in graph.parents
        ):
            raise ValueError(
                "The graph store and sample documents directory must be "
                "separate, non-nested directories."
            )

        if (
            uploads == sample_docs
            or uploads in sample_docs.parents
            or sample_docs in uploads.parents
        ):
            raise ValueError(
                "The uploads and sample documents directory must be "
                "separate, non-nested directories."
            )

        return self
