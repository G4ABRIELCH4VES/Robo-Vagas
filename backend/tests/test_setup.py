import runpy
from pathlib import Path


def test_setup_preserves_database_credentials_and_creates_private_viewer_password(tmp_path):
    setup = runpy.run_path(str(Path(__file__).parents[2] / "scripts/setup_env.py"))["configure"]
    (tmp_path / ".env.example").write_text("POSTGRES_PASSWORD=default\nSELENIUM_VNC_PASSWORD=\nSELENIUM_VIEW_PORT=7900\n")
    (tmp_path / ".env").write_text("POSTGRES_PASSWORD=existing-do-not-change\n")
    setup(tmp_path)
    first = (tmp_path / ".env").read_text()
    assert "POSTGRES_PASSWORD=existing-do-not-change" in first
    password = next(line.split("=", 1)[1] for line in first.splitlines() if line.startswith("SELENIUM_VNC_PASSWORD="))
    assert len(password) >= 24 and password != "secret"
    assert (tmp_path / ".env").stat().st_mode & 0o777 == 0o600
    setup(tmp_path)
    assert (tmp_path / ".env").read_text() == first
