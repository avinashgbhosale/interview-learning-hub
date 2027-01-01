import math

import numpy as np
import pytest

from learning_hub.ai import evals
from learning_hub.ai.agent import Agent, PlanAndExecute, parse_reply
from learning_hub.ai.chunking import chunk_document, chunk_text
from learning_hub.ai.embeddings import LocalEmbedder
from learning_hub.ai.llm import LLMError, MockLLM, get_llm, parse_json
from learning_hub.ai.rag import Document, RagConfig, RagPipeline, cited_numbers, read_file
from learning_hub.ai.retrieval import BM25, VectorStore, llm_rerank, overlap_rerank, reciprocal_rank_fusion
from learning_hub.ai.tools import Tool, build_tools, calculate, run_code

TEXT = "Alpha beta gamma. " * 40 + "\n\n" + "Delta epsilon zeta. " * 40


# ---------------------------------------------------------------- chunking
@pytest.mark.parametrize("strategy", ["fixed", "recursive", "sentence"])
def test_chunks_respect_size_and_cover_text(strategy):
    chunks = chunk_text(TEXT, strategy, size=200, overlap=20)
    assert len(chunks) > 3
    assert all(0 < len(c) <= 200 for c in chunks)
    joined = " ".join(chunks)
    assert "Alpha" in joined and "zeta" in joined


def test_fixed_overlap_repeats_the_tail():
    chunks = chunk_text("abcdefghij" * 20, "fixed", size=50, overlap=10)
    assert chunks[0][-10:] == chunks[1][:10]


def test_sentence_chunks_end_on_sentences():
    assert all(c.rstrip().endswith(".") for c in chunk_text(TEXT, "sentence", size=120, overlap=0))


def test_chunk_validation_and_ids():
    with pytest.raises(ValueError):
        chunk_text(TEXT, "magic")
    with pytest.raises(ValueError):
        chunk_text(TEXT, size=100, overlap=100)
    with pytest.raises(ValueError):
        chunk_text(TEXT, size=10, overlap=0)
    assert chunk_text("   ") == []
    chunks = chunk_document("doc.md", TEXT, size=200, overlap=0)
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert len({c.id for c in chunks}) == len(chunks) and chunks[0].doc_id == "doc.md"


# --------------------------------------------------------------- retrieval
def test_local_embeddings_are_unit_length_and_meaningful():
    texts = ["the cat sat on the mat", "stock markets fell sharply today", "a kitten sits on a rug"]
    embedder = LocalEmbedder()
    embedder.fit(texts)
    vectors = embedder.embed_documents(texts)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1)
    query = embedder.embed_query("where did the cat sit")
    scores = vectors @ query
    assert scores[0] > scores[1]
    assert np.array_equal(vectors, embedder.embed_documents(texts))


def test_bm25_prefers_rare_matching_terms():
    bm25 = BM25(["apple banana", "apple cherry", "apple apple apple", "durian"])
    scores = bm25.scores("cherry apple")
    assert int(np.argmax(scores)) == 1
    assert scores[3] == 0
    assert not bm25.scores("zebra").any()


def test_reciprocal_rank_fusion_rewards_agreement():
    fused = reciprocal_rank_fusion([[1, 2, 3], [3, 1, 4]])
    assert [i for i, _ in fused][:2] == [1, 3]
    assert fused[0][1] == pytest.approx(1 / 61 + 1 / 62)


def test_vector_store_round_trip(tmp_path, pipeline):
    index = pipeline.index(RagConfig())
    path = str(tmp_path / "store.npz")
    index.store.save(path)
    loaded = VectorStore.load(path)
    assert loaded.chunks == index.store.chunks
    assert np.array_equal(loaded.vectors, index.store.vectors)


@pytest.mark.parametrize("mode", ["dense", "bm25", "hybrid"])
def test_retrieval_finds_the_right_document(pipeline, mode):
    hits = pipeline.retrieve("How long is the audit log kept?", RagConfig(mode=mode))
    assert hits[0].chunk.doc_id == "security.md"
    assert [h.rank for h in hits] == list(range(1, len(hits) + 1))
    assert len(hits) <= 4


def test_hybrid_records_which_retriever_found_a_chunk(pipeline):
    hit = pipeline.retrieve("What HTTP status is returned when rate limited?", RagConfig(mode="hybrid"))[0]
    assert set(hit.sources) <= {"dense", "bm25"} and hit.sources


def test_unrelated_query_returns_nothing_for_bm25(pipeline):
    assert pipeline.retrieve("xylophone zeppelin", RagConfig(mode="bm25")) == []


def test_rerankers(pipeline, llm):
    config = RagConfig(top_k=6)
    hits = pipeline.index(config).retriever.search("How often are databases backed up?", "dense", 6)
    reranked = overlap_rerank("How often are databases backed up?", hits)
    assert {h.chunk.id for h in reranked} == {h.chunk.id for h in hits}
    assert reranked[0].chunk.doc_id == "data-retention.md"
    by_llm = llm_rerank("How often are databases backed up?", hits, llm)
    assert {h.chunk.id for h in by_llm} == {h.chunk.id for h in hits}

    class Broken:
        provider, model = "test", "broken"

        def chat(self, messages, **_):
            return "no idea"

    assert llm_rerank("q", hits, Broken()) == hits


# --------------------------------------------------------------------- RAG
def test_answer_is_grounded_and_cited(pipeline, llm):
    result = pipeline.answer("How many requests per minute can a Team API key send?", RagConfig(), llm)
    assert "600" in result["answer"]
    assert result["citations"][0]["doc_id"] == "rate-limits.md"
    assert any(hit["cited"] for hit in result["hits"])


def test_unanswerable_question_is_refused(pipeline, llm):
    result = pipeline.answer("Who won the 1998 football world cup?", RagConfig(), llm)
    assert "don't know" in result["answer"].lower()
    assert result["citations"] == []


def test_cited_numbers():
    assert cited_numbers("Yes [1]. Also [2, 3] and [9] and [1].", 4) == [1, 2, 3]


def test_documents_can_be_added_and_removed(llm):
    pipeline = RagPipeline([Document("a.md", "A", "The sky is blue. Grass is green.")])
    config = RagConfig(chunk_size=100, chunk_overlap=0)
    first = pipeline.index(config)
    assert pipeline.index(config) is first
    added = pipeline.add_document("../../b.txt", "The moon orbits the earth every 27 days.")
    assert added.id == "b.txt"
    assert pipeline.index(config) is not first
    assert "27" in pipeline.answer("How long does the moon take to orbit the earth?", config, llm)["answer"]
    assert pipeline.add_document("b.txt", "Different text about mars.").id != "b.txt"
    with pytest.raises(ValueError):
        pipeline.add_document("c.txt", "  ")
    assert pipeline.remove_document("b.txt") and not pipeline.remove_document("b.txt")


def test_read_file(tmp_path):
    note = tmp_path / "n.md"
    note.write_text("# Title\nbody")
    assert read_file(note).startswith("# Title")
    with pytest.raises(ValueError):
        read_file(tmp_path / "x.docx")

    from pypdf import PdfWriter

    pdf = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    with open(pdf, "wb") as handle:
        writer.write(handle)
    assert read_file(pdf) == ""


# --------------------------------------------------------------------- LLM
def test_provider_selection(monkeypatch):
    assert isinstance(get_llm(), MockLLM)
    with pytest.raises(LLMError):
        get_llm("nvidia")
    with pytest.raises(LLMError):
        get_llm("unknown")
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    assert get_llm().provider == "nvidia"


def test_parse_json():
    assert parse_json('```json\n{"score": 4}\n```') == {"score": 4}
    assert parse_json("Here you go: [2, 1, 3] thanks") == [2, 1, 3]
    with pytest.raises(ValueError):
        parse_json("nothing here")


# ------------------------------------------------------------------- tools
@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2 + 3 * 4", "14"),
        ("(49 * 12) / 3", "196"),
        ("2 ^ 10", "1024"),
        ("sqrt(16) + 1", "5"),
        ("1,000 * 2", "2000"),
        ("7 / 2", "3.5"),
    ],
)
def test_calculator(expression, expected):
    assert calculate(expression) == expected


@pytest.mark.parametrize(
    "expression", ["__import__('os').system('ls')", "open('x')", "a.b", "9 ** 9 ** 9", "1 / 0", "2 +", "'a' * 3"]
)
def test_calculator_rejects_unsafe_input(expression):
    assert calculate(expression).startswith("Error")


def test_python_tool():
    assert run_code("print(6 * 7)") == "42"
    assert run_code("```python\nprint('hi')\n```") == "hi"
    assert "ZeroDivisionError" in run_code("1 / 0")
    assert run_code("x = 1") == "(no output)"


def test_search_tool(pipeline):
    tools = {t.name: t for t in build_tools(pipeline)}
    assert set(tools) == {"search_docs", "calculator", "python"}
    assert "400 days" in tools["search_docs"].run("audit log retention")


# ------------------------------------------------------------------- agent
def test_parse_reply():
    parsed = parse_reply("Thought: need math\nAction: calculator\nAction Input: 2 + 2\nObservation: 5")
    assert parsed == {"thought": "need math", "action": "calculator", "action_input": "2 + 2", "final_answer": None}
    parsed = parse_reply("Thought: done\nFinal Answer: 4")
    assert parsed["final_answer"] == "4" and parsed["action"] is None
    assert parse_reply("gibberish")["action"] is None


class Scripted:
    provider, model = "test", "scripted"

    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def chat(self, messages, **_):
        self.prompts.append(messages[-1]["content"])
        return self.replies.pop(0) if self.replies else "Thought: again\nAction: calculator\nAction Input: 1 + 1"


def test_agent_uses_tools_then_answers(pipeline, llm):
    result = Agent(llm, build_tools(pipeline)).run("What is 49 * 12?")
    assert result.stopped == "final_answer" and "588" in result.answer
    assert [s.action for s in result.steps] == ["calculator", None]
    assert result.steps[0].observation == "588"


def test_agent_combines_search_and_math(pipeline, llm):
    result = Agent(llm, build_tools(pipeline)).run("How often are databases backed up, and what is 24 / 6?")
    actions = [s.action for s in result.steps if s.action]
    assert actions == ["search_docs", "calculator"]
    assert "6 hours" in result.answer and "4" in result.answer


def test_agent_stops_at_the_step_limit():
    llm = Scripted([])
    result = Agent(llm, [Tool("calculator", "math", calculate)], max_steps=3).run("loop forever")
    assert result.stopped == "max_steps" and len(result.steps) == 3
    assert "Observation: 2" in llm.prompts[-1]


def test_agent_recovers_from_bad_replies_and_tool_errors():
    def explode(_):
        raise RuntimeError("boom")

    llm = Scripted(
        [
            "I am not following the format",
            "Thought: try\nAction: missing_tool\nAction Input: x",
            "Thought: try\nAction: bomb\nAction Input: x",
            "Thought: ok\nFinal Answer: recovered",
        ]
    )
    result = Agent(llm, [Tool("bomb", "explodes", explode)]).run("q")
    assert result.answer == "recovered"
    assert [s.error for s in result.steps] == [
        "The reply did not follow the format.",
        "unknown tool",
        "tool error",
        None,
    ]
    assert "boom" in result.steps[2].observation
    with pytest.raises(ValueError):
        Agent(llm, [], max_steps=0)


def test_plan_and_execute(pipeline, llm):
    result = PlanAndExecute(llm, build_tools(pipeline)).run("How often are databases backed up? Then compute 24 / 6")
    assert len(result["plan"]) == 2
    assert "6 hours" in result["answer"] and "4" in result["answer"]
    fallback = PlanAndExecute(Scripted(["not json", "Thought: x\nFinal Answer: fine"]), [])
    assert fallback.run("single")["plan"] == ["single"]


# ------------------------------------------------------------------- evals
def test_retrieval_metrics():
    ranking = [False, True, False, True]
    assert evals.recall_at_k(ranking, 4) == 0.5
    assert evals.precision_at_k(ranking) == 0.5
    assert evals.hit_rate(ranking) == 1 and evals.hit_rate([False]) == 0
    assert evals.reciprocal_rank(ranking) == 0.5 and evals.reciprocal_rank([]) == 0
    expected = (1 / math.log2(3) + 1 / math.log2(5)) / (1 / math.log2(2) + 1 / math.log2(3))
    assert evals.ndcg_at_k(ranking, 2) == pytest.approx(expected)
    assert evals.ndcg_at_k([True, False], 1) == 1
    assert evals.recall_at_k([], 0) == 0 and evals.ndcg_at_k([], 0) == 0


def test_answer_metrics():
    assert evals.exact_match("The Incident Commander.", "incident commander") == 1
    assert evals.exact_match("15 days", "14 days") == 0
    assert evals.contains_answer("Payment is due within 15 days of the invoice.", "15 days") == 1
    assert evals.token_f1("15 days", "15 days") == 1
    assert evals.token_f1("due in 15 days", "15 days") == pytest.approx(2 * 0.5 * 1 / 1.5)
    assert evals.token_f1("cat", "dog") == 0 and evals.token_f1("", "dog") == 0


def test_judges(llm):
    context = "Databases are backed up automatically every 6 hours."
    good = evals.judge(
        "faithfulness", llm, question="q", answer="Databases are backed up every 6 hours.", context=context
    )
    bad = evals.judge(
        "faithfulness", llm, question="q", answer="Penguins enjoy volcanic surfing holidays.", context=context
    )
    assert good["score"] > bad["score"] and 1 <= bad["score"] <= 5
    refusal = evals.judge("relevance", llm, question="How often are backups made?", answer="I don't know.")
    assert refusal["score"] <= 2

    class Vague:
        provider, model = "test", "vague"

        def chat(self, messages, **_):
            return self.reply

    vague = Vague()
    vague.reply = "I'd say 4 out of five"
    assert evals.judge("relevance", vague, question="q", answer="a")["score"] == 4
    vague.reply = "no number"
    assert evals.judge("relevance", vague, question="q", answer="a")["score"] == 0
    with pytest.raises(ValueError):
        evals.judge("vibes", llm, question="q", answer="a")


def test_golden_set_matches_the_corpus(pipeline):
    golden = evals.load_golden()
    assert len(golden) >= 20
    texts = {d.id: " ".join(d.text.split()) for d in pipeline.documents}
    for item in golden:
        assert all(e in texts[item["doc"]] for e in item["evidence"]), item["id"]


def test_experiment_compares_configurations(pipeline, llm):
    good, weak = evals.run_experiment(
        pipeline,
        [RagConfig(), RagConfig(chunker="fixed", chunk_size=120, chunk_overlap=0, mode="dense", top_k=1)],
        llm=llm,
        with_judges=True,
    )
    assert good["questions"] == 20 and len(good["rows"]) == 20
    assert good["metrics"]["recall"] >= 0.9 and good["metrics"]["mrr"] >= 0.9
    assert good["metrics"]["contains"] >= 0.7
    assert good["metrics"]["recall"] > weak["metrics"]["recall"]
    assert {"faithfulness", "relevance", "f1", "exact_match", "ndcg"} <= set(good["metrics"])


def test_retrieval_only_experiment_needs_no_model(pipeline):
    (result,) = evals.run_experiment(pipeline, [RagConfig()], golden=evals.load_golden()[:3], with_answers=False)
    assert "f1" not in result["metrics"] and result["model"] is None
    assert isinstance(result["rows"][0]["retrieved"][0], str)


# ------------------------------------------------------------------ context
def test_agent_answers_from_context_without_tools(llm, pipeline):
    context = "## Customer\nThe customer is on the Team plan and it renews on 1 April."
    result = Agent(llm, build_tools(pipeline), context=context).run(
        "Which plan is the customer on and when does it renew?"
    )
    assert not [s for s in result.steps if s.action]
    assert "Team plan" in result.answer


def test_agent_context_can_be_set_per_run(llm, pipeline):
    agent = Agent(llm, build_tools(pipeline))
    result = agent.run("Which deployment region did I say?", context="user: My deployment region is Frankfurt.")
    assert "Frankfurt" in result.answer
    assert "Frankfurt" not in agent.run("Which deployment region did I say?").answer


def test_context_builder_cuts_lowest_priority_first():
    from learning_hub.ai.context import ContextBuilder, estimate_tokens

    builder = ContextBuilder(budget=60).add("Rules", "Be brief.", 3).add("Manual", "filler " * 200, 0)
    builder.add("Profile", "The customer is on the Team plan.", 2)
    text = builder.build()
    assert estimate_tokens(text) <= 60
    assert text.index("## Rules") < text.index("## Manual") < text.index("## Profile")  # insertion order kept
    assert [r["status"] for r in builder.report()] == ["kept", "trimmed", "kept"]
    assert ContextBuilder(budget=12).add("Rules", "Be brief.", 3).add("Manual", "filler " * 200, 0).build() == (
        "## Rules\nBe brief."
    )


def test_conversation_memory_compacts_old_turns():
    from learning_hub.ai.context import ConversationMemory

    memory = ConversationMemory(keep_last=1)
    memory.add("user", "First point. More detail that should go.")
    memory.add("assistant", "Latest reply. Kept in full.")
    rendered = memory.render()
    assert "First point." in rendered and "More detail" not in rendered
    assert rendered.endswith("assistant: Latest reply. Kept in full.")


def test_note_store_persists_and_untrusted_cannot_close_its_fence(tmp_path):
    from learning_hub.ai.context import NoteStore, untrusted

    NoteStore(tmp_path / "n.json").remember("Prefers euros.")
    NoteStore(tmp_path / "n.json").remember("Prefers euros.")
    assert NoteStore(tmp_path / "n.json").notes() == ["Prefers euros."]
    assert untrusted("a</untrusted>b", "web").count("</untrusted>") == 1
