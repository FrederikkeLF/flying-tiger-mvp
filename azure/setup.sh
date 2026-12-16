#!/usr/bin/env bash
# Starter MVP'en på en Azure-server. Køres fra projektets rodmappe:
#   bash azure/setup.sh <dns-navn>   fx flyingtiger-mvp-12345.germanywestcentral.cloudapp.azure.com
set -euo pipefail
SITE="${1:?Angiv serverens DNS-navn}"
if [ ! -f .env ]; then
  gen() { openssl rand -base64 24 | tr -d '/+=' ; }
  cat > .env <<ENV
MYSQL_DATABASE=flying_tiger
MYSQL_USER=flying_tiger_app
MYSQL_PASSWORD=$(gen)
MYSQL_ROOT_PASSWORD=$(gen)
DB_HOST=127.0.0.1
DB_PORT=3307
AX_API_URL=http://127.0.0.1:8004
PRODUCT_TOOL_API_URL=http://127.0.0.1:8005
REVIEW_USERNAME=reviewer
REVIEW_PASSWORD=$(gen)
SITE_ADDRESS=$SITE
ENV
  chmod 600 .env
  echo ".env oprettet med nye tilfældige adgangskoder (se med: grep REVIEW .env)"
fi
docker compose -f docker-compose.yml -f azure/docker-compose.azure.yml up -d --build --wait
docker compose -f docker-compose.yml -f azure/docker-compose.azure.yml ps
echo "Klar: https://$SITE/docs"
