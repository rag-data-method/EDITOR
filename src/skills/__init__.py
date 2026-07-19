"""Sistema de skills do agente.

Uma "skill" é uma capacidade do agente (criar site, criar app mobile,
mexer no backend, etc.). Cada skill herda de `Skill` e se auto-registra.
"""
from .base import Skill, SkillContext, SkillResult, registry

# Importa as skills para que se registrem no `registry`.
from . import web_site, mobile_app, backend  # noqa: E402,F401

__all__ = ["Skill", "SkillContext", "SkillResult", "registry"]
