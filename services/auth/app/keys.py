import hashlib
from functools import cache

from cryptography.hazmat.primitives import serialization

from app.config import settings


@cache
def private_key():
    return serialization.load_pem_private_key(
        settings.jwt_private_key_file.read_bytes(), password=None
    )


@cache
def key_id() -> str:
    """Empreinte de la clé publique : change d'elle-même si on change de clé."""
    public_der = private_key().public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return hashlib.sha256(public_der).hexdigest()[:16]
