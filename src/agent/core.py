"""Núcleo do agente copiloto.

Fluxo:
  1. Recebe um pedido (texto) + modo (chat "A" ou build "B").
  2. Em modo build: usa um modelo de raciocínio para ESCOLHER a skill certa,
     depois executa a skill (que gera arquivos).
  3. Em modo chat: responde diretamente, mas ainda pode sugerir uma skill.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from ..skills import SkillContext, registry
from .config import get_settings
from .models import ModelRouter, ProviderError

_ROUTER_SYSTEM = """Você é o roteador de um agente de desenvolvimento.
Dado o pedido do usuário e a lista de skills disponíveis, escolha a MELHOR skill.

Responda APENAS com um JSON válido, sem texto extra:
{"skill": "<nome_da_skill_ou_null>", "reason": "<motivo curto>"}

Se nenhuma skill se aplicar (ex.: é só uma pergunta/conversa), use "skill": null.
"""


@dataclass
class AgentResponse:
    reply: str
    mode: str
    skill_used: str | None = None
    model_used: str | None = None
    files_written: list[str] = field(default_factory=list)
    files: dict[str, str] = field(default_factory=dict)
    routing_reason: str | None = None


class Agent:
    def __init__(self, router: ModelRouter | None = None) -> None:
        self.router = router or ModelRouter.from_config()
        self.settings = get_settings()

    # --------------------------------------------------------------- #
    def handle(
        self,
        prompt: str,
        mode: str = "chat",
        history: list[dict] | None = None,
    ) -> AgentResponse:
        history = history or []
        if mode == "build":
            return self._handle_build(prompt, history)
        return self._handle_chat(prompt, history)

    # --------------------------------------------------------------- #
    def _handle_chat(self, prompt: str, history: list[dict]) -> AgentResponse:
        """Modo A: conversa direta."""
        messages = [
            {
                "role": "system",
                "content": (
                    "Você é um copiloto de desenvolvimento útil e direto. "
                    "Ajude com dúvidas, arquitetura e código. Responda em português."
                ),
            },
            *history,
            {"role": "user", "content": prompt},
        ]
        try:
            reply, model_used = self.router.chat_for_role("general", messages)
        except ProviderError as exc:
            return AgentResponse(
                reply=f"[Nenhum modelo disponível] {exc}", mode="chat"
            )
        return AgentResponse(reply=reply, mode="chat", model_used=model_used)

    # --------------------------------------------------------------- #
    def _handle_build(self, prompt: str, history: list[dict]) -> AgentResponse:
        """Modo B: escolhe uma skill e a executa."""
        skill_name, reason = self._route_to_skill(prompt)

        if not skill_name:
            # Nada aplicável -> cai pro chat, mas avisa.
            chat = self._handle_chat(prompt, history)
            chat.mode = "build"
            chat.routing_reason = reason or "Nenhuma skill aplicável ao pedido."
            return chat

        skill = registry.get(skill_name)
        if skill is None:
            return AgentResponse(
                reply=f"Skill '{skill_name}' foi escolhida mas não existe.",
                mode="build",
                routing_reason=reason,
            )

        ctx = SkillContext(
            prompt=prompt,
            router=self.router,
            workspace=self.settings.workspace_dir,
            history=history,
        )
        try:
            result = skill.run(ctx)
        except ProviderError as exc:
            return AgentResponse(
                reply=f"[Falha ao executar skill '{skill_name}'] {exc}",
                mode="build",
                skill_used=skill_name,
                routing_reason=reason,
            )

        # Salva os arquivos dentro de uma subpasta por skill.
        subdir = self.settings.workspace_dir / skill_name
        subdir.mkdir(parents=True, exist_ok=True)
        written = result.write_files(subdir)

        return AgentResponse(
            reply=result.message,
            mode="build",
            skill_used=skill_name,
            model_used=result.model_used,
            files_written=written,
            files=result.files,
            routing_reason=reason,
        )

    # --------------------------------------------------------------- #
    def _route_to_skill(self, prompt: str) -> tuple[str | None, str]:
        """Usa um modelo de raciocínio para escolher a skill."""
        catalog = registry.catalog()
        user = (
            f"Skills disponíveis:\n{catalog}\n\n"
            f"Pedido do usuário:\n{prompt}"
        )
        messages = [
            {"role": "system", "content": _ROUTER_SYSTEM},
            {"role": "user", "content": user},
        ]
        try:
            raw, _ = self.router.chat_for_role("reasoning", messages, temperature=0)
        except ProviderError as exc:
            return None, f"Roteador indisponível: {exc}"

        parsed = _extract_json(raw)
        if not parsed:
            return None, "Não consegui interpretar a escolha de skill."
        return parsed.get("skill"), parsed.get("reason", "")


def _extract_json(text: str) -> dict | None:
    """Extrai o primeiro objeto JSON de um texto (tolerante a ruído)."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
