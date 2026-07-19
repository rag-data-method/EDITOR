"""Skill: mexer no backend (APIs, serviços, banco)."""
from __future__ import annotations

from .base import Skill, SkillContext, SkillResult, parse_code_blocks, registry

_SYSTEM = """Você é um engenheiro de backend sênior.
Gere ou modifique um backend a partir do pedido do usuário.

Padrões:
- Linguagem/framework: use o que o usuário pedir; se não disser, use Python + FastAPI.
- Pense em endpoints, modelos de dados e camadas de serviço.
- Se o pedido envolver AWS, prefira padrões serverless (Lambda) ou containers (ECS).

Regras de saída OBRIGATÓRIAS:
- Devolva CADA arquivo em um bloco de código no formato exato:
  ```lang path=caminho/relativo/arquivo.ext
  <conteúdo completo do arquivo>
  ```
- Inclua um requirements.txt / package.json quando fizer sentido.
- Não escreva explicações fora dos blocos de código.
"""


class MexerBackendSkill(Skill):
    name = "mexer_backend"
    description = "Cria ou altera backend: APIs, serviços, banco de dados (FastAPI por padrão)."
    preferred_role = "code"

    def run(self, ctx: SkillContext) -> SkillResult:
        user = f"Pedido do usuário:\n{ctx.prompt}\n\nGere o backend completo."
        text, model_used = self._ask_model(ctx, _SYSTEM, user)

        files = parse_code_blocks(text)
        if not files:
            files = {"main.py": text}

        msg = f"Backend gerado com {len(files)} arquivo(s): " + ", ".join(files.keys())
        return SkillResult(
            message=msg,
            files=files,
            model_used=model_used,
            skill_name=self.name,
        )


registry.register(MexerBackendSkill())
