import secrets

from authlib.integrations.starlette_client import OAuth, StarletteOAuth2App

from app.config import settings

# Adresses fixes de Google : rien à télécharger avant de rediriger l'utilisateur.
GOOGLE_ENDPOINTS = {
    "authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
    "access_token_url": "https://oauth2.googleapis.com/token",
    "jwks_uri": "https://www.googleapis.com/oauth2/v3/certs",
    "issuer": "https://accounts.google.com",
}

# Signe le cookie qui garde state et nonce pendant la connexion Google (quelques secondes).
# shortcut: clé tirée au démarrage, une connexion en cours échoue si auth redémarre ou s'il
# y a plusieurs instances ; passer à une variable SESSION_SECRET partagée si on en ajoute.
SESSION_SECRET = secrets.token_urlsafe(32)


def is_configured() -> bool:
    return bool(settings.google_client_id)


def google() -> StarletteOAuth2App:
    """Client Google d'Authlib : génère et vérifie state et nonce, échange le code."""
    oauth = OAuth()
    return oauth.register(
        "google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret.get_secret_value(),
        # openid seulement : on ne garde que l'identifiant Google, ni e-mail ni nom.
        # timeout : Google lent ne doit pas bloquer auth (arc42 §8.3).
        client_kwargs={"scope": "openid", "timeout": 2},
        **GOOGLE_ENDPOINTS,
    )
