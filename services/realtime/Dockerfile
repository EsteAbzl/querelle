# Image du service realtime. Construite depuis la racine du dépôt (contexte « . »)
# car realtime dépend de libs/common :
#   docker compose build realtime
FROM python:3.14-slim

# uv installe exactement les versions de uv.lock.
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /app/services/realtime

# Dépendances d'abord : cette couche reste en cache tant que le lock ne change pas.
COPY libs/common /app/libs/common
COPY services/realtime/pyproject.toml services/realtime/uv.lock ./
RUN uv sync --locked --no-dev

COPY services/realtime/app ./app

# Pas de root dans le conteneur.
RUN useradd --system --no-create-home realtime
USER realtime

ENV PATH="/app/services/realtime/.venv/bin:$PATH"
EXPOSE 8004
# Forme « exec » : uvicorn reçoit directement le signal d'arrêt de Docker
# et ferme proprement les WebSockets (code 1001).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8004"]
