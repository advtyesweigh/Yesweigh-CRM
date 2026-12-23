#!/usr/bin/env bash
# Weekday Zoho sales + invoice line-item sync for YesWeigh CRM Dashboard/Analytics.
# Invoked by /etc/cron.d/yesweigh-crm-zoho-sales-sync — Mon–Fri Asia/Kolkata :30.
#
# Pulls invoice headers + credit notes, then fills zoho_invoice_line_items (Top SKUs).
# Does NOT restart containers, touch WhatsApp, ADMS, or Free443.
#
# Logs: /var/log/yesweigh-crm-zoho-sales-sync.log
set -euo pipefail

CRM_ROOT="${CRM_ROOT:-/opt/yesweigh-crm}"
LOG_FILE="${ZOHO_SALES_SYNC_LOG:-/var/log/yesweigh-crm-zoho-sales-sync.log}"
LOCK_FILE="${ZOHO_SALES_SYNC_LOCK:-/var/lock/yesweigh-crm-zoho-sales-sync.lock}"
CONTAINER="${ZOHO_SALES_SYNC_CONTAINER:-yesweigh-crm-api}"
LOOKBACK_DAYS="${LOOKBACK_DAYS:-21}"
ONLY_MISSING_LINES="${ONLY_MISSING_LINES:-1}"

mkdir -p "$(dirname "$LOG_FILE")" "$(dirname "$LOCK_FILE")"
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  echo "$(date -Is) skip: previous zoho sales sync still running" >>"$LOG_FILE"
  exit 0
fi

{
  echo "======== $(date -Is) zoho sales sync start ========"
  if ! docker inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null | grep -qx true; then
    echo "ERROR: container $CONTAINER is not running" >&2
    exit 1
  fi

  docker exec \
    -e LOOKBACK_DAYS="$LOOKBACK_DAYS" \
    -e ONLY_MISSING_LINES="$ONLY_MISSING_LINES" \
    -e PYTHONPATH=/app \
    -w /app \
    "$CONTAINER" \
    python -m app.sync_zoho_sales_cron

  echo "======== $(date -Is) zoho sales sync ok ========"
} >>"$LOG_FILE" 2>&1
