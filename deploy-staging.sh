#!/usr/bin/env bash
# ============================================================
# GED LIRAH — Deploy STAGING
# Repo : /opt/stacks/gedlira-staging
# Branche : staging
#
# Ce script :
# - récupère le dernier code de origin/staging
# - rebuild les images
# - recrée les conteneurs
# - affiche l'état final
# ============================================================

set -euo pipefail

echo "==> [STAGING] cd /opt/stacks/gedlira"
cd /opt/stacks/gedlira-staging

echo "==> [STAGING] git fetch --all"
git fetch --all

echo "==> [STAGING] reset hard vers origin/main"
git reset --hard origin/staging

echo "==> [STAGING] build + up"
docker compose up -d --build

echo "==> [STAGING] status containers"
docker compose ps

echo "==> [STAGING] health local backend (si dispo)"
curl -s http://127.0.0.1:9101/api/health || true

echo "✅ [STAGING] Deploy terminé."
