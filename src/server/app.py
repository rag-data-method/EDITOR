"""API FastAPI + GUI do agente copiloto.

Rotas:
  GET  /            -> GUI web (chat + build)
  GET  /api/models  -> lista modelos registrados
  GET  /api/skills  -> lista skills disponíveis
  POST /api/chat    -> conversa com o agente {prompt, mode, history}
"""
from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel

from ..agent.core import Agent
from ..skills import registry

app = FastAPI(title="Agente Copiloto", version="0.1.0")

# --------------------------------------------------------------------------- #
# CORS: permite que o SEU SITE (outro domínio, ex.: hospedado no Cloudflare)
# chame esta API pelo navegador.
# Defina ALLOWED_ORIGINS no ambiente, separando por vírgula, ex.:
#   ALLOWED_ORIGINS=https://seusite.com,https://www.seusite.com
# Use "*" só para testes (não recomendado em produção).
# --------------------------------------------------------------------------- #
_origins_raw = os.getenv("ALLOWED_ORIGINS", "*")
_allowed_origins = [o.strip() for o in _origins_raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# O agente é criado sob demanda (lazy) para não exigir credenciais só pra subir.
_agent: Agent | None = None


def get_agent() -> Agent:
    global _agent
    if _agent is None:
        _agent = Agent()
    return _agent


class ChatRequest(BaseModel):
    prompt: str
    mode: str = "chat"           # "chat" (A) ou "build" (B)
    history: list[dict] = []


class ChatResponse(BaseModel):
    reply: str
    mode: str
    skill_used: str | None = None
    model_used: str | None = None
    files_written: list[str] = []
    files: dict[str, str] = {}
    routing_reason: str | None = None


@app.get("/api/models")
def list_models() -> list[dict]:
    router = get_agent().router
    return [
        {
            "alias": s.alias,
            "provider": s.provider,
            "model": s.model,
            "roles": s.roles,
            "description": s.description,
        }
        for s in router.list_models()
    ]


@app.get("/api/skills")
def list_skills() -> list[dict]:
    return [{"name": s.name, "description": s.description} for s in registry.all()]


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    resp = get_agent().handle(req.prompt, mode=req.mode, history=req.history)
    return ChatResponse(
        reply=resp.reply,
        mode=resp.mode,
        skill_used=resp.skill_used,
        model_used=resp.model_used,
        files_written=resp.files_written,
        files=resp.files,
        routing_reason=resp.routing_reason,
    )


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return _INDEX_HTML


@app.get("/embed.js")
def embed_js() -> Response:
    """Widget embutível. Cole no seu site:

        <script src="https://SEU-BACKEND/embed.js"
                data-agent-url="https://SEU-BACKEND"></script>

    Isso injeta um botão de chat flutuante que conversa com este agente.
    """
    return Response(content=_EMBED_JS, media_type="application/javascript")


_INDEX_HTML = """<!DOCTYPE html>
<html lang="pt-br">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Agente Copiloto</title>
<style>
  :root { --bg:#0f1117; --panel:#171a23; --acc:#6ea8fe; --txt:#e6e6e6; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,Segoe UI,Roboto,sans-serif;
         background:var(--bg); color:var(--txt); }
  header { padding:16px 20px; background:var(--panel); font-weight:600; font-size:18px; }
  main { max-width:860px; margin:0 auto; padding:20px; }
  .modes { display:flex; gap:8px; margin-bottom:12px; }
  .modes button { flex:1; padding:10px; border:1px solid #2a2f3a; background:#12151d;
                  color:var(--txt); border-radius:8px; cursor:pointer; }
  .modes button.active { background:var(--acc); color:#04122e; font-weight:600; }
  #log { background:var(--panel); border-radius:10px; padding:14px; min-height:280px;
         white-space:pre-wrap; margin-bottom:12px; overflow-x:auto; }
  .msg { margin:10px 0; padding:10px 12px; border-radius:8px; }
  .user { background:#1d2430; }
  .bot  { background:#101722; border:1px solid #223; }
  .meta { font-size:12px; color:#8a93a6; margin-top:6px; }
  .row { display:flex; gap:8px; }
  textarea { flex:1; resize:vertical; min-height:60px; padding:10px; border-radius:8px;
             border:1px solid #2a2f3a; background:#0c0f16; color:var(--txt); }
  .send { padding:0 20px; background:var(--acc); border:none; border-radius:8px;
          color:#04122e; font-weight:600; cursor:pointer; }
  .send:disabled { opacity:.5; cursor:default; }
</style>
</head>
<body>
<header>Agente Copiloto <span style="color:#8a93a6;font-weight:400">— chat &amp; gerador de apps</span></header>
<main>
  <div class="modes">
    <button id="m-chat" class="active" onclick="setMode('chat')">Modo A — Conversar</button>
    <button id="m-build" onclick="setMode('build')">Modo B — Gerar app</button>
  </div>
  <div id="log"></div>
  <div class="row">
    <textarea id="prompt" placeholder="Descreva o que você quer..."></textarea>
    <button class="send" id="send" onclick="send()">Enviar</button>
  </div>
</main>
<script>
  let mode = "chat";
  let history = [];
  const log = document.getElementById("log");

  function setMode(m){
    mode = m;
    document.getElementById("m-chat").classList.toggle("active", m==="chat");
    document.getElementById("m-build").classList.toggle("active", m==="build");
  }
  function add(role, text, meta){
    const d = document.createElement("div");
    d.className = "msg " + (role==="user"?"user":"bot");
    d.textContent = text;
    if(meta){ const m=document.createElement("div"); m.className="meta"; m.textContent=meta; d.appendChild(m); }
    log.appendChild(d); log.scrollTop = log.scrollHeight;
  }
  async function send(){
    const ta = document.getElementById("prompt");
    const prompt = ta.value.trim();
    if(!prompt) return;
    const btn = document.getElementById("send");
    btn.disabled = true; ta.value = "";
    add("user", prompt);
    try{
      const r = await fetch("/api/chat", {
        method:"POST", headers:{"Content-Type":"application/json"},
        body: JSON.stringify({prompt, mode, history})
      });
      const data = await r.json();
      let meta = [];
      if(data.model_used) meta.push("modelo: "+data.model_used);
      if(data.skill_used) meta.push("skill: "+data.skill_used);
      if(data.files_written && data.files_written.length)
        meta.push(data.files_written.length+" arquivo(s) gerado(s)");
      if(data.routing_reason) meta.push(data.routing_reason);
      add("bot", data.reply, meta.join("  •  "));
      history.push({role:"user", content:prompt});
      history.push({role:"assistant", content:data.reply});
    }catch(e){
      add("bot", "Erro: "+e.message);
    }finally{
      btn.disabled = false;
    }
  }
  document.getElementById("prompt").addEventListener("keydown", e=>{
    if(e.key==="Enter" && (e.ctrlKey||e.metaKey)) send();
  });
</script>
</body>
</html>
"""



# --------------------------------------------------------------------------- #
# Widget embutível servido por GET /embed.js
# --------------------------------------------------------------------------- #
_EMBED_JS = r"""(function () {
  // Descobre a URL do backend: prioridade para data-agent-url,
  // senão usa a origem de onde o próprio script foi carregado.
  var script = document.currentScript;
  var API = (script && script.getAttribute("data-agent-url")) || "";
  if (!API && script) {
    try { API = new URL(script.src).origin; } catch (e) { API = ""; }
  }
  API = API.replace(/\/+$/, "");

  var mode = "chat";
  var history = [];

  // ---- estilos ----
  var css = document.createElement("style");
  css.textContent = [
    ".ac-bubble{position:fixed;right:20px;bottom:20px;width:56px;height:56px;border-radius:50%;",
    "background:#6ea8fe;color:#04122e;font-size:26px;border:none;cursor:pointer;z-index:99999;",
    "box-shadow:0 6px 20px rgba(0,0,0,.3)}",
    ".ac-panel{position:fixed;right:20px;bottom:88px;width:340px;max-width:92vw;height:460px;",
    "max-height:75vh;background:#171a23;color:#e6e6e6;border-radius:14px;display:none;",
    "flex-direction:column;overflow:hidden;z-index:99999;box-shadow:0 10px 40px rgba(0,0,0,.45);",
    "font-family:system-ui,Segoe UI,Roboto,sans-serif}",
    ".ac-panel.open{display:flex}",
    ".ac-head{padding:12px 14px;background:#12151d;font-weight:600;display:flex;",
    "justify-content:space-between;align-items:center}",
    ".ac-modes{display:flex;gap:6px;padding:8px 10px}",
    ".ac-modes button{flex:1;padding:6px;border:1px solid #2a2f3a;background:#0c0f16;",
    "color:#e6e6e6;border-radius:6px;cursor:pointer;font-size:12px}",
    ".ac-modes button.on{background:#6ea8fe;color:#04122e;font-weight:600}",
    ".ac-log{flex:1;overflow-y:auto;padding:10px;display:flex;flex-direction:column;gap:8px}",
    ".ac-msg{padding:8px 10px;border-radius:8px;font-size:14px;white-space:pre-wrap;word-break:break-word}",
    ".ac-user{background:#1d2430;align-self:flex-end;max-width:85%}",
    ".ac-bot{background:#101722;border:1px solid #223;align-self:flex-start;max-width:90%}",
    ".ac-in{display:flex;gap:6px;padding:10px;border-top:1px solid #222}",
    ".ac-in textarea{flex:1;resize:none;height:40px;border-radius:8px;border:1px solid #2a2f3a;",
    "background:#0c0f16;color:#e6e6e6;padding:8px;font-family:inherit}",
    ".ac-in button{padding:0 14px;background:#6ea8fe;color:#04122e;border:none;",
    "border-radius:8px;font-weight:600;cursor:pointer}"
  ].join("");
  document.head.appendChild(css);

  // ---- estrutura ----
  var bubble = document.createElement("button");
  bubble.className = "ac-bubble"; bubble.textContent = "\uD83D\uDCAC";

  var panel = document.createElement("div");
  panel.className = "ac-panel";
  panel.innerHTML =
    '<div class="ac-head"><span>Assistente</span><span style="cursor:pointer" data-x>\u2715</span></div>' +
    '<div class="ac-modes">' +
      '<button data-m="chat" class="on">Conversar</button>' +
      '<button data-m="build">Gerar app</button>' +
    '</div>' +
    '<div class="ac-log"></div>' +
    '<div class="ac-in"><textarea placeholder="Digite..."></textarea><button data-send>\u27A4</button></div>';

  document.body.appendChild(bubble);
  document.body.appendChild(panel);

  var log = panel.querySelector(".ac-log");
  var ta = panel.querySelector("textarea");

  bubble.onclick = function () { panel.classList.toggle("open"); };
  panel.querySelector("[data-x]").onclick = function () { panel.classList.remove("open"); };

  panel.querySelectorAll("[data-m]").forEach(function (b) {
    b.onclick = function () {
      mode = b.getAttribute("data-m");
      panel.querySelectorAll("[data-m]").forEach(function (x) { x.classList.remove("on"); });
      b.classList.add("on");
    };
  });

  function add(role, text) {
    var d = document.createElement("div");
    d.className = "ac-msg " + (role === "user" ? "ac-user" : "ac-bot");
    d.textContent = text;
    log.appendChild(d);
    log.scrollTop = log.scrollHeight;
  }

  function send() {
    var prompt = ta.value.trim();
    if (!prompt) return;
    ta.value = "";
    add("user", prompt);
    var typing = document.createElement("div");
    typing.className = "ac-msg ac-bot"; typing.textContent = "...";
    log.appendChild(typing); log.scrollTop = log.scrollHeight;

    fetch(API + "/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt: prompt, mode: mode, history: history })
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        typing.remove();
        add("bot", data.reply || "(sem resposta)");
        history.push({ role: "user", content: prompt });
        history.push({ role: "assistant", content: data.reply || "" });
      })
      .catch(function (e) { typing.remove(); add("bot", "Erro: " + e.message); });
  }

  panel.querySelector("[data-send]").onclick = send;
  ta.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
  });
})();
"""
