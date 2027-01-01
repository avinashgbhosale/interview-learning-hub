"""Browser tests: the flows a learner uses, driven through the real UI with the mock model."""

import re

import pytest
from playwright.sync_api import expect

from learning_hub.ai import lessons
from learning_hub.sysdesign import cases, concepts

TWO_SUM = """def two_sum(nums, target):
    seen = {}
    for i, x in enumerate(nums):
        if target - x in seen:
            return [seen[target - x], i]
        seen[x] = i
"""
BRUTE_FORCE = """def two_sum(nums, target):
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            if nums[i] + nums[j] == target:
                return [i, j]
"""
LONG_ANSWER = (
    "Users create short links and visitors get redirected. I would ask about custom aliases, expiry and analytics. "
    "Assume 100 million new links a month, so about 40 writes and 4000 reads per second, and add a cache on the "
    "redirect path because reads dominate."
)


def open_route(page, base_url, route):
    page.goto(f"{base_url}/#{route}")
    expect(page.locator("#view h1")).to_be_visible()


STATIC_ROUTES = [
    "/",
    "/dsa",
    "/dsa/review",
    "/dsa/p/two-sum",
    "/design",
    "/design/estimator",
    "/ai",
    "/ai/rag",
    "/ai/agent",
    "/ai/evals",
    *[f"/design/concept/{c['id']}" for c in concepts.CONCEPTS],
    *[f"/design/case/{c['id']}" for c in cases.CASES],
    f"/design/mock/{cases.CASES[0]['id']}",
    f"/design/interview/{cases.CASES[0]['id']}",
    *[f"/ai/lesson/{lesson['id']}" for lesson in lessons.LESSONS],
]


@pytest.mark.parametrize("route", STATIC_ROUTES)
def test_every_page_renders(app_page, base_url, route):
    open_route(app_page, base_url, route)
    assert len(app_page.inner_text("#view")) > 80


def test_default_problem_list_shows_everything_and_filters(app_page, base_url):
    open_route(app_page, base_url, "/dsa")
    expect(app_page.get_by_text("43 of 43 problems")).to_be_visible()
    open_route(app_page, base_url, "/dsa?topic=Hashing")
    expect(app_page.get_by_text(re.compile(r"^4 of 43 problems$"))).to_be_visible()


def test_solve_a_problem_then_see_it_in_the_review_queue(app_page, base_url):
    open_route(app_page, base_url, "/dsa/p/two-sum")
    editor = app_page.get_by_label("Your solution")
    app_page.get_by_role("button", name="Run tests").click()
    expect(app_page.get_by_text("0 of 4 tests passed")).to_be_visible()

    editor.fill(TWO_SUM)
    app_page.get_by_role("button", name="Run tests").click()
    expect(app_page.get_by_text(re.compile("All 4 tests passed"))).to_be_visible()

    open_route(app_page, base_url, "/dsa/review")
    expect(app_page.get_by_role("heading", name="Upcoming (1)")).to_be_visible()
    expect(app_page.get_by_role("link", name="Two Sum")).to_be_visible()

    open_route(app_page, base_url, "/dsa/p/two-sum")
    expect(app_page.get_by_label("Your solution")).to_have_value(TWO_SUM)


def test_ai_coach_reviews_code_and_gives_hints(app_page, base_url):
    open_route(app_page, base_url, "/dsa/p/two-sum")
    app_page.get_by_label("Your solution").fill(BRUTE_FORCE)
    coach = app_page.locator("#coach")
    coach.get_by_role("button", name="Review my code").click()
    expect(coach.get_by_text("two nested loops")).to_be_visible()
    expect(coach.get_by_role("heading", name="Suggestions")).to_be_visible()

    coach.get_by_role("button", name="Hint for my code").click()
    expect(coach.get_by_text(re.compile(r"Hint 1 from"))).to_be_visible()
    first = coach.locator(".notice").inner_text()
    coach.get_by_role("button", name="Hint for my code").click()
    expect(coach.get_by_text(re.compile(r"Hint 2 from"))).to_be_visible()
    assert coach.locator(".notice").inner_text() != first


def test_ai_interviewer_asks_follow_ups_and_grades(app_page, base_url):
    open_route(app_page, base_url, "/design/case/url-shortener")
    app_page.get_by_role("link", name="Practise with the AI interviewer").click()
    app_page.get_by_role("button", name="Start interview").click()
    log = app_page.get_by_role("log")
    expect(log.locator(".bubble.interviewer")).to_have_count(1)

    answer = app_page.get_by_label("Your answer")
    answer.fill(LONG_ANSWER)
    app_page.get_by_role("button", name="Send answer").click()
    expect(log.locator(".bubble.interviewer")).to_have_count(2)
    expect(log.locator(".bubble.interviewer").nth(1)).to_contain_text("estimates")
    expect(app_page.get_by_text("1 of up to 12 answers")).to_be_visible()

    app_page.get_by_role("button", name="End interview and get feedback").click()
    expect(app_page.get_by_role("heading", name="Feedback")).to_be_visible()
    expect(app_page.get_by_role("cell", name="1. Requirements")).to_be_visible()
    expect(app_page.get_by_text("Added a cache on the redirect path")).to_be_visible()
    expect(app_page.get_by_role("heading", name="Checklist points you missed")).to_be_visible()

    open_route(app_page, base_url, "/")
    expect(app_page.get_by_text("1 mock interview taken")).to_be_visible()


def test_a_failed_interviewer_turn_hands_the_answer_back(app_page, base_url):
    open_route(app_page, base_url, "/design/interview/rate-limiter")
    app_page.get_by_role("button", name="Start interview").click()
    answer = app_page.get_by_label("Your answer")
    expect(answer).to_be_enabled()
    app_page.route("**/interview", lambda route: route.fulfill(status=502, json={"detail": "model unavailable"}))
    answer.fill(LONG_ANSWER)
    app_page.get_by_role("button", name="Send answer").click()
    expect(app_page.get_by_role("alert")).to_contain_text("model unavailable")
    expect(answer).to_have_value(LONG_ANSWER)
    expect(app_page.locator(".bubble.candidate")).to_have_count(0)

    app_page.unroute("**/interview")
    app_page.get_by_role("button", name="Send answer").click()
    expect(app_page.locator(".bubble.interviewer")).to_have_count(2)

    app_page.route(
        "**/interview/feedback", lambda route: route.fulfill(status=502, json={"detail": "model unavailable"})
    )
    finish = app_page.get_by_role("button", name="End interview and get feedback")
    finish.click()
    expect(app_page.get_by_role("alert")).to_contain_text("model unavailable")
    app_page.unroute("**/interview/feedback")
    finish.click()
    expect(app_page.get_by_role("heading", name="Feedback")).to_be_visible()


def test_concept_quiz_and_mock_interview_checklist(app_page, base_url):
    open_route(app_page, base_url, "/design/concept/caching")
    app_page.locator(".option").first.click()
    app_page.get_by_role("button", name=re.compile("Grade|Check|Submit", re.I)).click()
    expect(app_page.get_by_text(re.compile(r"You scored \d of \d"))).to_be_visible()

    open_route(app_page, base_url, "/design/mock/url-shortener")
    app_page.locator("label.check").first.click()
    app_page.get_by_role("button", name="Score my interview").click()
    expect(app_page.get_by_text(re.compile(r"1 of 7 points covered"))).to_be_visible()
    expect(app_page.get_by_text("Revisit")).to_be_visible()


def test_estimator_rejects_absurd_input(app_page, base_url):
    open_route(app_page, base_url, "/design/estimator")
    app_page.get_by_role("button", name="Calculate").click()
    expect(app_page.get_by_text("Peak QPS")).to_be_visible()
    app_page.locator("input").first.fill("1e308")
    app_page.get_by_role("button", name="Calculate").click()
    expect(app_page.get_by_role("alert")).to_be_visible()
    assert "inf" not in app_page.inner_text("#view").lower().replace("info", "")


def test_rag_lab_answers_with_citations_and_shows_chunks(app_page, base_url):
    open_route(app_page, base_url, "/ai/rag")
    app_page.get_by_role("button", name="Ask", exact=True).click()
    expect(app_page.locator(".chunk.cited").first).to_be_visible()
    assert len(app_page.locator(".chunk.cited p").first.inner_text()) > 40
    app_page.get_by_role("button", name="Preview chunks").click()
    expect(app_page.get_by_text(re.compile(r"\d+ chunks"))).to_be_visible()


def test_agent_lab_shows_a_tool_trace(app_page, base_url):
    open_route(app_page, base_url, "/ai/agent")
    app_page.get_by_role("button", name="Run agent").click()
    expect(app_page.get_by_text("calculator").first).to_be_visible()
    expect(app_page.get_by_text(re.compile("Final answer", re.I)).first).to_be_visible()


def test_evals_lab_runs_and_lists_per_question_rows(app_page, base_url):
    open_route(app_page, base_url, "/ai/evals")
    app_page.get_by_role("button", name="Run evaluation").click()
    details = app_page.locator("#view details").first
    expect(details).to_be_visible(timeout=60_000)
    details.locator("summary").click()
    expect(details.locator("tbody tr").first).to_be_visible()
