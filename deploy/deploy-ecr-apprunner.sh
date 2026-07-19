#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Deploy ALTERNATIVO (controle total): builda a imagem Docker, envia para o
# ECR e cria/atualiza um serviço no App Runner apontando para a imagem.
#
# Pré-requisitos NA SUA MÁQUINA:
#   - AWS CLI configurada (aws configure) com uma conta que possa criar
#     ECR + App Runner + IAM.
#   - Docker rodando.
#
# Uso:
#   ./deploy/deploy-ecr-apprunner.sh
# ---------------------------------------------------------------------------
set -euo pipefail

# ===== Ajuste estas variáveis =====
AWS_REGION="${AWS_REGION:-us-east-1}"
APP_NAME="agente-copiloto"
# ==================================

ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
ECR_REPO="${ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${APP_NAME}"

echo ">> Conta AWS: ${ACCOUNT_ID} | Região: ${AWS_REGION}"

# 1) Cria o repositório ECR (ignora erro se já existir).
aws ecr describe-repositories --repository-names "${APP_NAME}" --region "${AWS_REGION}" >/dev/null 2>&1 \
  || aws ecr create-repository --repository-name "${APP_NAME}" --region "${AWS_REGION}" >/dev/null

# 2) Login no ECR.
aws ecr get-login-password --region "${AWS_REGION}" \
  | docker login --username AWS --password-stdin "${ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

# 3) Build + push da imagem.
docker build -t "${APP_NAME}:latest" .
docker tag "${APP_NAME}:latest" "${ECR_REPO}:latest"
docker push "${ECR_REPO}:latest"

echo ""
echo ">> Imagem enviada: ${ECR_REPO}:latest"
echo ">> Agora crie o serviço no App Runner apontando para essa imagem:"
echo "   Console -> App Runner -> Create service -> Container registry -> ${ECR_REPO}:latest"
echo "   Porta: 8000 | Lembre de anexar a instance role com a policy de Bedrock."
