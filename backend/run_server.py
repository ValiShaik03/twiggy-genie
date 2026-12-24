"""Start Uvicorn with an async Psycopg-compatible event loop on Windows."""
import asyncio
import sys

import uvicorn


def create_event_loop():
    loop = asyncio.SelectorEventLoop() if sys.platform == "win32" else asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    return loop


if __name__ == "__main__":
    server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=8000))
    asyncio.run(server.serve(), loop_factory=create_event_loop)
