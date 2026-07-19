# Deploy por linha de comando (CLI)

Guia sem mexer em painel. Você roda os comandos; peça ajuda a cada passo.

Arquitetura:

```
  SITE (Cloudflare Pages)  ── chama a API ──►  AGENTE (AWS App Runner)
   deploy via `wrangler`                        deploy via AWS CLI / script
```

---

## Parte 1 — Backend do agente na AWS (por CLI)

Pré-requisitos na sua máquina:
- AWS CLI instalada e logada: `aws configure`
- Docker rodando

Passos:

```bash
# 1. Na raiz do projeto, rode o script pronto:
./deploy/deploy-ecr-apprunner.sh
```

O script faz: cria o repositório no ECR, builda a imagem e envia.
No fim ele mostra a imagem (ex.: `...dkr.ecr.us-east-1.amazonaws.com/agente-copiloto:latest`).

Depois, crie o serviço do App Runner apontando pra essa imagem — também por CLI:

```bash
aws apprunner create-service \
  --service-name agente-copiloto \
  --source-configuration '{
    "ImageRepository": {
      "ImageIdentifier": "<CONTA>.dkr.ecr.us-east-1.amazonaws.com/agente-copiloto:latest",
      "ImageRepositoryType": "ECR",
      "ImageConfiguration": { "Port": "8000" }
    },
    "AutoDeploymentsEnabled": true
  }' \
  --region us-east-1
```

Pegue a URL pública do serviço:

```bash
aws apprunner list-services --region us-east-1
# guarde o "ServiceUrl" -> ex.: https://xxxx.us-east-1.awsapprunner.com
```

> Para o Bedrock funcionar sem chave, anexe a instance role com a policy
> `deploy/bedrock-instance-role-policy.json`. As chaves de OpenAI/Grok/etc.
> entram como variáveis de ambiente do serviço.

---

## Parte 2 — Site no Cloudflare (por CLI)

Pré-requisitos:
- Node.js instalado (vem com `npx`).

Passos:

```bash
# 1. Cole a URL do backend (Parte 1) no arquivo do site:
#    cloudflare/public/index.html  -> troque "SEU-BACKEND..." pela ServiceUrl da AWS.

# 2. Entre na pasta do site e faça deploy:
cd cloudflare
npx wrangler login                 # abre o navegador só 1x para autorizar
npx wrangler pages deploy public --project-name=meu-assistente
```

No fim, o Wrangler te dá uma **URL do site** (ex.: `https://meu-assistente.pages.dev`).
Pronto: abra essa URL e o balão do assistente já conversa com o agente na AWS.

---

## Parte 3 — Travar o CORS (recomendado depois de testar)

Por padrão o backend aceita qualquer origem (`ALLOWED_ORIGINS=*`).
Depois que souber a URL do site, restrinja — só o seu site chama a API:

```bash
# variável de ambiente no serviço do App Runner:
ALLOWED_ORIGINS=https://meu-assistente.pages.dev
```

---

## Resumo dos comandos

| Objetivo | Comando |
|----------|---------|
| Backend build+push | `./deploy/deploy-ecr-apprunner.sh` |
| Criar serviço AWS | `aws apprunner create-service ...` |
| Ver URL do backend | `aws apprunner list-services` |
| Login Cloudflare | `npx wrangler login` |
| Deploy do site | `npx wrangler pages deploy public --project-name=meu-assistente` |
