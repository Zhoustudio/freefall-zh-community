"""The pre-existing Rex status contract, authenticated through the actual Hub."""
import asyncio
import pytest
from freefall.config import Config
from freefall.server.session import Session
from test_control_token import brain, ask, file_token
from ws_test_server import socket_dir

@pytest.mark.parametrize("mode", ["background", "drive", "guide", "dry-run"])
def test_authenticated_session_status_has_only_mode_and_busy_without_action(monkeypatch, mode):
    async def run():
        with socket_dir() as tmp:
            async with brain(monkeypatch, tmp) as (hub, path, old):
                hub.sessions.remove(old)
                s = Session(Config(provider="fake", decider="fake"))
                hub.sessions.add(s)
                s.mode = mode
                try:
                    token = file_token(path)
                    assert await ask(path, {"op":"session_status"}) == {"error":"unauthorized"}
                    assert await ask(path, {"op":"session_status","token":"0"*64}) == {"error":"unauthorized"}
                    assert await ask(path, {"op":"session_status","token":token}) == {"value":{"mode":mode,"busy":False}}
                    s.acting = True
                    assert await ask(path, {"op":"session_status","token":token}) == {"value":{"mode":mode,"busy":True}}
                    assert len(s.tasks.list()) == 0 and s.mode == mode and s.capture is None
                finally:
                    s.acting = False
                    hub.sessions.remove(s)
                    await s.close()
    asyncio.run(run())
