"""``python -m learning_hub`` starts the web app."""

from __future__ import annotations

import argparse
import os

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(prog="learning_hub", description="Interview Learning Hub web app")
    # Submissions run real Python, so listen on loopback unless told otherwise.
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    args = parser.parse_args()
    uvicorn.run("learning_hub.app:create_app", factory=True, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
