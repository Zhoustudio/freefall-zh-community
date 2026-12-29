"""A listening address the user typed wrong is reported, not a traceback.

`serve --port -1` and `--port 99999` reached bind() as an OverflowError, and a
host that cannot be resolved reached it as socket.gaierror: both ended the
command in a Python stack instead of naming the value that was wrong.
"""

import errno
import socket

import pytest

from freefall.cli import main


@pytest.mark.parametrize("port", ["-1", "99999", "65536"])
def test_a_port_outside_the_range_is_refused(port, capsys, tmp_path, monkeypatch):
    monkeypatch.setenv("FREEFALL_DATA_DIR", str(tmp_path / "data"))
    rc = main(["serve", "--port", port])
    err = capsys.readouterr().err
    assert rc == 2
    assert f"port must be 0-65535, got {port}" in err
    assert "Traceback" not in err


@pytest.mark.parametrize("error", [socket.gaierror(socket.EAI_NONAME, "bad host"), OSError("could not bind on any address")])
def test_a_host_that_cannot_be_resolved_is_refused(capsys, tmp_path, monkeypatch, error):
    monkeypatch.setenv("FREEFALL_DATA_DIR", str(tmp_path / "data"))
    # Mock the transport boundary so DNS proxies cannot rewrite an invalid hostname,
    # and never bind a port used by the installed app.
    async def refused(*args, **kwargs):
        raise error
    monkeypatch.setattr("freefall.server.serve", refused)
    rc = main(["serve", "--host", "not a host", "--port", "0"])
    err = capsys.readouterr().err
    assert rc == 2
    assert "cannot listen on not a host:0" in err
    assert "already in use" not in err
    assert "Traceback" not in err


def test_real_address_in_use_errno_keeps_its_diagnostic(capsys, tmp_path, monkeypatch):
    monkeypatch.setenv("FREEFALL_DATA_DIR", str(tmp_path / "data"))
    async def refused(*args, **kwargs):
        raise OSError(errno.EADDRINUSE, "address already in use")
    monkeypatch.setattr("freefall.server.serve", refused)
    assert main(["serve", "--host", "127.0.0.1", "--port", "8765"]) == 2
    assert "port 8765 is already in use" in capsys.readouterr().err
