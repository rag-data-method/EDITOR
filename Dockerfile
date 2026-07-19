# Imagem para rodar o Agente Copiloto ONLINE (nuvem) ou local via Docker.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Instala dependências primeiro (melhor cache de build).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia o código.
COPY . .

# A nuvem (App Runner/ECS) injeta a porta via env PORT; padrão 8000.
ENV PORT=8000
EXPOSE 8000

# Sobe o servidor. Sem --reload em produção.
CMD ["sh", "-c", "uvicorn src.server.app:app --host 0.0.0.0 --port ${PORT}"]
