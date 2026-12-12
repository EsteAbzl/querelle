# À construire depuis la racine du dépôt (auth dépend de libs/common) :
#   docker build -f services/auth/Dockerfile -t querelle-auth .
FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

# Même arborescence que le dépôt : uv.lock référence ../../libs/common.
WORKDIR /app/services/auth

# Dépendances d'abord : cette couche reste en cache tant que uv.lock ne change pas.
COPY libs/common /app/libs/common
COPY services/auth/pyproject.toml services/auth/uv.lock ./
RUN uv sync --locked --no-dev

COPY services/auth .

# shortcut: uid 1000 = l'utilisateur hôte habituel sous Linux, pour lire la clé montée
# depuis secrets/ (droits 600). À revoir si la clé vient d'un vrai gestionnaire de secrets.
RUN useradd --uid 1000 --no-create-home app
USER app

ENV PATH="/app/services/auth/.venv/bin:$PATH" PYTHONUNBUFFERED=1
EXPOSE 8001
# shortcut: migrations au démarrage, correct tant qu'il n'y a qu'une instance d'auth.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8001"]
