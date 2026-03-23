#!/usr/bin/env bash
# ============================================================
# renew.sh - Renouvellement Let's Encrypt + reload Nginx
# Domaine : gedlirah.fr
#
# Problème résolu :
# - On NE peut PAS utiliser "docker exec" dans --deploy-hook
#   car le deploy-hook s'exécute DANS le conteneur certbot
#   où "docker" n'existe pas.
#
# Solution :
# - On exécute certbot renew dans un conteneur one-shot
# - On capture la sortie
# - Si un renouvellement a eu lieu, on reload nginx depuis le VPS
# ============================================================

set -euo pipefail

# ------------------------------------------------------------
# Dossiers persistants sur le VPS
# ------------------------------------------------------------
LE_CONF_DIR="/opt/data/letsencrypt/conf"
LE_WEBROOT="/opt/data/letsencrypt/www"

# ------------------------------------------------------------
# Nom du conteneur Nginx (docker-compose)
# ------------------------------------------------------------
NGINX_CONTAINER="ged_nginx"

# ------------------------------------------------------------
# Fichier log (utilisé par cron)
# ------------------------------------------------------------
LOG_PREFIX="[renew]"

echo "${LOG_PREFIX} Starting at $(date -Is)"

# ------------------------------------------------------------
# On lance certbot renew et on capture la sortie
# - certbot renew ne fait rien si pas nécessaire
# - webroot: /var/www/certbot (volume partagé avec nginx)
# ------------------------------------------------------------
CERTBOT_OUTPUT="$(
  docker run --rm \
    -v "${LE_CONF_DIR}:/etc/letsencrypt" \
    -v "${LE_WEBROOT}:/var/www/certbot" \
    certbot/certbot:latest renew \
    --webroot -w /var/www/certbot \
    2>&1
)"

# Affiche la sortie certbot dans les logs
echo "${CERTBOT_OUTPUT}"

# ------------------------------------------------------------
# Détection d'un renouvellement
# ------------------------------------------------------------
# Quand rien n'a été renouvelé, certbot affiche souvent :
# "No renewals were attempted."
#
# Quand un renouvellement a eu lieu, il affiche des lignes du type :
# "Congratulations, all renewals succeeded."
#
# On fait simple et robuste :
# - si on NE trouve PAS "No renewals were attempted", alors
#   on recharge nginx (au pire, reload inutile mais safe).
# ------------------------------------------------------------
if echo "${CERTBOT_OUTPUT}" | grep -q "No renewals were attempted"; then
  echo "${LOG_PREFIX} No renewal needed -> no nginx reload"
else
  echo "${LOG_PREFIX} Renewal happened (or status unclear) -> reloading nginx"
  docker exec "${NGINX_CONTAINER}" nginx -s reload
  echo "${LOG_PREFIX} Nginx reloaded"
fi

echo "${LOG_PREFIX} Done at $(date -Is)"
