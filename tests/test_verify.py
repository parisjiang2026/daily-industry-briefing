from daily_brief.verify import (
    Claim, DirectionPair, Report, check_claim, check_direction,
    check_gap_fill, check_no_placeholder, verify_payload,
)


def test_claim_with_all_three_elements_passes():
    r = check_claim(Claim("x", 1, "2026-01-04", "sample", "spot"))
    assert r.ok


def test_claim_missing_fields_is_error():
    r = check_claim(Claim("x", 1))
    assert not r.ok
    assert "as_of" in r.errors[0] and "calibre" in r.errors[0]


def test_claim_explicit_gap_value_is_allowed():
    r = check_claim(Claim("x", "未取得", "2026-01-04", "sample", "spot"))
    assert r.ok


def test_claim_future_as_of_is_error():
    r = check_claim(Claim("x", 1, "2026-02-01", "s", "c", published="2026-01-05"))
    assert not r.ok


def test_direction_recompute():
    ok = check_direction(DirectionPair("x", 1, 2, "up"))
    bad = check_direction(DirectionPair("x", 2, 1, "up"))
    assert ok.ok
    assert not bad.ok
    assert "'up'" in bad.errors[0]


def test_direction_cross_source_blocked():
    r = check_direction(DirectionPair("x", 1, 2, "up", same_source=False))
    assert not r.ok


def test_gap_fill_and_placeholders():
    assert not check_gap_fill("缺口按前值填入").ok
    assert not check_no_placeholder("TODO: fill later").ok
    assert check_no_placeholder("正常文本").ok


def test_verify_payload_end_to_end():
    payload = {
        "claims": [
            {"subject": "a", "value": 1, "as_of": "2026-01-04", "source": "s", "calibre": "c"},
            {"subject": "bad", "value": 2},
        ],
        "directions": [
            {"subject": "d", "before": 1, "after": 2, "claimed": "up",
             "same_source": True, "same_calibre": True},
        ],
        "narrative": ["合规叙述，无占位符。"],
    }
    report = verify_payload(payload)
    assert not report.ok
    assert report.error_count == 1
    data = report.as_dict()
    assert data["warning_count"] == 0
