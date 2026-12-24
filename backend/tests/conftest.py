"""One HTTP server for all MCP/chat tests: SDK manager is single-use per process."""
import asyncio
import os
import socket
import threading
import time
import pytest
import uvicorn
from run_server import create_event_loop

@pytest.fixture(scope="session")
def live_server():
    # Pure smoke may run without a .env; never replace an existing JWT secret.
    import app.config  # loads project .env before the test fallback
    if os.getenv("RUN_DB_TESTS") != "1":
        os.environ.setdefault("JWT_SECRET", "transport-test-only-not-a-deployment-secret")
    from app.main import app
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    host = f"127.0.0.1:{port}"
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
    def serve():
        asyncio.run(server.serve(sockets=[sock]), loop_factory=create_event_loop)
    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 15
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started, "MCP HTTP server did not start"
        yield f"http://{host}"
    finally:
        server.should_exit = True
        thread.join(15)
        sock.close()
