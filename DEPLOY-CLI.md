# Deploy por linha de comando (CLI)

Guia 100% por terminal, sem Docker e sem mexer em painel.
Rode os comandos no **Ubuntu** (bash). Peça ajuda a cada passo.

Arquitetura:

```
  SITE (Cloudflare Pages)  ── chama a API ──►  AGENTE (AWS Elastic Beanstalk)
   deploy via `wrangler`                        deploy via `eb` CLI (sem Docker)
```

---

## Parte 1 — Backend do agente na AWS (Elastic Beanstalk, sem Docker)

Pré-requisitos:
- AWS CLI logada: `aws sts get-caller-identity` deve mostrar sua conta.
- Python + pip (para instalar o `eb`).

### 1.1 Instalar a CLI do Elastic Beanstalk

```bash
pip install awsebcli --upgrade --user
eb --version        # confirma que instalou
```

### 1.2 Inicializar o app (na pasta do projeto)

```bash
cd EDITOR
eb init -p python-3.11 codeagente --region us-east-1
```

> Se der erro dizendo que a plataforma não existe, rode `eb platform list`
> e me diga o nome exato da versão Python que aparecer.

### 1.3 Criar o ambiente (sobe o servidor)

```bash
eb create codeagente-env --single --instance-type t3.small
```

Isso leva ~5 minutos. No fim, o `eb` mostra o endereço (CNAME), algo como
`codeagente-env.eba-xxxxx.us-east-1.elasticbeanstalk.com`.

### 1.4 Definir variáveis de ambiente (chaves e config)

```bash
eb setenv \
  ALLOWED_ORIGINS=https://codeagente.com,https://www.codeagente.com \
  DEFAULT_MODEL=luna \
  AWS_REGION=us-east-1
```

Adicione aqui também as chaves dos modelos que for usar, ex.:
`OPENAI_API_KEY=... GROK_API_KEY=...`

### 1.5 Liberar o Bedrock (para usar Claude/Titan via Bedrock)

O EC2 do Beanstalk usa a role `aws-elasticbeanstalk-ec2-role`. Dê a ela
permissão de Bedrock (managed policy):

```bash
aws iam attach-role-policy \
  --role-name aws-elasticbeanstalk-ec2-role \
  --policy-arn arn:aws:iam::aws:policy/AmazonBedrockFullAccess
```

### 1.6 Testar

```bash
eb status                 # mostra o CNAME e a saúde do ambiente
eb open                   # abre a URL do backend no navegador
```

Acessar a URL deve mostrar a GUI do agente. Guarde essa URL — é o seu backend.

---

## Parte 2 — Site no Cloudflare (por CLI)

```bash
# 1. Cole a URL do backend (Parte 1) em cloudflare/public/index.html
#    troque "SEU-BACKEND..." pelo endereço do Elastic Beanstalk.

# 2. Deploy do site:
cd cloudflare
npx wrangler login                 # autoriza 1x
npx wrangler pages deploy public --project-name=codeagente
```

O Wrangler devolve uma URL tipo `https://codeagente.pages.dev`.

### 2.1 Apontar o domínio codeagente.com (nameserver já está na Cloudflare)

```bash
npx wrangler pages project list     # confirma o projeto "codeagente"
# adicionar o domínio custom ao projeto Pages:
npx wrangler pages domain add codeagente.com --project-name=codeagente
```

> Como o nameserver já está na Cloudflare, o DNS é criado automaticamente.

---

## Parte 3 — Atualizações futuras

- **Backend:** dentro de `EDITOR`, rode `eb deploy` (reenvia o código).
- **Site:** rode de novo `npx wrangler pages deploy public --project-name=codeagente`.

---

## Resumo dos comandos

| Objetivo | Comando |
|----------|---------|
| Instalar eb | `pip install awsebcli --upgrade --user` |
| Iniciar app | `eb init -p python-3.11 codeagente --region us-east-1` |
| Subir backend | `eb create codeagente-env --single --instance-type t3.small` |
| Variáveis/chaves | `eb setenv CHAVE=valor ...` |
| Ver URL backend | `eb status` / `eb open` |
| Atualizar backend | `eb deploy` |
| Deploy do site | `npx wrangler pages deploy public --project-name=codeagente` |
| Domínio custom | `npx wrangler pages domain add codeagente.com --project-name=codeagente` |
