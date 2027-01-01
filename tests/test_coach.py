import json

from learning_hub.ai import coach
from learning_hub.dsa.problems import get_problem
from learning_hub.dsa.runner import run_submission
from learning_hub.sysdesign import cases

CASE = cases.get_case("url-shortener")
LONG = (
    "Visitors are redirected through a cache on the redirect path; I would ask about custom aliases, expiry and "
    "analytics and estimate read and write QPS and code length at 40 writes per second."
)
NESTED = "def two_sum(nums, target):\n    for i in nums:\n        for j in nums:\n            pass\n"


class Scripted:
    provider, model = "test", "scripted"

    def __init__(self, reply):
        self.reply, self.prompts = reply, []

    def chat(self, messages, **_):
        self.prompts.append(messages[-1]["content"])
        return self.reply


def turn(role, text):
    return {"role": role, "text": text}


def test_interview_opens_with_the_case_prompt_without_calling_the_model():
    llm = Scripted("unused")
    first = coach.interview_turn(llm, CASE, cases.FRAMEWORK, [])
    assert CASE["prompt"] in first["message"] and not first["done"] and not llm.prompts


def test_mock_interviewer_advances_only_on_substantial_answers(llm):
    history = [turn("interviewer", "q"), turn("candidate", "not sure")]
    assert "deeper" in coach.interview_turn(llm, CASE, cases.FRAMEWORK, history)["message"]
    history += [turn("interviewer", "q"), turn("candidate", LONG)]
    assert "estimates" in coach.interview_turn(llm, CASE, cases.FRAMEWORK, history)["message"]


def test_interview_stops_at_the_turn_limit(llm):
    history = [turn("candidate", LONG)] * coach.MAX_TURNS
    assert coach.interview_turn(llm, CASE, cases.FRAMEWORK, history)["done"]


def test_mock_feedback_marks_covered_checklist_points(llm):
    result = coach.interview_feedback(llm, CASE, cases.FRAMEWORK, [turn("interviewer", "q"), turn("candidate", LONG)])
    assert result["parsed"] and result["total"] == len(CASE["checklist"])
    assert "Added a cache on the redirect path" in result["covered"]
    assert len(result["covered"]) + len(result["missed"]) == result["total"]
    assert [p["title"] for p in result["phases"]] == [p["title"] for p in cases.FRAMEWORK]
    assert result["phases"][0]["score"] > 1 and result["phases"][-1]["score"] == 1


def test_feedback_tolerates_sloppy_model_output():
    reply = json.dumps(
        {
            "overall": 9,
            "phases": [{"title": "Requirements", "score": "4"}],
            "covered": [1, 99, "x"],
            "strengths": "clear",
        }
    )
    result = coach.interview_feedback(Scripted(reply), CASE, cases.FRAMEWORK, [turn("candidate", "hi")])
    assert result["overall"] == 5 and result["score"] == 1 and result["strengths"] == ["clear"]
    assert result["phases"][0]["score"] == 4 and result["phases"][1]["comment"] == "Not discussed."
    plain = coach.interview_feedback(Scripted("Good job overall."), CASE, cases.FRAMEWORK, [turn("candidate", "hi")])
    assert plain == {"parsed": False, "summary": "Good job overall.", "model": "test/scripted"}


def test_cut_off_feedback_is_retried_and_never_graded_from_a_fragment():
    # A reply cut off mid-JSON still contains complete inner objects; they must not be read as the feedback.
    cut = '{"overall": 4, "phases": [{"title": "Requirements", "score": 4, "comment": "Good."}, {"title": "Est'
    llm = Scripted(cut)
    result = coach.interview_feedback(llm, CASE, cases.FRAMEWORK, [turn("candidate", "hi")])
    assert result["parsed"] is False and len(llm.prompts) == 2


def test_empty_interviewer_reply_falls_back_to_a_question():
    llm = Scripted("  ")
    message = coach.interview_turn(llm, CASE, cases.FRAMEWORK, [turn("candidate", LONG)])["message"]
    assert message.endswith("?") and len(llm.prompts) == 2


def test_static_review_reads_structure():
    assert "n^2" in coach.static_review(NESTED)["time"]
    assert "O(n)" in coach.static_review("def f(a):\n    s = set()\n    for x in a:\n        s.add(x)\n")["time"]
    assert (
        "log n"
        in coach.static_review(
            "def f(a):\n    lo, hi = 0, 9\n    while lo < hi:\n        mid = (lo + hi) // 2\n        lo = mid + 1\n"
        )["time"]
    )
    assert "recursion" in coach.static_review("def f(n):\n    return f(n - 1) + f(n - 2)\n")["time"]
    assert "does not parse" in coach.static_review("def f(:")["notes"][0]


def test_review_never_sends_the_reference_solution(llm):
    problem = get_problem("two-sum")
    scripted = Scripted('{"summary": "ok", "time": "O(n)", "space": "O(1)", "issues": [], "suggestions": ["x"]}')
    result = run_submission(problem, NESTED)
    review = coach.review_code(scripted, problem, NESTED, result)
    assert review["parsed"] and review["status"] == "failed" and review["suggestions"] == ["x"]
    assert problem.solution.strip() not in scripted.prompts[0]
    assert "n^2" in coach.review_code(llm, problem, NESTED, result)["time"]


def test_hints_progress_then_run_out(llm):
    problem = get_problem("two-sum")
    result = run_submission(problem, problem.starter)
    hints = [coach.next_hint(llm, problem, problem.starter, result, n)["hint"] for n in range(len(problem.hints) + 1)]
    assert hints[: len(problem.hints)] == list(problem.hints)
    assert "every hint" in hints[-1]


def test_coach_api(client):
    code = {"code": NESTED}
    review = client.post("/api/dsa/problems/two-sum/review", json=code).json()
    assert review["status"] == "failed" and review["issues"]
    assert client.get("/api/dsa/problems/two-sum").json()["attempts"] == 0  # a review is not an attempt
    assert client.post("/api/dsa/problems/two-sum/hint", json={**code, "given": 1}).json()["given"] == 2
    assert client.post("/api/dsa/problems/nope/review", json=code).status_code == 404
    assert client.post("/api/dsa/problems/two-sum/review", json={"code": ""}).status_code == 422


def test_interview_api(client):
    url = "/api/sysdesign/cases/url-shortener/interview"
    first = client.post(url, json={"history": []}).json()
    history = [turn("interviewer", first["message"])]
    assert client.post(url, json={"history": history}).status_code == 422  # waiting for the candidate
    assert client.post(f"{url}/feedback", json={"history": history}).status_code == 422
    history.append(turn("candidate", LONG))
    assert client.post(url, json={"history": history}).json()["max_turns"] == coach.MAX_TURNS
    feedback = client.post(f"{url}/feedback", json={"history": history}).json()
    assert feedback["verdict"] and feedback["score"] >= 1
    too_long = [*history, turn("interviewer", "q"), turn("candidate", "x" * 6001)]
    assert client.post(url, json={"history": too_long}).status_code == 422
    assert client.get("/api/overview").json()["sysdesign"]["mock"]["taken"] == 1
    assert client.post("/api/sysdesign/cases/nope/interview", json={"history": []}).status_code == 404
