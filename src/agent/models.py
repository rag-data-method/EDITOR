"""Roteador multi-modelo.

Abstrai vários provedores de IA (Amazon Bedrock, OpenAI e APIs
compatíveis com OpenAI como Grok/Kimi/GLM) atrás de uma interface única.

Uso típico:
    router = ModelRouter.from_config()
    resposta = router.chat("luna", messages)          # por apelido
    resposta = router.chat_for_role("code", messages) # pelo melhor da role
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Protocol

from .config import get_settings

Message = dict[str, str]  # {"role": "user"|"assistant"|"system", "content": "..."}


class ProviderError(RuntimeError):
    """Erro ao chamar um provedor de modelo."""


# --------------------------------------------------------------------------- #
# Interface de provedor
# --------------------------------------------------------------------------- #
class Provider(Protocol):
    def complete(
        self, model: str, messages: list[Message], **kwargs
    ) -> str: ...


@dataclass
class BedrockProvider:
    """Amazon Bedrock via boto3 (API Converse)."""

    region: str
    _client: object | None = field(default=None, repr=False)

    def _get_client(self):
        if self._client is None:
            try:
                import boto3
            except ImportError as exc:  # pragma: no cover
                raise ProviderError("boto3 não instalado (pip install boto3).") from exc
            self._client = boto3.client("bedrock-runtime", region_name=self.region)
        return self._client

    def complete(self, model: str, messages: list[Message], **kwargs) -> str:
        client = self._get_client()

        # A API Converse separa o system prompt das mensagens.
        system_blocks = [
            {"text": m["content"]} for m in messages if m["role"] == "system"
        ]
        convo = [
            {"role": m["role"], "content": [{"text": m["content"]}]}
            for m in messages
            if m["role"] in ("user", "assistant")
        ]

        inference_config = {
            "maxTokens": kwargs.get("max_tokens", 4096),
            "temperature": kwargs.get("temperature", 0.3),
        }

        try:
            resp = client.converse(
                modelId=model,
                messages=convo,
                system=system_blocks or None,
                inferenceConfig=inference_config,
            )
        except Exception as exc:  # boto exceptions são dinâmicas
            raise ProviderError(f"Bedrock falhou ({model}): {exc}") from exc

        return resp["output"]["message"]["content"][0]["text"]


@dataclass
class OpenAIProvider:
    """OpenAI ou qualquer API compatível (Grok, Kimi, GLM) via base_url."""

    api_key: str
    base_url: str | None = None
    _client: object | None = field(default=None, repr=False)

    def _get_client(self):
        if self._client is None:
            try:
                from openai import OpenAI
            except ImportError as exc:  # pragma: no cover
                raise ProviderError("openai não instalado (pip install openai).") from exc
            self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        return self._client

    def complete(self, model: str, messages: list[Message], **kwargs) -> str:
        client = self._get_client()
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=kwargs.get("temperature", 0.3),
                max_tokens=kwargs.get("max_tokens", 4096),
            )
        except Exception as exc:
            raise ProviderError(f"OpenAI-compat falhou ({model}): {exc}") from exc
        return resp.choices[0].message.content or ""


# --------------------------------------------------------------------------- #
# Descrição de um modelo registrado
# --------------------------------------------------------------------------- #
@dataclass
class ModelSpec:
    alias: str
    provider: str
    model: str
    roles: list[str] = field(default_factory=list)
    api_key_env: str | None = None
    base_url_env: str | None = None
    description: str = ""


# --------------------------------------------------------------------------- #
# Roteador
# --------------------------------------------------------------------------- #
class ModelRouter:
    def __init__(
        self,
        specs: dict[str, ModelSpec],
        role_preferences: dict[str, list[str]],
        region: str,
    ) -> None:
        self.specs = specs
        self.role_preferences = role_preferences
        self.region = region
        self._provider_cache: dict[str, Provider] = {}

    @classmethod
    def from_config(cls) -> "ModelRouter":
        settings = get_settings()
        cfg = settings.load_models_config()

        specs: dict[str, ModelSpec] = {}
        for alias, raw in cfg["models"].items():
            specs[alias] = ModelSpec(
                alias=alias,
                provider=raw["provider"],
                model=raw["model"],
                roles=raw.get("roles", []),
                api_key_env=raw.get("api_key_env"),
                base_url_env=raw.get("base_url_env"),
                description=raw.get("description", ""),
            )
        return cls(
            specs=specs,
            role_preferences=cfg.get("role_preferences", {}),
            region=settings.aws_region,
        )

    # -- construção de providers (lazy + cache) -- #
    def _build_provider(self, spec: ModelSpec) -> Provider:
        if spec.provider == "bedrock":
            return BedrockProvider(region=self.region)

        if spec.provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ProviderError("OPENAI_API_KEY não configurada.")
            return OpenAIProvider(api_key=api_key)

        if spec.provider == "openai_compat":
            key_env = spec.api_key_env or ""
            api_key = os.getenv(key_env)
            if not api_key:
                raise ProviderError(
                    f"Chave '{key_env}' não configurada para '{spec.alias}'."
                )
            base_url = os.getenv(spec.base_url_env or "")
            return OpenAIProvider(api_key=api_key, base_url=base_url)

        raise ProviderError(f"Provider desconhecido: {spec.provider}")

    def _get_provider(self, spec: ModelSpec) -> Provider:
        if spec.alias not in self._provider_cache:
            self._provider_cache[spec.alias] = self._build_provider(spec)
        return self._provider_cache[spec.alias]

    # -- API pública -- #
    def list_models(self) -> list[ModelSpec]:
        return list(self.specs.values())

    def chat(self, alias: str, messages: list[Message], **kwargs) -> str:
        """Chama um modelo específico pelo apelido."""
        if alias not in self.specs:
            raise ProviderError(f"Modelo '{alias}' não existe no models.yaml.")
        spec = self.specs[alias]
        provider = self._get_provider(spec)
        return provider.complete(spec.model, messages, **kwargs)

    def chat_for_role(
        self, role: str, messages: list[Message], **kwargs
    ) -> tuple[str, str]:
        """Escolhe o melhor modelo pra uma role, com fallback.

        Retorna (texto_da_resposta, apelido_usado).
        """
        candidates = self.role_preferences.get(role, [])
        # Complementa com qualquer modelo que declare essa role.
        candidates += [
            a for a, s in self.specs.items() if role in s.roles and a not in candidates
        ]
        if not candidates:
            candidates = [get_settings().default_model]

        last_error: Exception | None = None
        for alias in candidates:
            if alias not in self.specs:
                continue
            try:
                return self.chat(alias, messages, **kwargs), alias
            except ProviderError as exc:
                last_error = exc  # tenta o próximo
                continue

        raise ProviderError(
            f"Nenhum modelo disponível para a role '{role}'. Último erro: {last_error}"
        )


def _debug_dump(obj) -> str:  # utilitário p/ logs
    return json.dumps(obj, ensure_ascii=False, indent=2, default=str)
