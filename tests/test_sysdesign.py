import pytest

from learning_hub.sysdesign import cases, concepts
from learning_hub.sysdesign.estimator import EstimateInput, estimate, human_bytes, human_number


def test_concepts_are_complete():
    assert len(concepts.CONCEPTS) >= 12
    for concept in concepts.CONCEPTS:
        assert concept["points"] and concept["tradeoffs"] and concept["interview_tip"]
        for question in concept["quiz"]:
            assert 0 <= question["answer"] < len(question["options"])
            assert question["why"]


def test_cases_follow_the_framework():
    assert len(cases.CASES) >= 10
    concept_ids = {c["id"] for c in concepts.CONCEPTS}
    for case in cases.CASES:
        for key in ("requirements", "estimates", "api", "data_model", "high_level", "deep_dives", "tradeoffs"):
            assert case[key], (case["id"], key)
        assert len(case["checklist"]) >= 5
        assert set(case["concepts"]) <= concept_ids
    assert sum(step["minutes"] for step in cases.FRAMEWORK) == cases.mock_interview("url-shortener")["total_minutes"]


def test_quiz_grading():
    concept = concepts.CONCEPTS[0]
    right = [q["answer"] for q in concept["quiz"]]
    assert concepts.grade_quiz(concept["id"], right)["score"] == len(right)
    blank = concepts.grade_quiz(concept["id"], [None] * len(right))
    assert blank["score"] == 0 and all(not d["correct"] for d in blank["detail"])
    with pytest.raises(ValueError):
        concepts.grade_quiz(concept["id"], [])
    with pytest.raises(KeyError):
        concepts.grade_quiz("nope", [])


def test_mock_scoring():
    total = len(cases.get_case("url-shortener")["checklist"])
    full = cases.score_mock("url-shortener", list(range(total)))
    assert full["verdict"] == "Strong" and not full["missed"]
    partial = cases.score_mock("url-shortener", [0, 0, 99, -1])
    assert partial["score"] == 1 and len(partial["missed"]) == total - 1


def test_estimate_numbers():
    result = estimate(EstimateInput())["numbers"]
    assert result["writes_per_day"] == 20_000_000
    assert result["write_qps"] == pytest.approx(231.48, abs=0.01)
    assert result["read_write_ratio"] == pytest.approx(10)
    assert result["peak_qps"] == pytest.approx((231.48 + 2314.81) * 3, rel=1e-3)
    assert result["storage_total_bytes"] == 20_000_000 * 1_000 * 365 * 5
    assert result["storage_replicated_bytes"] == result["storage_total_bytes"] * 3
    assert result["app_servers_at_peak"] == 8


def test_estimate_edge_cases():
    assert estimate(EstimateInput(writes_per_user_per_day=0))["numbers"]["read_write_ratio"] is None
    assert estimate(EstimateInput(daily_active_users=0))["numbers"]["app_servers_at_peak"] == 1
    with pytest.raises(ValueError):
        estimate(EstimateInput(daily_active_users=-1))
    with pytest.raises(ValueError):
        estimate(EstimateInput(qps_per_server=0))


def test_human_units():
    assert human_bytes(1_500) == "1.5 KB"
    assert human_bytes(36.5e12) == "36.5 TB"
    assert human_number(2_300) == "2.3K"
    assert human_number(20_000_000) == "20.0M"
