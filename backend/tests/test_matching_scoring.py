"""Pure unit tests for deterministic matching-scoring edge cases.

These use SimpleNamespace stand-ins only: no database or network access.
"""

from types import SimpleNamespace

from app.schemas.matching import MatchingWeights
from app.services.matching_scoring import _contains_any, score_match

WEIGHTS = MatchingWeights(skills=40, experience=20, role=15, location=15, salary=10)


def _objects(**job_overrides):
    profile = SimpleNamespace(
        total_experience_months=36,
        current_designation="Backend Engineer",
        currency="INR",
        preferred_salary_minimum=None,
        preferred_salary_maximum=None,
    )
    preferences = SimpleNamespace(
        is_active=True,
        required_skills=[],
        optional_skills=[],
        target_job_roles=["Backend Engineer"],
        preferred_locations=["Chennai"],
        work_modes=["REMOTE", "HYBRID"],
        employment_types=["FULL_TIME"],
        excluded_companies=[],
        excluded_roles=[],
        minimum_experience_months=None,
        maximum_experience_months=None,
        minimum_salary=1_200_000,
        maximum_salary=1_800_000,
    )
    version = SimpleNamespace(
        parsed_data={"skills": ["Python"]},
        parsed_text="Skills\nPython",
        parsing_status="COMPLETED",
    )
    job = SimpleNamespace(
        title="Backend Engineer",
        company_name="Example",
        location="Chennai",
        work_mode="HYBRID",
        employment_type="FULL_TIME",
        experience_min=24,
        experience_max=60,
        salary_min=1_400_000,
        salary_max=1_600_000,
        salary_currency="INR",
        salary_period="ANNUAL",
        skills=[SimpleNamespace(skill_name="Python", skill_type="REQUIRED", is_required=True)],
    )
    for key, value in job_overrides.items():
        setattr(job, key, value)
    return profile, preferences, version, job


def test_salary_entirely_above_preferred_maximum_scores_full_marks():
    profile, preferences, version, job = _objects(salary_min=2_500_000, salary_max=3_000_000)
    result = score_match(None, profile, preferences, version, job, WEIGHTS)
    assert result.criterion_scores["salary"] == 100


def test_salary_entirely_below_preferred_minimum_scores_zero():
    profile, preferences, version, job = _objects(salary_min=600_000, salary_max=900_000)
    result = score_match(None, profile, preferences, version, job, WEIGHTS)
    assert result.criterion_scores["salary"] == 0


def test_remote_job_does_not_hard_mismatch_on_location():
    profile, preferences, version, job = _objects(location="Bengaluru, India", work_mode="REMOTE")
    result = score_match(None, profile, preferences, version, job, WEIGHTS)
    assert result.eligibility != "MISMATCH"
    assert not any("location" in concern.lower() for concern in result.concerns)
    # The location criterion is judged on work mode alone for remote jobs.
    assert result.criterion_scores["location"] == 100


def test_onsite_job_in_other_location_still_hard_mismatches():
    profile, preferences, version, job = _objects(location="Bengaluru, India", work_mode="ONSITE")
    preferences.work_modes = ["REMOTE", "HYBRID", "ONSITE"]
    result = score_match(None, profile, preferences, version, job, WEIGHTS)
    assert result.eligibility == "MISMATCH"
    assert any("location" in concern.lower() for concern in result.concerns)


def test_contains_any_uses_word_boundaries():
    assert _contains_any("JavaScript Developer", ["Java"]) is False
    assert _contains_any("Java Developer", ["Java"]) is True
    assert _contains_any("Chennai, Tamil Nadu", ["Chennai"]) is True
    assert _contains_any("Chennai", ["Chen"]) is False


def test_contains_any_supports_multi_word_choices():
    assert _contains_any("Remote India (Chennai office)", ["Remote India"]) is True
    assert _contains_any("Remote, India", ["Remote India"]) is False
    assert _contains_any(None, ["Chennai"]) is False
    assert _contains_any("Chennai", []) is False
