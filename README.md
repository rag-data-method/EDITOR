# Agente Copiloto

Um agente estilo copiloto com **skills** para criar sites, apps de celular e mexer no backend.
Usa um **roteador multi-modelo** (Amazon Bedrock + OpenAI + APIs compatíveis como Grok/Kimi/GLM),
onde você registra cada modelo por um apelido (`terra`, `sol`, `luna`, `gpt64`, `grok`, `kimi`, `glm5`...).

## Dois modos

- **Modo A — Conversar:** chat direto com o copiloto (dúvidas, arquitetura, código).
- **Modo B — Gerar app:** o agente escolhe a skill certa e gera os arquivos do app.

## Estrutura

```
copilot-agent/
├── models.yaml            # registro dos seus modelos (apelido -> provedor)
├── .env.example           # chaves/config (copie para .env)
├── requirements.txt
├── run.py                 # sobe o servidor local
├── generated/             # apps gerados vão pra cá
└── src/
    ├── agent/
    │   ├── config.py      # configuração central
    │   ├── models.py      # ROTEADOR multi-modelo (Bedrock/OpenAI/compat)
    │   └── core.py        # núcleo do agente (chat + roteamento de skills)
    ├── skills/
    │   ├── base.py        # classe base Skill + registro
    │   ├── web_site.py    # skill: criar_site
    │   ├── mobile_app.py  # skill: criar_app_mobile
    │   └── backend.py     # skill: mexer_backend
    └── server/
        └── app.py         # API FastAPI + GUI web
```

## Duas formas de rodar

Existe **uma base de código só**, que roda de duas maneiras:

### 1) No seu PC (local)

```bash
pip install -r requirements.txt
cp .env.example .env      # preencha só os modelos que for usar
python run.py
# abra http://localhost:8000
```

### 2) Online / na nuvem (Docker)

Empacotado em container, roda em qualquer host (AWS App Runner, ECS Fargate, etc.)
— e também na sua máquina, se preferir usar Docker:

```bash
# localmente com Docker:
cp .env.example .env
docker compose up --build
# abra http://localhost:8000
```

## Deploy na AWS (ver em produção)

### Caminho A — App Runner via GitHub (mais fácil, recomendado)

1. Suba este projeto para um repositório no GitHub.
2. No console da AWS: **App Runner → Create service → Source code repository**.
3. Conecte o GitHub e escolha o repo/branch. O App Runner detecta o
   `apprunner.yaml` (na raiz) e builda sozinho.
4. Em **Environment variables**, adicione as chaves que for usar
   (`OPENAI_API_KEY`, `GROK_API_KEY`, etc.).
5. Em **Security → Instance role**, anexe uma role com a policy
   [`deploy/bedrock-instance-role-policy.json`](deploy/bedrock-instance-role-policy.json)
   (permite `bedrock:InvokeModel` — assim o Bedrock funciona sem chave).
6. Create. Em alguns minutos o App Runner te dá uma **URL pública https** — é o seu "prod".

### Caminho B — Docker + ECR (controle total)

Com AWS CLI e Docker configurados na sua máquina:

```bash
./deploy/deploy-ecr-apprunner.sh
```

O script builda a imagem, envia pro **ECR** e mostra como apontar o App Runner
(ou ECS) para ela.

## Integrar no seu site (widget)

O agente serve um widget de chat embutível. No seu site (ex.: hospedado no
**Cloudflare Pages**), cole **uma linha**, trocando pela URL do seu backend:

```html
<script
  src="https://SEU-BACKEND.us-east-1.elasticbeanstalk.com/embed.js"
  data-agent-url="https://SEU-BACKEND.us-east-1.elasticbeanstalk.com"></script>
```

Isso injeta um balão de chat flutuante. Exemplos:
[`examples/site-com-widget.html`](examples/site-com-widget.html) e
[`cloudflare/public/index.html`](cloudflare/public/index.html).

> O backend libera CORS via `ALLOWED_ORIGINS` (padrão `*`; em produção,
> coloque só o domínio do seu site).

## Deploy pelo GitHub (recomendado)

Não quer instalar nada na sua máquina? O **GitHub Actions** builda e publica
tudo na nuvem: backend na AWS (App Runner) e site no Cloudflare Pages.
Basta cadastrar os secrets e rodar os workflows. Veja
[`DEPLOY-GITHUB.md`](DEPLOY-GITHUB.md).

## Deploy 100% por linha de comando (alternativa)

Prefere CLI? Siga [`DEPLOY-CLI.md`](DEPLOY-CLI.md):
site no Cloudflare via `wrangler` e backend na AWS via `eb` CLI.

## Como registrar seus modelos

Edite `models.yaml`. Cada modelo tem um **apelido**, um **provider**
(`bedrock`, `openai` ou `openai_compat`) e uma lista de **roles**
(`code`, `reasoning`, `long`, `general`). O agente usa as roles para
escolher automaticamente o melhor modelo por tarefa, com fallback.

## Como adicionar uma nova skill

1. Crie `src/skills/minha_skill.py` herdando de `Skill`.
2. Defina `name`, `description`, `preferred_role` e implemente `run(ctx)`.
3. Chame `registry.register(MinhaSkill())` no fim do arquivo.
4. Importe-a em `src/skills/__init__.py`.

## Próximos passos (deploy AWS)

- Empacotar o servidor em container (ECS/Fargate) ou expor via API Gateway + Lambda.
- Guardar chaves no AWS Secrets Manager em vez do `.env`.
- Usar credenciais IAM/role da própria AWS para o Bedrock (sem chave no arquivo).
