#!/bin/bash
# Exécuté une seule fois, quand le volume pgdata est vide.
# Une base et un utilisateur par service (ADR-0007).
set -euo pipefail

create_database() {
  local user=$1 database=$2 password=$3
  psql -v ON_ERROR_STOP=1 -U postgres -v user="$user" -v database="$database" -v password="$password" <<'SQL'
CREATE ROLE :"user" LOGIN PASSWORD :'password';
CREATE DATABASE :"database" OWNER :"user";
REVOKE CONNECT ON DATABASE :"database" FROM PUBLIC;
SQL
}

create_database auth auth_db "$AUTH_DB_PASSWORD"

# Base vide réservée aux tests automatiques d'auth.
psql -v ON_ERROR_STOP=1 -U postgres -c 'CREATE DATABASE auth_test_db OWNER auth' \
  -c 'REVOKE CONNECT ON DATABASE auth_test_db FROM PUBLIC'
