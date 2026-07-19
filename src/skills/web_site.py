"""Skill: criar sites / front-end web."""
from __future__ import annotations

from .base import Skill, SkillContext, SkillResult, parse_code_blocks, registry

_SYSTEM = """Você é um engenheiro front-end sênior.
Gere um site funcional a partir do pedido do usuário.

Regras de saída OBRIGATÓRIAS:
- Devolva CADA arquivo em um bloco de código no formato exato:
  ```lang path=caminho/relativo/arquivo.ext
  <conteúdo completo do arquivo>
  ```
- Sempre inclua ao menos um index.html funcional.
- Prefira HTML/CSS/JS puro, a menos que o usuário peça um framework.
- Não escreva explicações fora dos blocos de código.
"""


class CriarSiteSkill(Skill):
    name = "criar_site"
    description = "Cria um site ou página web (HTML/CSS/JS ou framework indicado)."
    preferred_role = "code"

    def run(self, ctx: SkillContext) -> SkillResult:
        user = f"Pedido do usuário:\n{ctx.prompt}\n\nGere o site completo."
        text, model_used = self._ask_model(ctx, _SYSTEM, user)

        files = parse_code_blocks(text)
        if not files:
            # fallback: se o modelo não seguiu o formato, salva como index.html
            files = {"index.html": text}

        msg = (
            f"Site gerado com {len(files)} arquivo(s): "
            + ", ".join(files.keys())
        )
        return SkillResult(
            message=msg,
            files=files,
            model_used=model_used,
            skill_name=self.name,
        )


registry.register(CriarSiteSkill())
