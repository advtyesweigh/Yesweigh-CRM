import json

from app.ai.whatsapp_send_guards import (
    filter_recipients_excluding_unregistered,
    unregistered_keys_from_runs,
)


def _runs(*items):
    return [json.dumps(list(run)) for run in items]


def test_previous_not_registered_is_excluded():
    keys = unregistered_keys_from_runs(
        _runs([{"to_phone": "919486522102", "status": "failed", "error": "number +919486522102 is not registered on WhatsApp"}])
    )
    assert keys == {"9486522102"}
    allowed, excluded = filter_recipients_excluding_unregistered(
        [
            {"to_phone": "+91 94865 22102", "customer_name": "A"},
            {"to_phone": "919999999999", "customer_name": "B"},
        ],
        unregistered_phone_keys=keys,
    )
    assert [r["customer_name"] for r in allowed] == ["B"]
    assert excluded[0]["reason"] == "not_registered_whatsapp"


def test_other_failures_are_not_excluded():
    keys = unregistered_keys_from_runs(
        _runs([{"to_phone": "919486522102", "status": "failed", "error": "timeout"}])
    )
    assert keys == set()


def test_later_success_clears_exclusion():
    keys = unregistered_keys_from_runs(
        _runs(
            [{"to_phone": "9486522102", "status": "failed", "error": "is not registered on WhatsApp"}],
            [{"to_phone": "919486522102", "status": "sent"}],
        )
    )
    assert keys == set()
