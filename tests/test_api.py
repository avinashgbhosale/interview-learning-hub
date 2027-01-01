from learning_hub.dsa.problems import get_problem


def test_pages_and_health(client):
    assert client.get("/api/health").json()["status"] == "ok"
    page = client.get("/")
    assert page.status_code == 200 and "Interview Learning Hub" in page.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/app.css").status_code == 200


def test_dsa_flow(client):
    listing = client.get("/api/dsa/problems").json()
    assert len(listing["problems"]) >= 40 and listing["topics"]
    detail = client.get("/api/dsa/problems/two-sum").json()
    assert "solution" not in detail and detail["starter"]

    failed = client.post("/api/dsa/problems/two-sum/submit", json={"code": detail["starter"]}).json()
    assert not failed["passed"]
    assert client.post("/api/dsa/review/two-sum", json={"grade": "good"}).status_code == 409

    solution = client.get("/api/dsa/problems/two-sum/solution").json()
    assert solution["solution"] == get_problem("two-sum").solution
    passed = client.post("/api/dsa/problems/two-sum/submit", json={"code": solution["solution"]}).json()
    assert passed["passed"]

    detail = client.get("/api/dsa/problems/two-sum").json()
    assert detail["solved"] and detail["attempts"] == 2 and detail["solution_viewed"]
    assert detail["last_code"] == solution["solution"]

    review = client.get("/api/dsa/review").json()
    assert [item["id"] for item in review["upcoming"]] == ["two-sum"]
    graded = client.post("/api/dsa/review/two-sum", json={"grade": "easy"}).json()
    assert graded["interval_days"] >= 1
    assert client.post("/api/dsa/review/two-sum", json={"grade": "meh"}).status_code == 422

    overview = client.get("/api/overview").json()
    assert overview["dsa"]["solved"] == 1 and overview["dsa"]["attempts"] == 2


def test_dsa_errors(client):
    assert client.get("/api/dsa/problems/nope").status_code == 404
    assert client.post("/api/dsa/problems/nope/submit", json={"code": "x"}).status_code == 404
    assert client.post("/api/dsa/problems/two-sum/submit", json={"code": "x" * 30_000}).status_code == 422
    only = client.get("/api/dsa/problems", params={"topic": "Graphs", "difficulty": "Medium"}).json()["problems"]
    assert only and all(p["topic"] == "Graphs" and p["difficulty"] == "Medium" for p in only)


def test_sysdesign_flow(client):
    concepts = client.get("/api/sysdesign/concepts").json()
    concept_id = concepts[0]["id"]
    concept = client.get(f"/api/sysdesign/concepts/{concept_id}").json()
    assert all("answer" not in q and "why" not in q for q in concept["quiz"])

    answers = [0] * len(concept["quiz"])
    graded = client.post(f"/api/sysdesign/concepts/{concept_id}/quiz", json={"answers": answers}).json()
    assert graded["total"] == len(answers) and len(graded["detail"]) == len(answers)
    assert client.post(f"/api/sysdesign/concepts/{concept_id}/quiz", json={"answers": []}).status_code == 422
    assert client.get("/api/sysdesign/concepts").json()[0]["best_quiz"] is not None

    assert client.post(f"/api/study/concept/{concept_id}").json()["done"]
    assert client.get(f"/api/sysdesign/concepts/{concept_id}").json()["done"]
    assert client.get("/api/overview").json()["sysdesign"]["concepts_done"] == 1
    client.post(f"/api/study/concept/{concept_id}", params={"done": "false"})
    assert not client.get(f"/api/sysdesign/concepts/{concept_id}").json()["done"]
    assert client.post("/api/study/concept/nope").status_code == 404

    cases = client.get("/api/sysdesign/cases").json()
    case = client.get(f"/api/sysdesign/cases/{cases[0]['id']}").json()
    assert case["concepts"] and "title" in case["concepts"][0]
    mock = client.get(f"/api/sysdesign/cases/{case['id']}/mock").json()
    assert mock["total_minutes"] > 0 and len(client.get("/api/sysdesign/framework").json()) == len(mock["phases"])
    scored = client.post(f"/api/sysdesign/cases/{case['id']}/mock", json={"covered": [0, 1]}).json()
    assert scored["score"] == 2
    assert client.get("/api/sysdesign/cases/nope").status_code == 404
    assert client.get("/api/sysdesign/cases/nope/mock").status_code == 404
    assert client.get("/api/overview").json()["sysdesign"]["mock"]["taken"] == 1


def test_estimator(client):
    result = client.post("/api/sysdesign/estimate", json={}).json()
    assert result["numbers"]["app_servers_at_peak"] == 8 and len(result["summary"]) >= 10
    assert client.post("/api/sysdesign/estimate", json={"daily_active_users": -5}).status_code == 422
    assert client.post("/api/sysdesign/estimate", json={"qps_per_server": 0}).status_code == 422


def test_ai_config_and_lessons(client):
    config = client.get("/api/ai/config").json()
    assert config["default_provider"] == "mock"
    assert config["defaults"]["mode"] == "hybrid" and "recursive" in config["chunkers"]
    lessons = client.get("/api/ai/lessons").json()
    assert [x["id"] for x in lessons] == ["foundations", "rag", "agents", "evals"]
    assert client.get("/api/ai/lessons/rag").json()["questions"]
    assert client.get("/api/ai/lessons/nope").status_code == 404
    assert client.post("/api/study/lesson/rag").json()["done"]
    assert client.get("/api/ai/lessons").json()[1]["done"]


def test_rag_endpoints(client):
    question = "How long is the audit log kept?"
    answer = client.post("/api/ai/rag/query", json={"question": question}).json()
    assert "400" in answer["answer"] and answer["citations"] and answer["model"].startswith("mock")

    compared = client.post(
        "/api/ai/rag/compare",
        json={"question": question, "configs": [{"mode": "dense"}, {"mode": "bm25"}, {"mode": "hybrid"}]},
    ).json()
    assert [c["config"]["mode"] for c in compared] == ["dense", "bm25", "hybrid"]
    assert all(c["hits"][0]["doc_id"] == "security.md" for c in compared)

    small = client.post("/api/ai/rag/chunks", json={"chunk_size": 200, "chunk_overlap": 0}).json()
    large = client.post("/api/ai/rag/chunks", json={"chunk_size": 1000}).json()
    assert small["stats"]["chunks"] > large["stats"]["chunks"]

    for bad in (
        {"mode": "psychic"},
        {"chunker": "x"},
        {"chunk_size": 100, "chunk_overlap": 100},
        {"top_k": 0},
        {"embedder": "x"},
    ):
        assert client.post("/api/ai/rag/query", json={"question": "q", "config": bad}).status_code == 422
    assert client.post("/api/ai/rag/query", json={"question": ""}).status_code == 422
    assert client.post("/api/ai/rag/query", json={"question": "q", "provider": "nvidia"}).status_code == 400


def test_documents(client):
    before = len(client.get("/api/ai/documents").json())
    body = "# Pets policy\n\nDogs are allowed in the office on Fridays only."
    added = client.put("/api/ai/documents/pets.md", content=body.encode())
    assert added.status_code == 201 and added.json()["title"] == "Pets policy"
    assert len(client.get("/api/ai/documents").json()) == before + 1
    answer = client.post("/api/ai/rag/query", json={"question": "When are dogs allowed in the office?"}).json()
    assert "Fridays" in answer["answer"]

    assert (
        client.post("/api/ai/documents", json={"name": "note.txt", "text": "Cats are never allowed."}).status_code
        == 201
    )
    assert client.put("/api/ai/documents/evil.exe", content=b"x").status_code == 415
    assert client.put("/api/ai/documents/bad.pdf", content=b"not a pdf").status_code == 422
    assert client.put("/api/ai/documents/empty.txt", content=b"  ").status_code == 422
    assert client.put("/api/ai/documents/big.txt", content=b"a" * (5 * 1024 * 1024 + 1)).status_code == 413
    assert client.delete("/api/ai/documents/pets.md").status_code == 200
    assert client.delete("/api/ai/documents/pets.md").status_code == 404


def test_agent_endpoint(client):
    react = client.post("/api/ai/agent", json={"question": "What is 49 * 12?"}).json()
    assert react["mode"] == "react" and "588" in react["answer"] and react["tool_calls"] == 1
    plan = client.post(
        "/api/ai/agent", json={"question": "How often are databases backed up? Then compute 24 / 6", "mode": "plan"}
    ).json()
    assert plan["mode"] == "plan" and len(plan["plan"]) == 2 and plan["steps"][0]["steps"]
    assert client.post("/api/ai/agent", json={"question": "q", "max_steps": 0}).status_code == 422


def test_eval_endpoint_saves_experiments(client):
    assert len(client.get("/api/ai/evals/golden").json()) >= 20
    body = {"configs": [{"mode": "hybrid"}, {"mode": "bm25"}], "limit": 5, "with_judges": True}
    results = client.post("/api/ai/evals/run", json=body).json()["results"]
    assert len(results) == 2 and results[0]["questions"] == 5
    assert {"recall", "mrr", "f1", "faithfulness"} <= set(results[0]["metrics"])

    saved = client.get("/api/ai/evals/experiments").json()
    assert len(saved) == 2 and saved[0]["id"] == results[1]["id"]
    full = client.get(f"/api/ai/evals/experiments/{saved[0]['id']}").json()
    assert len(full["rows"]) == 5 and full["config"]["model"].startswith("mock")
    assert client.get("/api/ai/evals/experiments/999").status_code == 404

    retrieval_only = client.post("/api/ai/evals/run", json={"configs": [{}], "limit": 2, "with_answers": False})
    assert "f1" not in retrieval_only.json()["results"][0]["metrics"]
    assert client.post("/api/ai/evals/run", json={"configs": []}).status_code == 422
    client.delete("/api/ai/evals/experiments")
    assert client.get("/api/ai/evals/experiments").json() == []


def test_estimator_rejects_out_of_range_input(client):
    assert client.post("/api/sysdesign/estimate", json={"daily_active_users": 1e308}).status_code == 422
    assert client.post("/api/sysdesign/estimate", json={"daily_active_users": -1}).status_code == 422
    assert client.post("/api/sysdesign/estimate", json={"daily_active_users": 0}).status_code == 200
