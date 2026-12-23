"""Unit tests for last-10 audience phone reverse lookup helpers."""

from app.audiences import _phone_last10, normalize_phone_list


def test_phone_last10_strips_country_code():
    assert _phone_last10("919535432610") == "9535432610"
    assert _phone_last10("+91 95354 32610") == "9535432610"
    assert _phone_last10("9535432610") == "9535432610"


def test_normalize_phone_list_dedupes_by_last10():
    phones = normalize_phone_list("919535432610|9535432610|+91-9535-432610")
    assert len(phones) == 1
    assert _phone_last10(phones[0]) == "9535432610"
