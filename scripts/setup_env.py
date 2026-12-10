"""Prepare local configuration without displaying passwords or changing existing DB credentials."""
import os
import secrets
import tempfile
from pathlib import Path


def configure(root: Path):
    target = root / ".env"
    existing = target.read_text() if target.exists() else ""
    lines = existing.splitlines()
    values = {line.split("=", 1)[0]: line.split("=", 1)[1] for line in lines if "=" in line and not line.lstrip().startswith("#")}
    for line in (root / ".env.example").read_text().splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key not in values:
            lines.append(line)
            values[key] = value
    if not values.get("SELENIUM_VNC_PASSWORD") or values["SELENIUM_VNC_PASSWORD"] == "secret":
        password = secrets.token_urlsafe(24)
        lines = ["SELENIUM_VNC_PASSWORD=" + password if line.startswith("SELENIUM_VNC_PASSWORD=") else line for line in lines]
    with tempfile.NamedTemporaryFile(mode="w", dir=root, delete=False) as output:
        output.write("\n".join(lines) + "\n")
        temporary = output.name
    os.replace(temporary, target)
    os.chmod(target, 0o600)


if __name__ == "__main__":
    configure(Path(__file__).resolve().parents[1])
    print("Configuração local preparada em .env. Nenhuma senha foi exibida.")
