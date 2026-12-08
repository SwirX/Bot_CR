from KeepAlive import app as flask_app, mark_not_ready, mark_ready
from dashboard.app import create_app
from core.bot import BotCR


def test_keepalive_probes():
    client = flask_app.test_client()

    mark_not_ready()
    resp = client.get("/healthz")
    assert resp.status_code == 503

    mark_ready()
    resp_ready = client.get("/healthz")
    assert resp_ready.status_code == 200
    assert resp_ready.data.decode() == "ok"


def test_dashboard_factory():
    bot = BotCR()
    app = create_app(bot)
    assert app is not None
    assert "bot" in app
    assert "cache" in app


def test_acquire_process_lock(tmp_path, monkeypatch):
    import BOT
    import pytest
    lock_file = tmp_path / "test_bot.lock"
    
    # First acquisition succeeds
    monkeypatch.setattr("fcntl.flock", lambda fd, op: None)
    lock = BOT.acquire_process_lock()
    assert lock is not None

    # Second acquisition with collision raises SystemExit(1)
    def _mock_blocking_flock(fd, op):
        raise BlockingIOError("Resource temporarily unavailable")

    monkeypatch.setattr("fcntl.flock", _mock_blocking_flock)
    with pytest.raises(SystemExit) as exc:
        BOT.acquire_process_lock()
    assert exc.value.code == 1
