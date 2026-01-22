"""Configuration management for AlphaMate backend."""

import os
from pathlib import Path
from typing import Literal

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings using pydantic-settings.

    Environment variables can override default values.
    Supports loading from .env files.
    """

    model_config = SettingsConfigDict(
        env_prefix="ALPHAMATE_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Environment
    env: Literal["development", "test", "production"] = Field(
        default="development",
        description="Runtime environment",
    )

    # Project directories
    base_dir: Path = Field(
        default_factory=lambda: Path(__file__).parent.parent.parent.parent,
        description="Project root directory",
    )
    data_dir: Path | None = Field(
        default=None,
        description="Data directory for database and cache files",
    )
    config_dir: Path | None = Field(
        default=None,
        description="Configuration directory",
    )

    # Database
    database_url: str | None = Field(
        default=None,
        description="SQLite async connection string",
    )

    # Redis
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection string",
    )

    # DeepSeek API
    deepseek_api_key: str = Field(
        default="",
        description="DeepSeek API key",
    )
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com/v1",
        description="DeepSeek API base URL",
    )

    # JWT Settings
    jwt_secret_key: str = Field(
        default="your-secret-key-change-in-production",
        description="Secret key for JWT token signing",
    )
    jwt_algorithm: str = Field(
        default="HS256",
        description="JWT signing algorithm",
    )
    jwt_access_token_expire_minutes: int = Field(
        default=60 * 24,  # 24 hours
        description="JWT access token expiration time in minutes",
    )

    # Trading configuration
    initial_capital: float = Field(
        default=100000.0,
        description="Initial capital for simulation trading",
        gt=0,
    )
    trading_mode: Literal["auto", "manual"] = Field(
        default="manual",
        description="Trading mode: auto or manual",
    )

    @model_validator(mode="after")
    def compute_paths(self) -> "Settings":
        """Compute derived paths and create directories if needed."""
        # Set data_dir if not provided
        if self.data_dir is None:
            self.data_dir = self.base_dir / "data"

        # Set config_dir if not provided
        if self.config_dir is None:
            self.config_dir = self.base_dir / "config"

        # Set database_url if not provided
        if self.database_url is None:
            db_path = self.data_dir / "alphamate.db"
            self.database_url = f"sqlite+aiosqlite:///{db_path}"

        # Create directories
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.config_dir.mkdir(parents=True, exist_ok=True)

        return self


# Global settings instance
settings = Settings()
