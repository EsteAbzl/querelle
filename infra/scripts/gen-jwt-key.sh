#!/bin/bash
# Crée la clé privée qui signe les JWT. Ne remplace jamais une clé existante.
set -euo pipefail

cd "$(dirname "$0")/../.."
key=secrets/jwt-private.pem

if [ -e "$key" ]; then
  echo "La clé existe déjà : $key"
  exit 0
fi

umask 077 # lisible seulement par son propriétaire
mkdir -p secrets
# Fichier temporaire : pas de clé incomplète si openssl échoue.
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$key.tmp.key"
mv "$key.tmp.key" "$key"
echo "Clé créée : $key"
