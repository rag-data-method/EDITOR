"""Classe base de skills + registro global.

Cada skill declara:
  - name:        identificador único (ex.: "criar_site")
  - description:  o que faz (usado para o agente escolher a skill)
  - preferred_role: qual "role" de modelo ela prefere (code/long/...)

E implementa `run(context)` retornando um SkillResult.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..agent.models import ModelRouter


@dataclass
class SkillContext:
    """Tudo que uma skill recebe para trabalhar."""

    prompt: str                      # pedido do usuário
    router: "ModelRouter"            # para chamar modelos
    workspace: Path                  # onde salvar arquivos gerados
    params: dict = field(default_factory=dict)
    history: list[dict] = field(default_factory=list)


@dataclass
class SkillResult:
    """Resultado padronizado de uma skill."""

    message: str                          # texto pro usuário
    files: dict[str, str] = field(default_factory=dict)  # caminho relativo -> conteúdo
    model_used: str = ""
    skill_name: str = ""

    def write_files(self, workspace: Path) -> list[str]:
        """Grava os arquivos gerados no workspace. Retorna caminhos criados."""
        written: list[str] = []
        for rel_path, content in self.files.items():
            safe_rel = _sanitize_relpath(rel_path)
            dest = workspace / safe_rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")
            written.append(str(dest))
        return written


class Skill:
    """Classe base. Herde e implemente `run`."""

    name: str = "skill"
    description: str = ""
    preferred_role: str = "general"

    def run(self, ctx: SkillContext) -> SkillResult:  # pragma: no cover
        raise NotImplementedError

    # Helper: pede código/arquivos ao modelo já escolhendo por role.
    def _ask_model(self, ctx: SkillContext, system: str, user: str) -> tuple[str, str]:
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        return ctx.router.chat_for_role(self.preferred_role, messages)


# --------------------------------------------------------------------------- #
# Registro global de skills
# --------------------------------------------------------------------------- #
class SkillRegistry:
    def __init__(self) -> None:
        self._skills: dict[str, Skill] = {}

    def register(self, skill: Skill) -> None:
        self._skills[skill.name] = skill

    def get(self, name: str) -> Skill | None:
        return self._skills.get(name)

    def all(self) -> list[Skill]:
        return list(self._skills.values())

    def catalog(self) -> str:
        """Descrição textual das skills (usada pelo agente para rotear)."""
        return "\n".join(f"- {s.name}: {s.description}" for s in self._skills.values())


registry = SkillRegistry()


def _sanitize_relpath(rel_path: str) -> str:
    """Impede path traversal (../) e caminhos absolutos."""
    rel_path = rel_path.replace("\\", "/").lstrip("/")
    parts = [p for p in rel_path.split("/") if p not in ("", ".", "..")]
    if not parts:
        raise ValueError(f"Caminho de arquivo inválido: {rel_path!r}")
    return "/".join(parts)


def parse_code_blocks(text: str) -> dict[str, str]:
    """Extrai arquivos de uma resposta do modelo.

    Convenção esperada na saída do modelo:
        ```path=caminho/do/arquivo.ext
        <conteúdo>
        ```
    Se nenhum bloco com 'path=' for achado, retorna {} (deixa o chamador decidir).
    """
    pattern = re.compile(
        r"```(?:[a-zA-Z0-9_+-]*\s+)?path=(?P<path>[^\n`]+)\n(?P<body>.*?)```",
        re.DOTALL,
    )
    files: dict[str, str] = {}
    for match in pattern.finditer(text):
        path = match.group("path").strip()
        body = match.group("body")
        files[path] = body
    return files
