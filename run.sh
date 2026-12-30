#!/bin/bash
set -e

OPTIONS=/data/options.json

export AI_TASK_ENTITY_DOCUMENT="$(jq -r '.ai_task_entity_document // ""' "$OPTIONS")"
export AI_TASK_ENTITY_METER="$(jq -r '.ai_task_entity_meter // ""' "$OPTIONS")"
export CALENDAR_ENTITY="$(jq -r '.calendar_entity // "calendar.dokumentum_teendok"' "$OPTIONS")"
export APP_BASE_URL="$(jq -r '.app_base_url // ""' "$OPTIONS")"

# Inside a Home Assistant add-on, the Supervisor proxies the Core API and
# provides a token automatically - but only if the add-on's config.yaml has
# homeassistant_api: true (confirmed live: without it, this returns 401 even
# with a correct-looking token).
export HA_URL="http://supervisor/core"
export HA_TOKEN="$SUPERVISOR_TOKEN"

# /data is the add-on's own persistent storage (included in HA backups).
# /media is only available because config.yaml requests "media:rw".
export DATA_DIR=/data
export MEDIA_DIR=/media/documenthandling
export MEDIA_SOURCE_PREFIX="media-source://media_source/local/documenthandling"

mkdir -p "$MEDIA_DIR"

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
