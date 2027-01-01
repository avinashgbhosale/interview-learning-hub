import socket
import threading
import time

import pytest
import uvicorn

from learning_hub.app import create_app


@pytest.fixture(scope="session")
def base_url(tmp_path_factory):
    """Serve the real app on a free port, with its own empty database."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    app = create_app(tmp_path_factory.mktemp("hub") / "hub.db")
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not server.started:
        if time.time() > deadline:
            raise RuntimeError("the app did not start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture
def app_page(page, base_url):
    """A page that fails the test on any uncaught JavaScript error or DOM-object text."""
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(15_000)
    yield page
    assert not errors, f"JavaScript errors: {errors}"
    assert "[object" not in page.inner_text("body")
