# Deploy pelo GitHub (recomendado)

O GitHub Actions faz TUDO na nuvem. Você não precisa de `aws`, `eb`, `docker`
nem `wrangler` instalados. Só cadastra umas chaves e roda os workflows.

Existem 2 workflows:
- **Deploy backend (AWS App Runner)** — `.github/workflows/deploy-backend.yml`
- **Deploy site (Cloudflare Pages)** — `.github/workflows/deploy-frontend.yml`

---

## 1) Cadastrar os "secrets" e "variables" no GitHub

No repositório: **Settings → Secrets and variables → Actions**.

### Secrets (aba "Secrets")

| Nome | O que é | De onde tirar |
|------|---------|---------------|
| `AWS_ACCESS_KEY_ID` | sua chave AWS (`AKIA...`) | do seu `~/.aws/credentials` |
| `AWS_SECRET_ACCESS_KEY` | o segredo da chave | do seu `~/.aws/credentials` |
| `CLOUDFLARE_API_TOKEN` | token da API do Cloudflare | Cloudflare → My Profile → API Tokens → Create Token (permissão "Cloudflare Pages: Edit") |
| `CLOUDFLARE_ACCOUNT_ID` | ID da sua conta Cloudflare | Cloudflare → visão geral da conta |

### Variables (aba "Variables")

| Nome | O que é | Quando definir |
|------|---------|----------------|
| `BACKEND_URL` | URL pública do backend | **depois** que o backend subir (Passo 2) |

---

## 2) Rodar o backend (AWS)

Em **Actions → "Deploy backend (AWS App Runner)" → Run workflow**.

Ele builda a imagem, cria as roles IAM, cria o serviço no App Runner e, no
final, mostra a **URL do backend** no resumo da execução
(algo como `https://xxxxx.us-east-1.awsapprunner.com`).

Copie essa URL e cadastre em **Variables → `BACKEND_URL`**.

> Requer que o usuário AWS tenha permissão para IAM, ECR e App Runner.
> Se algum passo falhar por permissão, o log diz exatamente o quê — me manda.

---

## 3) Rodar o site (Cloudflare)

Em **Actions → "Deploy site (Cloudflare Pages)" → Run workflow**.

Ele injeta a `BACKEND_URL` no site e publica no Cloudflare Pages.
No fim, o log mostra a URL (ex.: `https://codeagente.pages.dev`).

### Apontar o domínio codeagente.com

Como o nameserver já está na Cloudflare: no projeto Pages `codeagente`, em
**Custom domains**, adicione `codeagente.com`. O DNS é criado sozinho.

---

## 4) Atualizações futuras

Toda vez que você (ou eu) empurrar mudanças para a branch `main`, os workflows
rodam sozinhos e atualizam backend e site. Sem comando manual.

---

## Segurança

- Os secrets do GitHub ficam **criptografados** — pode colar ali com segurança.
- Nunca cole chaves/segredos em chat ou em arquivos do código.
- Depois de tudo no ar, troque `ALLOWED_ORIGINS` de `*` para
  `https://codeagente.com` (no workflow do backend) e rode de novo.
