"""Configuração central do agente.

Lê variáveis de ambiente (via .env) e o registro de modelos (models.yaml).
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

# Raiz do projeto = duas pastas acima deste arquivo (src/agent/config.py)
PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    """Configurações lidas do ambiente."""

    def __init__(self) -> None:
        self.aws_region: str = os.getenv("AWS_REGION", "us-east-1")
        self.default_model: str = os.getenv("DEFAULT_MODEL", "luna")

        workspace = os.getenv("WORKSPACE_DIR", "./generated")
        self.workspace_dir: Path = (PROJECT_ROOT / workspace).resolve()
        self.workspace_dir.mkdir(parents=True, exist_ok=True)

        self.models_file: Path = PROJECT_ROOT / "models.yaml"

    def load_models_config(self) -> dict:
        """Carrega e valida minimamente o models.yaml."""
        if not self.models_file.exists():
            raise FileNotFoundError(
                f"Arquivo de modelos não encontrado: {self.models_file}"
            )
        with self.models_file.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        if "models" not in data:
            raise ValueError("models.yaml precisa de uma chave 'models'.")
        return data


@lru_cache
def get_settings() -> Settings:
    return Settings()
