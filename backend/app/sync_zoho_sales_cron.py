"""Hourly Zoho sales + invoice line-item sync for Dashboard / Analytics Top SKUs.

Usage (API container):
  python -m app.sync_zoho_sales_cron
  LOOKBACK_DAYS=21 python -m app.sync_zoho_sales_cron
  ONLY_MISSING_LINES=0 python -m app.sync_zoho_sales_cron   # refresh all lines in window

Safe for cron: flock externally; does not touch WhatsApp / ADMS / Free443.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db import SessionLocal
from app.models import ZohoIntegration
from app import zoho_service as zs


def _ist_today() -> str:
    return zs.today_kolkata_iso()


def _lookback_start(days: int) -> str:
    end = datetime.fromisoformat(_ist_today())
    return (end - timedelta(days=max(1, days))).date().isoformat()


async def run() -> dict:
    lookback = int(os.environ.get("LOOKBACK_DAYS", "21") or "21")
    only_missing = (os.environ.get("ONLY_MISSING_LINES", "1") or "1").strip() not in {
        "0",
        "false",
        "False",
        "no",
        "NO",
    }
    date_from = (os.environ.get("DATE_FROM") or "").strip() or _lookback_start(lookback)
    date_to = (os.environ.get("DATE_TO") or "").strip() or _ist_today()

    async with SessionLocal() as db:
        integ = (
            await db.execute(select(ZohoIntegration).order_by(ZohoIntegration.id.asc()).limit(1))
        ).scalar_one_or_none()
        if not integ or not integ.zoho_org_id:
            raise SystemExit("Zoho integration not connected / org not selected")

        await zs.ensure_valid_access_token(db, integ)
        await db.commit()

        counts = await zs.sync_sales_range(
            db,
            integ,
            date_from=date_from,
            date_to=date_to,
            include_line_items=True,
            line_items_only_missing=only_missing,
        )
        integ.last_sync_at = datetime.now(timezone.utc)
        integ.last_sync_status = "ok"
        integ.last_sync_error = ""
        integ.connection_status = "connected"
        await db.commit()

    return {
        "ok": True,
        "date_from": date_from,
        "date_to": date_to,
        "lookback_days": lookback,
        "only_missing_lines": only_missing,
        **{k: counts.get(k) for k in (
            "invoices",
            "credit_notes",
            "invoice_pages",
            "credit_note_pages",
            "line_item_candidates",
            "line_items_fetched",
            "lines_upserted",
            "line_item_errors",
        )},
    }


def main() -> None:
    try:
        result = asyncio.run(run())
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(exc)}), flush=True)
        raise SystemExit(1) from exc
    print(json.dumps(result, default=str), flush=True)


if __name__ == "__main__":
    main()
