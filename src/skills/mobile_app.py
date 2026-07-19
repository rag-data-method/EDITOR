"""Skill: criar apps de celular."""
from __future__ import annotations

from .base import Skill, SkillContext, SkillResult, parse_code_blocks, registry

_SYSTEM = """Você é um engenheiro mobile sênior.
Gere um app de celular a partir do pedido do usuário.

Framework padrão: React Native (Expo), a menos que o usuário peça outro
(Flutter, Swift, Kotlin).

Regras de saída OBRIGATÓRIAS:
- Devolva CADA arquivo em um bloco de código no formato exato:
  ```lang path=caminho/relativo/arquivo.ext
  <conteúdo completo do arquivo>
  ```
- Inclua o arquivo de entrada do app (ex.: App.js) e o package.json quando fizer sentido.
- Não escreva explicações fora dos blocos de código.
"""


class CriarAppMobileSkill(Skill):
    name = "criar_app_mobile"
    description = "Cria um app de celular (React Native/Expo por padrão, ou Flutter/Swift/Kotlin)."
    preferred_role = "code"

    def run(self, ctx: SkillContext) -> SkillResult:
        user = f"Pedido do usuário:\n{ctx.prompt}\n\nGere o app mobile completo."
        text, model_used = self._ask_model(ctx, _SYSTEM, user)

        files = parse_code_blocks(text)
        if not files:
            files = {"App.js": text}

        msg = f"App mobile gerado com {len(files)} arquivo(s): " + ", ".join(files.keys())
        return SkillResult(
            message=msg,
            files=files,
            model_used=model_used,
            skill_name=self.name,
        )


registry.register(CriarAppMobileSkill())
