# Image du service chat. Construite depuis la racine du dépôt (contexte « . »)
# car chat dépend de libs/common :
#   docker compose build chat
FROM python:3.14-slim

# uv installe exactement les versions de uv.lock.
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

# Même arborescence que le dépôt : uv.lock référence ../../libs/common.
WORKDIR /app/services/chat

# Dépendances d'abord : cette couche reste en cache tant que le lock ne change pas.
COPY libs/common /app/libs/common
COPY services/chat/pyproject.toml services/chat/uv.lock ./
RUN uv sync --locked --no-dev

COPY services/chat/alembic.ini ./
COPY services/chat/migrations ./migrations
COPY services/chat/app ./app

# Pas de root dans le conteneur.
RUN useradd --system --no-create-home chat
USER chat

ENV PATH="/app/services/chat/.venv/bin:$PATH"
EXPOSE 8002
# shortcut: migrations au démarrage, correct tant qu'il n'y a qu'une instance de chat.
# exec : uvicorn remplace le shell et reçoit directement le signal d'arrêt de Docker.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8002"]
