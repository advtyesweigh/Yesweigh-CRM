"""Pending media confirm binding + paced hours parsing (no DB)."""
from __future__ import annotations

from app.ai.service import (
    _audience_uid_from_clarify,
    _campaign_status_override,
    _dealer_contact_list_args,
    _extract_pending_dealer_finder,
    _extract_pending_dealer_finder_import,
    _extract_pending_media_campaign,
    _extract_state_label_from_text,
    _google_statewide_dealer_finder_args,
    _is_dealer_finder_reject,
    _is_user_confirm,
    _latest_assistant_confirm_kind,
    _mentions_google_discovery,
    _paced_media_started_reply,
    _parse_media_campaign_command,
)
from app.paced_media_batch import parse_total_hours


def test_is_user_confirm_phrases():
    assert _is_user_confirm("confirm")
    assert _is_user_confirm("Yes")
    assert _is_user_confirm("go ahead")
    assert _is_user_confirm("start now")
    assert not _is_user_confirm("confirm with caption hello")
    assert not _is_user_confirm("Send media UID 1000")


def test_extract_pending_media_from_assistant_summary():
    history = [
        {
            "role": "assistant",
            "content": (
                "- **FROM:** Visakh\n"
                "- **TO:** 401 recipients in Audience 12 (**Leads Kerala**)\n"
                "- **MEDIA:** UID 1000 (**GATC RAM**, video, ~30.1 MB)\n"
                "- **WINDOW:** Paced over **36 hours** (background worker)\n\n"
                "Please confirm if you want me to start this campaign now."
            ),
        }
    ]
    pending = _extract_pending_media_campaign(history)
    assert pending is not None
    assert pending["uid"] == 1000
    assert pending["audience_uid"] == 12
    assert pending["total_hours"] == 36
    assert "Visakh" in pending["from_agent_name"]


def test_parse_total_hours_keeps_36():
    assert parse_total_hours({"total_hours": 36}) == 36
    assert parse_total_hours({"total_hours": 24}) == 24
    assert parse_total_hours({"total_hours": 48}) == 48
    assert parse_total_hours({"total_hours": 30}) == 30
    assert parse_total_hours({"total_hours": 6}) == 24
    assert parse_total_hours({}) is None


def test_paced_started_reply_not_completed():
    reply = _paced_media_started_reply(
        {
            "total_hours": 36,
            "recipient_count": 401,
            "from_employee_name": "Visakh",
            "media_title": "GATC RAM",
            "campaign_run_id": 9,
        }
    )
    assert "started" in reply.lower()
    assert "running" in reply.lower()
    assert "completed" not in reply.lower()
    assert "Report #9" in reply


def test_campaign_status_override_from_tool_results():
    tools = [
        {
            "ok": True,
            "tool": "send_whatsapp_media_batch",
            "result": {
                "paced": True,
                "scheduled": True,
                "total_hours": 36,
                "recipient_count": 401,
                "from_employee_name": "Visakh",
                "media_title": "GATC RAM",
                "campaign_run_id": 12,
            },
        }
    ]
    out = _campaign_status_override(tools)
    assert out is not None
    assert "running" in out.lower()
    assert "job completed" not in out.lower()


def test_extract_pending_media_screenshot_format():
    """Match the AI Agent confirm card wording from production screenshots."""
    history = [
        {
            "role": "assistant",
            "content": (
                "Here's the campaign plan:\n\n"
                "- **FROM:** Visakh\n"
                "- **TO:** Audience 12 (Leads Kerala) — 401 live recipients\n"
                "- **MEDIA:** UID 1000 (GATC RAM video, 30.1 MB)\n"
                "- **WINDOW:** 36 hours (paced background send with human-like random gaps)\n\n"
                "Please confirm if you want me to proceed."
            ),
        }
    ]
    pending = _extract_pending_media_campaign(history)
    assert pending is not None
    assert pending["uid"] == 1000
    assert pending["audience_uid"] == 12
    assert pending["total_hours"] == 36
    assert "Visakh" in pending["from_agent_name"]


def test_campaign_word_does_not_mean_madhya_pradesh():
    """Regression: compact 'mp' inside 'campaign' must not resolve to Madhya Pradesh."""
    cmd = (
        "run a campaign audinece 11 ,media 1053 from vishak number , "
        "per day messge limit in 24 hours 200  number"
    )
    assert _extract_state_label_from_text(cmd) == ""
    assert _dealer_contact_list_args(cmd) is None


def test_parse_media_campaign_command_typo_audinece():
    cmd = (
        "run a campaign audinece 11 ,media 1053 from vishak number , "
        "per day messge limit in 24 hours 200  number"
    )
    parsed = _parse_media_campaign_command(cmd)
    assert parsed is not None
    assert parsed["uid"] == 1053
    assert parsed["audience_uid"] == 11
    assert parsed["total_hours"] == 24
    assert parsed["from_agent_name"] == "Visakh"
    assert parsed.get("max_recipients") == 200


def test_mp_word_boundary_still_resolves():
    assert _extract_state_label_from_text("dealers in MP whatsapp numbers") == "Madhya Pradesh"
    contact = _dealer_contact_list_args("all Madhya Pradesh dealers WhatsApp numbers")
    assert contact is not None
    assert contact["state"] == "Madhya Pradesh"


def test_not_madhyapradesh_clears_state_and_reject():
    assert _extract_state_label_from_text("not madhyapradesh") == ""
    assert _extract_state_label_from_text("not Madhya Pradesh") == ""
    assert _is_dealer_finder_reject("not madhyapradesh")
    assert _is_dealer_finder_reject("cancel")
    assert not _is_dealer_finder_reject("yes")
    hist = [
        {
            "role": "assistant",
            "content": (
                "Start full Dealer Finder for Madhya Pradesh "
                "(all districts -> cities x categories)? This uses Google Places "
                "(API cost). Reply yes to start."
            ),
        }
    ]
    assert _extract_pending_dealer_finder(hist) is not None
    # Sticky history must NOT re-trigger Places for a reject / clarify.
    sticky = " ".join(str(h["content"]) for h in hist)
    assert (
        _google_statewide_dealer_finder_args("not madhyapradesh", context=sticky)
        is None
    )
    assert _dealer_contact_list_args("not madhyapradesh", context=sticky) is None


def test_audience_11_kerala_is_uid_not_places():
    assert _audience_uid_from_clarify("11 = kerala dealers") == 11
    assert _audience_uid_from_clarify("audience 11") == 11
    sticky = (
        "Start full Dealer Finder for Madhya Pradesh? Google Places. Reply yes to start."
    )
    assert (
        _google_statewide_dealer_finder_args("11 = kerala dealers", context=sticky)
        is None
    )
    assert _dealer_contact_list_args("11 = kerala dealers", context=sticky) is None
    # Full campaign command is not a bare audience clarify.
    cmd = (
        "run a campaign audinece 11 ,media 1053 from vishak number , "
        "per day messge limit in 24 hours 200 number"
    )
    assert _audience_uid_from_clarify(cmd) is None


def test_not_google_places_card_copy_is_not_discovery():
    assert not _mentions_google_discovery(
        "Existing CRM contacts (not Google Places) | Phone / WhatsApp"
    )
    assert _mentions_google_discovery(
        "find weighing scale dealers tamilnadu from google"
    )


def test_parse_similar_future_variants():
    a = _parse_media_campaign_command(
        "send media 1000 to audience 12 from Visakh, 36 hours"
    )
    assert a and a["uid"] == 1000 and a["audience_uid"] == 12 and a["total_hours"] == 36
    b = _parse_media_campaign_command(
        "run campaign audience 11 media 1053 via vizag, daily limit 200"
    )
    assert b and b["uid"] == 1053 and b["audience_uid"] == 11
    assert b["from_agent_name"] == "Visakh"
    assert b.get("max_recipients") == 200


def test_media_confirm_beats_sticky_dealer_finder():
    """Regression: confirm after media plan must not re-fire older Places prompts."""
    history = [
        {
            "role": "assistant",
            "content": (
                "Start full Dealer Finder for Keralam (all districts → cities × categories)? "
                "This uses Google Places (API cost). Reply yes to start — I will show the "
                "full results table here in chat when the scan finishes."
            ),
        },
        {
            "role": "user",
            "content": (
                "run a campaign audinece 11 ,media 1053 from vishak number , "
                "per day messge limit in 24 hours 200  number"
            ),
        },
        {
            "role": "assistant",
            "content": (
                "Here's the campaign plan:\n\n"
                "- **FROM:** Visakh B\n"
                "- **TO:** 167 recipients in Audience 11 (Dealer Kerala) (capped at 200)\n"
                "- **MEDIA:** UID 1053 (Mini Chottu)\n"
                "- **WINDOW:** Paced over **24 hours** (background worker)\n\n"
                "Reply **confirm** to start this campaign (nothing sent yet)."
            ),
        },
    ]
    assert _latest_assistant_confirm_kind(history) == "media"
    assert _extract_pending_dealer_finder(history) is None
    assert _extract_pending_dealer_finder_import(history) is None
    pending = _extract_pending_media_campaign(history)
    assert pending is not None
    assert pending["uid"] == 1053
    assert pending["audience_uid"] == 11
    assert pending["total_hours"] == 24
    assert pending.get("max_recipients") == 200
    assert "Visakh" in (pending.get("from_agent_name") or "")
