from pipeline.literature import validate

BASE = dict(source_code="TEAM_SEED", location_slug="karaikal", month="3", page_ref="Table 2")


def test_accepts_scientific_and_tamil_names():
    good, errors = validate([BASE | {"scientific_name": "Scomberomorus commerson"},
                             BASE | {"scientific_name": "வஞ்சிரம்"}])
    assert not errors
    assert {g["scientific_name"] for g in good} == {"Scomberomorus commerson"}
    assert good[0]["evidence_type"] == "literature" and good[0]["confidence"] == "medium"


def test_month_blank_means_checklist():
    good, _ = validate([BASE | {"scientific_name": "Sardinella longiceps", "month": ""}])
    assert good[0]["evidence_type"] == "checklist"


def test_reports_every_problem_with_a_suggestion():
    good, errors = validate([
        BASE | {"scientific_name": "Scomberomorus comerson"},
        {"source_code": "NOPE", "scientific_name": "Sardinella longiceps", "location_slug": "nagai",
         "month": "13", "page_ref": ""},
        BASE | {"scientific_name": "Sardinella longiceps", "evidence_type": "landing_record", "month": ""},
    ])
    assert not good and len(errors) == 3
    assert "did you mean 'Scomberomorus commerson'" in errors[0]
    for bit in ("NOPE", "nagai", "13", "page_ref"):
        assert bit in errors[1]
    assert "month is required" in errors[2]
