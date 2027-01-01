import pytest
from fastapi.testclient import TestClient

from learning_hub.ai.llm import MockLLM
from learning_hub.ai.rag import RagPipeline
from learning_hub.app import create_app
from learning_hub.db import Database


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Tests never call a real model, whatever the developer has exported."""
    for name in ("NVIDIA_API_KEY", "OPENAI_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "mock")


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "hub.db")
    yield database
    database.close()


@pytest.fixture(scope="session")
def pipeline():
    return RagPipeline()


@pytest.fixture
def llm():
    return MockLLM()


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "hub.db")) as test_client:
        yield test_client


# Browser tests need the optional "e2e" extra (pip install -e ".[e2e]" && playwright install chromium).
try:
    import playwright  # noqa: F401
except ImportError:
    collect_ignore_glob = ["e2e/*"]
