"""FastAPI application: JSON API plus the single-page web UI."""

from __future__ import annotations

import json
import tempfile
from dataclasses import fields
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .ai import coach, lessons
from .ai.agent import Agent, PlanAndExecute
from .ai.chunking import STRATEGIES
from .ai.embeddings import available_embedders
from .ai.evals import evaluate_config, load_golden
from .ai.llm import LLM, LLMError, available_providers, default_provider, get_llm
from .ai.rag import SUPPORTED, RagConfig, RagPipeline, read_file
from .ai.retrieval import MODES, RERANKERS
from .ai.tools import build_tools
from .db import Database, dumps
from .dsa.problems import DIFFICULTIES, TOPICS, get_problem, list_problems
from .dsa.progress import GRADES, Progress, now_iso
from .dsa.runner import run_submission
from .sysdesign import cases, concepts
from .sysdesign.estimator import EstimateInput, estimate

STATIC = Path(__file__).resolve().parent / "static"
MAX_CODE_CHARS = 20_000
MAX_UPLOAD_BYTES = 5 * 1024 * 1024


class CodeBody(BaseModel):
    code: str = Field(max_length=MAX_CODE_CHARS)


class GradeBody(BaseModel):
    grade: Literal["again", "hard", "good", "easy"]


class QuizBody(BaseModel):
    answers: list[int | None]


class MockBody(BaseModel):
    covered: list[int]


class Turn(BaseModel):
    role: Literal["interviewer", "candidate"]
    text: str = Field(min_length=1, max_length=6000)


class InterviewBody(BaseModel):
    history: list[Turn] = Field(default_factory=list, max_length=2 * coach.MAX_TURNS + 2)
    provider: str | None = None
    model: str | None = None


class CoachBody(BaseModel):
    code: str = Field(min_length=1, max_length=MAX_CODE_CHARS)
    given: int = Field(0, ge=0, le=50)
    provider: str | None = None
    model: str | None = None


class EstimateBody(BaseModel):
    daily_active_users: float = Field(10_000_000, ge=0, le=1e12)
    writes_per_user_per_day: float = Field(2, ge=0, le=1e6)
    reads_per_user_per_day: float = Field(20, ge=0, le=1e6)
    avg_object_bytes: float = Field(1_000, ge=0, le=1e12)
    avg_response_bytes: float = Field(2_000, ge=0, le=1e12)
    retention_years: float = Field(5, ge=0, le=100)
    replication_factor: float = Field(3, ge=1, le=20)
    peak_factor: float = Field(3, ge=1, le=1000)
    cache_hot_fraction: float = Field(0.2, ge=0, le=1)
    qps_per_server: float = Field(1_000, gt=0, le=1e9)


class ConfigBody(BaseModel):
    chunker: str = "recursive"
    chunk_size: int = Field(500, ge=50, le=4000)
    chunk_overlap: int = Field(50, ge=0, le=2000)
    embedder: str = "local"
    mode: str = "hybrid"
    top_k: int = Field(4, ge=1, le=20)
    candidates: int = Field(20, ge=1, le=100)
    reranker: str = "none"

    def to_config(self) -> RagConfig:
        if self.chunker not in STRATEGIES:
            raise HTTPException(422, f"chunker must be one of {list(STRATEGIES)}")
        if self.mode not in MODES:
            raise HTTPException(422, f"mode must be one of {list(MODES)}")
        if self.reranker not in RERANKERS:
            raise HTTPException(422, f"reranker must be one of {list(RERANKERS)}")
        if self.chunk_overlap >= self.chunk_size:
            raise HTTPException(422, "chunk_overlap must be smaller than chunk_size")
        if self.embedder not in {e["id"] for e in available_embedders()}:
            raise HTTPException(422, "unknown embedder")
        return RagConfig(**self.model_dump())


class QueryBody(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    config: ConfigBody = ConfigBody()
    provider: str | None = None
    model: str | None = None


class CompareBody(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    configs: list[ConfigBody] = Field(min_length=1, max_length=6)


class AgentBody(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    mode: Literal["react", "plan"] = "react"
    max_steps: int = Field(6, ge=1, le=12)
    provider: str | None = None
    model: str | None = None


class EvalBody(BaseModel):
    configs: list[ConfigBody] = Field(min_length=1, max_length=6)
    with_answers: bool = True
    with_judges: bool = False
    limit: int | None = Field(None, ge=1, le=200)
    provider: str | None = None
    model: str | None = None


class TextDocument(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=MAX_UPLOAD_BYTES)


def create_app(db_path: str | Path | None = None, pipeline: RagPipeline | None = None) -> FastAPI:
    app = FastAPI(title="Interview Learning Hub", version=__version__)
    db = Database(db_path)
    progress = Progress(db)
    rag = pipeline or RagPipeline()
    app.state.db, app.state.rag = db, rag

    def llm_for(provider: str | None, model: str | None = None) -> LLM:
        try:
            return get_llm(provider, model)
        except LLMError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.exception_handler(LLMError)
    async def llm_failed(_: Request, exc: LLMError):  # upstream model errors are not our 500s
        from fastapi.responses import JSONResponse

        return JSONResponse({"detail": f"Model call failed: {exc}"}, status_code=502)

    def problem_or_404(problem_id: str):
        problem = get_problem(problem_id)
        if problem is None:
            raise HTTPException(404, "problem not found")
        return problem

    def completed(kind: str) -> set[str]:
        rows = db.query("SELECT item_id FROM study_progress WHERE kind = ?", (kind,))
        return {r["item_id"] for r in rows}

    # ------------------------------------------------------------- general
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/overview")
    def overview() -> dict[str, Any]:
        quizzes = db.query(
            "SELECT kind, COUNT(DISTINCT subject) AS subjects, COUNT(*) AS taken, "
            "AVG(score / total) AS average FROM quiz_results GROUP BY kind"
        )
        by_kind = {q["kind"]: q for q in quizzes}
        return {
            "dsa": progress.stats(),
            "sysdesign": {
                "concepts": len(concepts.CONCEPTS),
                "concepts_done": len(completed("concept")),
                "cases": len(cases.CASES),
                "cases_done": len(completed("case")),
                "quiz": by_kind.get("quiz"),
                "mock": by_kind.get("mock"),
            },
            "ai": {
                "lessons": len(lessons.LESSONS),
                "lessons_done": len(completed("lesson")),
                "documents": len(rag.documents),
                "experiments": db.one("SELECT COUNT(*) AS n FROM experiments")["n"],
                "provider": default_provider(),
            },
        }

    @app.post("/api/study/{kind}/{item_id}")
    def mark_studied(kind: Literal["concept", "case", "lesson"], item_id: str, done: bool = True) -> dict[str, Any]:
        known = {
            "concept": concepts.get_concept,
            "case": cases.get_case,
            "lesson": lessons.get_lesson,
        }[kind](item_id)
        if known is None:
            raise HTTPException(404, f"{kind} not found")
        key = f"{kind}:{item_id}"
        if done:
            db.execute(
                "INSERT OR IGNORE INTO study_progress (item_id, kind, completed_at) VALUES (?, ?, ?)",
                (key, kind, now_iso()),
            )
        else:
            db.execute("DELETE FROM study_progress WHERE item_id = ?", (key,))
        return {"id": item_id, "done": done}

    def is_done(kind: str, item_id: str, done: set[str] | None = None) -> bool:
        return f"{kind}:{item_id}" in (done if done is not None else completed(kind))

    # ----------------------------------------------------------------- DSA
    @app.get("/api/dsa/problems")
    def dsa_problems(topic: str | None = None, difficulty: str | None = None) -> dict[str, Any]:
        statuses = progress.statuses()
        items = [
            {**p.summary(), **statuses.get(p.id, {"attempts": 0, "solved": False, "last_attempt": None})}
            for p in list_problems(topic, difficulty)
        ]
        return {"topics": TOPICS, "difficulties": DIFFICULTIES, "problems": items}

    @app.get("/api/dsa/problems/{problem_id}")
    def dsa_problem(problem_id: str) -> dict[str, Any]:
        problem = problem_or_404(problem_id)
        status = progress.statuses().get(problem.id, {"attempts": 0, "solved": False, "last_attempt": None})
        return {
            **problem.public(),
            **status,
            "last_code": progress.last_code(problem.id),
            "solution_viewed": progress.viewed_solution(problem.id),
        }

    @app.post("/api/dsa/problems/{problem_id}/submit")
    def dsa_submit(problem_id: str, body: CodeBody) -> dict[str, Any]:
        problem = problem_or_404(problem_id)
        result = run_submission(problem, body.code)
        progress.record_attempt(problem.id, result, body.code)
        return result

    @app.post("/api/dsa/problems/{problem_id}/review")
    def dsa_code_review(problem_id: str, body: CoachBody) -> dict[str, Any]:
        """Run the code (without recording an attempt) and have the model review it."""
        problem = problem_or_404(problem_id)
        llm = llm_for(body.provider, body.model)
        return coach.review_code(llm, problem, body.code, run_submission(problem, body.code))

    @app.post("/api/dsa/problems/{problem_id}/hint")
    def dsa_hint(problem_id: str, body: CoachBody) -> dict[str, Any]:
        problem = problem_or_404(problem_id)
        llm = llm_for(body.provider, body.model)
        return coach.next_hint(llm, problem, body.code, run_submission(problem, body.code), body.given)

    @app.get("/api/dsa/problems/{problem_id}/solution")
    def dsa_solution(problem_id: str) -> dict[str, Any]:
        problem = problem_or_404(problem_id)
        progress.mark_solution_viewed(problem.id)
        return {"solution": problem.solution, "complexity": problem.complexity}

    @app.get("/api/dsa/review")
    def dsa_review() -> dict[str, Any]:
        return {**progress.review_queue(), "grades": GRADES}

    @app.post("/api/dsa/review/{problem_id}")
    def dsa_grade(problem_id: str, body: GradeBody) -> dict[str, Any]:
        problem = problem_or_404(problem_id)
        if not db.one("SELECT 1 FROM reviews WHERE problem_id = ?", (problem.id,)):
            raise HTTPException(409, "solve the problem once before reviewing it")
        return progress.review(problem.id, body.grade)

    # ------------------------------------------------------- system design
    @app.get("/api/sysdesign/concepts")
    def sd_concepts() -> list[dict[str, Any]]:
        done = completed("concept")
        best = {
            r["subject"]: r["best"]
            for r in db.query(
                "SELECT subject, MAX(score / total) AS best FROM quiz_results WHERE kind = 'quiz' GROUP BY subject"
            )
        }
        return [
            {**c, "done": is_done("concept", c["id"], done), "best_quiz": best.get(c["id"])}
            for c in concepts.concept_summaries()
        ]

    @app.get("/api/sysdesign/concepts/{concept_id}")
    def sd_concept(concept_id: str) -> dict[str, Any]:
        concept = concepts.get_concept(concept_id)
        if concept is None:
            raise HTTPException(404, "concept not found")
        quiz = [{"question": q["question"], "options": q["options"]} for q in concept["quiz"]]
        return {**concept, "quiz": quiz, "done": is_done("concept", concept_id)}

    @app.post("/api/sysdesign/concepts/{concept_id}/quiz")
    def sd_quiz(concept_id: str, body: QuizBody) -> dict[str, Any]:
        try:
            result = concepts.grade_quiz(concept_id, body.answers)
        except KeyError:
            raise HTTPException(404, "concept not found") from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        db.execute(
            "INSERT INTO quiz_results (kind, subject, score, total, detail, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("quiz", concept_id, result["score"], result["total"], dumps(body.answers), now_iso()),
        )
        return result

    @app.get("/api/sysdesign/framework")
    def sd_framework() -> list[dict[str, Any]]:
        return cases.FRAMEWORK

    @app.get("/api/sysdesign/cases")
    def sd_cases() -> list[dict[str, Any]]:
        done = completed("case")
        return [{**c, "done": is_done("case", c["id"], done)} for c in cases.case_summaries()]

    @app.get("/api/sysdesign/cases/{case_id}")
    def sd_case(case_id: str) -> dict[str, Any]:
        case = cases.get_case(case_id)
        if case is None:
            raise HTTPException(404, "case not found")
        titles = {c["id"]: c["title"] for c in concepts.concept_summaries()}
        related = [{"id": c, "title": titles[c]} for c in case["concepts"] if c in titles]
        return {**case, "concepts": related, "done": is_done("case", case_id)}

    @app.get("/api/sysdesign/cases/{case_id}/mock")
    def sd_mock(case_id: str) -> dict[str, Any]:
        try:
            return cases.mock_interview(case_id)
        except KeyError:
            raise HTTPException(404, "case not found") from None

    @app.post("/api/sysdesign/cases/{case_id}/mock")
    def sd_mock_score(case_id: str, body: MockBody) -> dict[str, Any]:
        try:
            result = cases.score_mock(case_id, body.covered)
        except KeyError:
            raise HTTPException(404, "case not found") from None
        db.execute(
            "INSERT INTO quiz_results (kind, subject, score, total, detail, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("mock", case_id, result["score"], result["total"], dumps(body.covered), now_iso()),
        )
        return result

    def case_or_404(case_id: str) -> dict[str, Any]:
        case = cases.get_case(case_id)
        if case is None:
            raise HTTPException(404, "case not found")
        return case

    @app.post("/api/sysdesign/cases/{case_id}/interview")
    def sd_interview(case_id: str, body: InterviewBody) -> dict[str, Any]:
        """Next interviewer question for the transcript so far. The client keeps the transcript."""
        case = case_or_404(case_id)
        history = [turn.model_dump() for turn in body.history]
        if history and history[-1]["role"] != "candidate":
            raise HTTPException(422, "the last turn must be the candidate's answer")
        llm = llm_for(body.provider, body.model)
        return {**coach.interview_turn(llm, case, cases.FRAMEWORK, history), "max_turns": coach.MAX_TURNS}

    @app.post("/api/sysdesign/cases/{case_id}/interview/feedback")
    def sd_interview_feedback(case_id: str, body: InterviewBody) -> dict[str, Any]:
        case = case_or_404(case_id)
        history = [turn.model_dump() for turn in body.history]
        if coach.candidate_turns(history) == 0:
            raise HTTPException(422, "answer at least one question before asking for feedback")
        result = coach.interview_feedback(llm_for(body.provider, body.model), case, cases.FRAMEWORK, history)
        if result["parsed"]:
            db.execute(
                "INSERT INTO quiz_results (kind, subject, score, total, detail, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                ("mock", case_id, result["score"], result["total"], dumps({"interviewer": result["model"]}), now_iso()),
            )
        return result

    @app.post("/api/sysdesign/estimate")
    def sd_estimate(body: EstimateBody) -> dict[str, Any]:
        try:
            return estimate(EstimateInput(**body.model_dump()))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    # ------------------------------------------------------------------ AI
    @app.get("/api/ai/config")
    def ai_config() -> dict[str, Any]:
        return {
            "providers": available_providers(),
            "default_provider": default_provider(),
            "embedders": available_embedders(),
            "chunkers": list(STRATEGIES),
            "modes": list(MODES),
            "rerankers": list(RERANKERS),
            "defaults": {f.name: f.default for f in fields(RagConfig)},
        }

    @app.get("/api/ai/lessons")
    def ai_lessons() -> list[dict[str, Any]]:
        done = completed("lesson")
        return [{**x, "done": is_done("lesson", x["id"], done)} for x in lessons.lesson_summaries()]

    @app.get("/api/ai/lessons/{lesson_id}")
    def ai_lesson(lesson_id: str) -> dict[str, Any]:
        lesson = lessons.get_lesson(lesson_id)
        if lesson is None:
            raise HTTPException(404, "lesson not found")
        return {**lesson, "done": is_done("lesson", lesson_id)}

    @app.get("/api/ai/documents")
    def ai_documents() -> list[dict[str, Any]]:
        return [d.as_dict() for d in rag.documents]

    @app.post("/api/ai/documents", status_code=201)
    def ai_add_text(body: TextDocument) -> dict[str, Any]:
        try:
            return rag.add_document(body.name, body.text).as_dict()
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.put("/api/ai/documents/{name}", status_code=201)
    async def ai_upload(name: str, request: Request) -> dict[str, Any]:
        """Upload a .txt, .md or .pdf file as the raw request body."""
        suffix = Path(name).suffix.lower()
        if suffix not in SUPPORTED:
            raise HTTPException(415, f"supported file types: {', '.join(sorted(SUPPORTED))}")
        data = await request.body()
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "file is larger than 5 MB")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"upload{suffix}"
            path.write_bytes(data)
            try:
                text = read_file(path)
            except Exception as exc:  # pypdf raises many types for damaged files
                raise HTTPException(422, f"could not read the file: {exc}") from exc
        try:
            return rag.add_document(name, text).as_dict()
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.delete("/api/ai/documents/{doc_id}")
    def ai_remove(doc_id: str) -> dict[str, Any]:
        if not rag.remove_document(doc_id):
            raise HTTPException(404, "document not found")
        return {"removed": doc_id}

    @app.post("/api/ai/rag/chunks")
    def ai_chunks(body: ConfigBody) -> dict[str, Any]:
        index = rag.index(body.to_config())
        return {
            "stats": index.stats(),
            "chunks": [{**c.as_dict(), "title": index.titles[c.doc_id]} for c in index.chunks[:60]],
        }

    @app.post("/api/ai/rag/query")
    def ai_query(body: QueryBody) -> dict[str, Any]:
        return rag.answer(body.question, body.config.to_config(), llm_for(body.provider, body.model))

    @app.post("/api/ai/rag/compare")
    def ai_compare(body: CompareBody) -> list[dict[str, Any]]:
        """Retrieval only, so settings can be compared without paying for generation."""
        out = []
        for item in body.configs:
            config = item.to_config()
            if config.reranker == "llm":
                raise HTTPException(422, "compare supports the 'none' and 'overlap' rerankers")
            index = rag.index(config)
            hits = rag.retrieve(body.question, config)
            out.append(
                {
                    "name": config.label(),
                    "config": config.as_dict(),
                    "index": index.stats(),
                    "hits": [{**h.as_dict(), "title": index.titles[h.chunk.doc_id]} for h in hits],
                }
            )
        return out

    @app.post("/api/ai/agent")
    def ai_agent(body: AgentBody) -> dict[str, Any]:
        llm = llm_for(body.provider, body.model)
        tools = build_tools(rag)
        if body.mode == "plan":
            return {"mode": "plan", **PlanAndExecute(llm, tools, max_steps=body.max_steps).run(body.question)}
        return {"mode": "react", **Agent(llm, tools, max_steps=body.max_steps).run(body.question).as_dict()}

    @app.get("/api/ai/evals/golden")
    def ai_golden() -> list[dict[str, Any]]:
        return load_golden()

    @app.post("/api/ai/evals/run")
    def ai_eval(body: EvalBody) -> dict[str, Any]:
        golden = load_golden()[: body.limit]
        llm = llm_for(body.provider, body.model) if body.with_answers else None
        needs_llm = any(c.reranker == "llm" for c in body.configs)
        if needs_llm and llm is None:
            llm = llm_for(body.provider, body.model)
        results = []
        for item in body.configs:
            result = evaluate_config(
                rag,
                item.to_config(),
                golden,
                llm,
                with_answers=body.with_answers,
                with_judges=body.with_answers and body.with_judges,
            )
            result["id"] = db.execute(
                "INSERT INTO experiments (name, config, metrics, rows, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    result["name"],
                    dumps({**result["config"], "model": result["model"], "questions": result["questions"]}),
                    dumps(result["metrics"]),
                    dumps(result["rows"]),
                    now_iso(),
                ),
            )
            results.append(result)
        return {"results": results}

    @app.get("/api/ai/evals/experiments")
    def ai_experiments() -> list[dict[str, Any]]:
        rows = db.query("SELECT id, name, config, metrics, created_at FROM experiments ORDER BY id DESC LIMIT 50")
        return [{**r, "config": json.loads(r["config"]), "metrics": json.loads(r["metrics"])} for r in rows]

    @app.get("/api/ai/evals/experiments/{experiment_id}")
    def ai_experiment(experiment_id: int) -> dict[str, Any]:
        row = db.one("SELECT * FROM experiments WHERE id = ?", (experiment_id,))
        if row is None:
            raise HTTPException(404, "experiment not found")
        return {**row, **{k: json.loads(row[k]) for k in ("config", "metrics", "rows")}}

    @app.delete("/api/ai/evals/experiments")
    def ai_clear_experiments() -> dict[str, Any]:
        db.execute("DELETE FROM experiments")
        return {"cleared": True}

    # ------------------------------------------------------------------ UI
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    return app
